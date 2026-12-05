import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  eligible,
  extract,
  inventory,
  repository,
} from "../engine/extract.mjs";
import { compare, validate } from "../engine/schema.mjs";
import { scanTypeScript } from "../engine/typescript-scan.mjs";

const scan = inventory(repository);
const { result: model, cache } = extract(scan);
const entities = new Map(model.entities.map((entity) => [entity.id, entity]));

test("indexes production code and configuration while excluding secret values and generated code", () => {
  for (const item of [
    "src/support_ai/api.py",
    "frontend/src/app/App.tsx",
    "migrations/versions/0004_ticketing.py",
    "compose.yaml",
    "deploy/edge-nginx.conf.template",
    ".github/workflows/verify.yml",
    "tests/security/test_oidc.py",
  ]) {
    assert.ok(entities.has("file:" + item), item);
  }
  for (const item of [
    ".env",
    ".env.example",
    "deploy/secrets/development-s3-upload",
    "frontend/src/api/generated.ts",
    "frontend/node_modules/react/index.js",
    "all.zip",
    "tools/architecture-studio/src/App.tsx",
  ])
    assert.equal(eligible(item), false, item);
  const output = JSON.stringify(model);
  for (const privateValue of [
    "local-dev-only",
    "synthetic-consume-only",
    "synthetic-publish-only",
    "SUPPORT_AI_GAPGPT_API_KEY=",
    "postgresql+psycopg://support_dev:",
  ])
    assert.ok(!output.includes(privateValue), privateValue);
  assert.deepEqual(validate(model, scan.sourceLines), []);
});

test("resolves imported calls, endpoints, frontend HTTP consumers, and middleware", () => {
  const has = (source, target, type) =>
    model.relationships.some(
      (edge) =>
        edge.source === source &&
        edge.target === target &&
        (type ? edge.type === type : true),
    );
  assert.ok(
    has(
      "file:src/support_ai/api.py",
      "file:src/support_ai/registration.py",
      "imports",
    ),
  );
  assert.ok(
    has(
      "api:POST:/api/v1/calls",
      "symbol:src/support_ai/registration.py#register",
      "handled by",
    ),
  );
  assert.ok(
    has(
      "symbol:frontend/src/api/upload.ts#uploadRecording",
      "api:POST:/api/v1/calls",
      "HTTP request",
    ) ||
      model.relationships.some(
        (edge) =>
          edge.source.startsWith("symbol:frontend/src/api/upload.ts#") &&
          edge.target === "api:POST:/api/v1/calls" &&
          edge.type === "HTTP request",
      ),
  );
  assert.ok(
    has(
      "symbol:src/support_ai/api.py#create_app.request_context",
      "api:POST:/api/v1/calls",
      "wraps request",
    ),
  );
  assert.ok(entities.get("api:GET:/metrics").metadata.hiddenFromOpenApi);
  assert.ok(entities.get("api:POST:/api/v1/calls").metadata.requestBody);
  assert.equal(
    model.entities.filter(
      (item) => item.type === "endpoint" && !item.metadata.hiddenFromOpenApi,
    ).length,
    model.coverage.contractOperations,
  );
  assert.ok(
    model.relationships.some(
      (edge) => edge.target === "response:POST:/api/v1/calls:202",
    ),
  );
});

test("matches SQLAlchemy field-level constraints with valid Alembic source references", () => {
  const roles = entities.get("table:user_roles");
  assert.deepEqual(roles.metadata.primary, ["user_id", "role_code"]);
  assert.ok(
    roles.metadata.migrations.includes("migrations/versions/0001_identity.py"),
  );
  assert.ok(
    entities
      .get("table:users")
      .metadata.unique.some((fields) => fields.join("+") === "issuer+subject"),
  );
  for (const table of model.entities.filter(({ type }) => type === "table")) {
    for (const constraint of table.metadata.foreignKeys) {
      for (const [i, field] of constraint.columns.entries()) {
        const [to, col] = constraint.targets[i].split(".");
        assert.ok(
          model.relationships.some(
            (edge) =>
              edge.source === table.id &&
              edge.target === "table:" + to &&
              edge.sourceField === field &&
              edge.targetField === col,
          ),
          `${table.name}.${field}`,
        );
      }
    }
  }
});

test("reuses unchanged ASTs and retains stable IDs during regeneration", () => {
  const next = extract(scan, cache).result;
  assert.equal(next.coverage.changedAst, 0);
  assert.deepEqual(
    next.entities.map(({ id }) => id),
    model.entities.map(({ id }) => id),
  );
  assert.deepEqual(
    next.relationships.map(({ id }) => id),
    model.relationships.map(({ id }) => id),
  );
  assert.equal(next.fingerprint, model.fingerprint);
});

test("captures literal, templated, and locally resolved HTTP paths", () => {
  const data = scanTypeScript(
    "example.tsx",
    `
    function App(recordId: string) {
      const current = endpoint(\`/api/v1/tickets/\${recordId}\`, {});
      useApiQuery(current);
      xhr.open("POST", "/api/v1/calls");
      useApiQuery(historyPath("/api/v1/reviews/{review_id}/history", {}));
      fetch(buildUrl(recordId));
    }`,
  );
  assert.deepEqual(
    data.usages
      .filter(({ kind }) => kind === "http")
      .map(({ ref, method }) => [ref, method]),
    [
      ["/api/v1/tickets/{param}", "GET"],
      ["/api/v1/calls", "POST"],
      ["/api/v1/reviews/{param}/history", "GET"],
    ],
  );
  assert.equal(data.unknown.length, 1);
});

test("distinguishes code moves from structural contract changes", () => {
  const previous = structuredClone(model);
  const current = structuredClone(model);
  const api = current.entities.find(
    ({ id }) => id === "api:POST:/api/v1/calls",
  );
  const table = current.entities.find(({ id }) => id === "table:users");
  api.sources[0].line++;
  table.metadata.columns.push({ name: "test_column", type: "TEXT" });
  current.relationships.pop();
  current.schemas.TestType = { type: "string" };
  const diff = compare(previous, current);
  assert.deepEqual(
    diff.entities.modified.map(({ after }) => after.id),
    ["table:users"],
  );
  assert.equal(diff.relationships.removed.length, 1);
  assert.equal(diff.contractsChanged, true);
});

test("validates source line bounds and rejects dangling dependencies", () => {
  const invalid = structuredClone(model);
  invalid.relationships[0].target = "missing";
  invalid.entities[0].sources[0].line = 999999;
  assert.ok(
    validate(invalid, scan.sourceLines).some((error) =>
      error.startsWith("Invalid relationship"),
    ),
  );
  assert.ok(
    validate(invalid, scan.sourceLines).some((error) =>
      error.startsWith("Invalid source reference"),
    ),
  );
  const migrationSource = readFileSync(
    repository + "/migrations/versions/0001_identity.py",
    "utf8",
  );
  assert.match(migrationSource, /upgrade_tables\(IDENTITY/);
});
