import { execFileSync } from "node:child_process";
import { existsSync, lstatSync, readFileSync, realpathSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { performance } from "node:perf_hooks";
import { load, JSON_SCHEMA } from "js-yaml";
import { scanTypeScript } from "./typescript-scan.mjs";
import { canonical, createGraph, digest, validate } from "./schema.mjs";
import { analyzeDeployment, addWorkflows, analyzeHealth } from "./views.mjs";

export const studio = fileURLToPath(new URL("../", import.meta.url));
export const repository = realpathSync(
  process.env.ARCHITECTURE_REPOSITORY ?? resolve(studio, "../.."),
);
const engineRevision = digest(
  ["extract.mjs", "views.mjs", "schema.mjs"]
    .map((name) => readFileSync(new URL(name, import.meta.url), "utf8"))
    .join("\n"),
);
const astRevision = digest(
  readFileSync(new URL("./python_scan.py", import.meta.url)) +
    readFileSync(new URL("./typescript-scan.mjs", import.meta.url)),
);
const python =
  process.env.ARCHITECTURE_PYTHON || join(repository, ".venv/bin/python");
const git = (root, args) =>
  execFileSync("git", args, {
    cwd: root,
    encoding: "utf8",
    maxBuffer: 8 * 1024 ** 2,
  });
const source = (path, line = 1, end) => ({
  path,
  line,
  ...(end ? { end } : {}),
});
const fileId = (path) => "file:" + path;
const definitionId = (path, name) =>
  name ? `symbol:${path}#${name}` : fileId(path);
const fullModule = (path) =>
  path
    .replace(/^src\//, "")
    .replace(/(?:\/__init__)?\.py$/, "")
    .replaceAll("/", ".");
const isTest = (path) =>
  /(^tests\/|\/e2e\/|\.test\.tsx?$|\.spec\.ts$|\/src\/test\/)/.test(path);
const pyFile = (file) => file.endsWith(".py");
const tsFile = (file) => /\.(tsx?|mjs|jsx?)$/.test(file);
const safeName = (text) =>
  typeof text === "string" && /^[\w@./:+-]{1,140}$/.test(text);
const dynamicCalls =
  /^(getattr|import_module|send_task|signature|dispatch)$|\.(send_task|apply_async|send_event)$/;

export function eligible(file) {
  if (
    /(^|\/)(?:\.[^/]+|secrets?|node_modules|dist|build|artifacts|fixtures)(?:\/|$)/i.test(
      file,
    ) &&
    !file.startsWith(".github/workflows/")
  )
    return false;
  if (
    /(?:\.env|generated\.|(?:^|\/)(?:id_rsa|credentials|private_key|service-account))/i.test(
      file,
    )
  )
    return false;
  return /^(src|tests|migrations|deploy|scripts|frontend|\.github\/workflows)\//.test(
    file,
  )
    ? /\.(py|tsx?|jsx?|mjs|css|ya?ml|toml|conf|template|sh|txt)$|(?:^|\/)(Dockerfile|package\.json|support-realm\.json)$/.test(
        file,
      )
    : /^(compose[\w.-]*\.ya?ml|Dockerfile|pyproject\.toml|Makefile|alembic\.ini)$/.test(
        file,
      );
}

function pythonFacts(root, action, input) {
  // Repository code is trusted for metadata discovery. No application lifespan is entered.
  try {
    return JSON.parse(
      execFileSync(
        python,
        ["-B", join(studio, "engine/python_scan.py"), action],
        {
          cwd: root,
          encoding: "utf8",
          input: JSON.stringify(input ?? null),
          timeout: 30000,
          env: {
            PATH: process.env.PATH ?? "/usr/bin:/bin",
            PYTHONPATH: join(root, "src"),
            PYTHONUTF8: "1",
          },
          maxBuffer: 40 * 1024 ** 2,
          stdio: ["pipe", "pipe", "pipe"],
        },
      ),
    );
  } catch {
    throw new Error(
      `Python ${action} failed. Use the existing project environment or set ARCHITECTURE_PYTHON to a compatible interpreter.`,
    );
  }
}

function layer(path) {
  if (isTest(path)) return "tests";
  if (path.startsWith("frontend/")) return "frontend";
  if (path.startsWith("migrations/") || path.includes("/persistence/"))
    return "database";
  if (path.startsWith("src/")) return "backend";
  return "infrastructure";
}

function moduleType(path) {
  if (isTest(path)) return "test";
  if (/auth|security|identity|session|permissions/.test(path))
    return "authentication";
  if (path.includes("/persistence/")) return "repository";
  if (
    path.includes("/local_ml/") ||
    /\/(pipeline|publisher|worker|storage_ops|maintenance|gapgpt|workflow|broker)\.py$/.test(
      path,
    )
  )
    return "service";
  if (path.startsWith("migrations/versions/")) return "migration";
  return layer(path) === "backend" ? "module" : "file";
}

function resolveTs(path, specifier, files) {
  if (!specifier?.startsWith(".")) return null;
  const stem = relative(
    repository,
    resolve(repository, dirname(path), specifier),
  );
  return (
    ["", ".ts", ".tsx", ".js", ".mjs", "/index.ts", "/index.tsx"]
      .map((suffix) => stem + suffix)
      .find((candidate) => files.has(candidate)) ?? null
  );
}

function safeContract(data) {
  // Reflection already removes examples, defaults, descriptions and host configuration.
  return data ?? {};
}

export function inventory(root = repository) {
  const started = performance.now();
  const tracked = [
    ...new Set(
      git(root, ["ls-files", "-z", "-c", "-o", "--exclude-standard"]).split(
        "\0",
      ),
    ),
  ]
    .filter(eligible)
    .sort();
  const files = new Map(),
    hashes = {},
    sourceLines = new Map();
  for (const path of tracked) {
    const absolute = join(root, path);
    if (!existsSync(absolute)) continue;
    const stat = lstatSync(absolute);
    if (
      !stat.isFile() ||
      stat.size > 2 * 1024 ** 2 ||
      realpathSync(absolute) !== absolute
    )
      continue;
    const code = readFileSync(absolute, "utf8");
    files.set(path, code);
    hashes[path] = digest(code);
    sourceLines.set(path, code.split("\n").length);
  }
  const commit = git(root, ["rev-parse", "HEAD"]).trim();
  return {
    files,
    hashes,
    sourceLines,
    commit,
    identity: digest(canonical([hashes, commit, astRevision, engineRevision])),
    started,
  };
}

export function extract(scan, previous = {}, root = repository) {
  const { files, hashes, sourceLines, commit, started } = scan;
  const graph = createGraph();
  const { entity, edge, entities } = graph;
  const facts = {};
  const changedPython = [...files.keys()].filter(
    (path) =>
      pyFile(path) &&
      (previous.revision !== astRevision ||
        hashes[path] !== previous.hashes?.[path] ||
        !previous.facts?.[path]),
  );
  const parsed = changedPython.length
    ? pythonFacts(root, "scan", changedPython)
    : {};
  const catalogKey = digest(
    canonical(
      Object.entries(hashes).filter(
        ([path]) =>
          path.startsWith("src/") ||
          path.startsWith("migrations/") ||
          path === "pyproject.toml",
      ),
    ),
  );
  const catalog =
    previous.catalogKey === catalogKey && previous.revision === astRevision
      ? previous.catalog
      : pythonFacts(root, "metadata");
  const manifests = [
    ["pyproject.toml", pythonFacts(root, "dependencies"), "backend"],
    [
      "frontend/package.json",
      Object.entries(
        JSON.parse(files.get("frontend/package.json")).dependencies,
      ).map(([name, version]) => name + "==" + version),
      "frontend",
    ],
  ];
  const mlManifest = "deploy/local-ml-constraints.txt";
  if (files.has(mlManifest)) {
    const versions = files
      .get(mlManifest)
      .split("\n")
      .filter((line) => /^[a-z0-9-]+==[a-zA-Z0-9.+-]+$/.test(line));
    manifests.push([mlManifest, versions, "local-ml"]);
  }
  const packages = new Map();
  const backend = entity(
    "application:backend",
    "FastAPI backend",
    "application",
    "backend",
    source("src/support_ai/api.py"),
    { description: "Customer Support AI API and durable processing modules." },
  );
  const frontend = entity(
    "application:frontend",
    "Support workspace",
    "application",
    "frontend",
    source("frontend/src/main.tsx"),
    {
      description:
        "React workspace for calls, reviews, complaints and tickets.",
    },
  );
  const database = entity(
    "application:database",
    "PostgreSQL schema",
    "database",
    "database",
    source("src/support_ai/persistence/schema_v1.py"),
  );
  const infrastructure = entity(
    "application:infrastructure",
    "Deployment configuration",
    "application",
    "infrastructure",
    source("compose.yaml"),
  );
  const tests = entity(
    "application:tests",
    "Verification suite",
    "application",
    "tests",
    source("pyproject.toml"),
  );
  const containers = { backend, frontend, database, infrastructure, tests };
  const directories = new Set();

  function parentFor(path) {
    const dir = dirname(path);
    const top = layer(path);
    if (dir === "." || dir === "src/support_ai" || dir === "frontend/src")
      return containers[top];
    const id = "directory:" + top + ":" + dir;
    if (!directories.has(id)) {
      directories.add(id);
      entity(id, dir.split("/").at(-1), "group", top, source(path), {
        parent: containers[top],
        description: dir,
        metadata: { directory: dir },
      });
    }
    return id;
  }

  for (const [path, code] of files) {
    const top = layer(path);
    entity(
      fileId(path),
      path.split("/").at(-1),
      moduleType(path),
      top,
      source(path),
      {
        parent: parentFor(path),
        description: path,
        metadata: { fingerprint: hashes[path] },
      },
    );
    if (!pyFile(path) && !tsFile(path)) continue;
    facts[path] =
      parsed[path] ??
      (previous.revision === astRevision &&
      previous.hashes?.[path] === hashes[path]
        ? previous.facts[path]
        : scanTypeScript(path, code));
    const data = facts[path];
    if (data.error || data.errors?.length) {
      graph.unresolved.push({
        kind: "AST parse diagnostics",
        explanation: "Some source declarations may be missing.",
        evidence: (data.errors ?? [{ line: 1 }]).map(({ line }) =>
          source(path, line),
        ),
      });
    }
    for (const def of data.definitions ?? []) {
      const isModel = def.bases?.some((part) =>
        /(?:BaseModel|BaseSettings)$/.test(part),
      );
      const middleware =
        def.labels?.includes("app.middleware") ||
        def.short === "CommandBodyLimit";
      const controller = data.routes?.some((route) => route.name === def.name);
      const isEvent = def.labels?.some((label) => label.endsWith(".task"));
      const type = controller
        ? "controller"
        : middleware
          ? "middleware"
          : isModel
            ? "model"
            : isEvent
              ? "event"
              : def.type;
      entity(
        definitionId(path, def.name),
        def.short,
        type,
        top,
        source(path, def.line, def.end),
        {
          parent: definitionId(path, def.owner),
          description: def.name,
          method: pyFile(path) ? "Python AST" : "TypeScript AST",
          metadata: {
            parameters: def.params ?? [],
            returns: def.returns,
            fields: def.fields,
            decorators: def.labels,
            preview: `${type} ${def.name}(${(def.params ?? []).map((p) => p.name + (p.type ? ": " + p.type : "")).join(", ")})${def.returns ? " → " + def.returns : ""}`,
          },
        },
      );
    }
    for (const item of data.unknown ?? [])
      graph.unresolved.push({
        kind: item.kind,
        owner: definitionId(path, item.owner),
        explanation: "Static analysis cannot identify the runtime path.",
        evidence: [source(path, item.line)],
      });
  }

  for (const [manifest, dependencies, top] of manifests) {
    for (const term of dependencies) {
      const [distribution, version] = term.split("==");
      const name = distribution.replace(/\[.*\]$/, "");
      if (!safeName(name)) continue;
      const id = `package:${top}:${name}`;
      const line =
        files
          .get(manifest)
          .split("\n")
          .findIndex((value) => value.includes(distribution)) + 1;
      const evidence = source(manifest, Math.max(line, 1));
      packages.set(top + ":" + name.toLowerCase(), id);
      entity(
        id,
        name,
        "package",
        top === "local-ml" ? "infrastructure" : top,
        evidence,
        {
          parent: fileId(manifest),
          description:
            top === "local-ml"
              ? "Recorded optional host ML wheel inventory."
              : "Declared project dependency.",
          metadata: { version },
        },
      );
      edge(
        fileId(manifest),
        id,
        top === "local-ml" ? "records wheel" : "declares package",
        evidence,
      );
    }
  }

  const modules = new Map(
    [...files.keys()].filter(pyFile).map((path) => [fullModule(path), path]),
  );
  const symbols = new Map();
  for (const [path, data] of Object.entries(facts))
    symbols.set(
      path,
      new Map((data.definitions ?? []).map((def) => [def.name, def])),
    );
  const tableFile = "src/support_ai/persistence/schema_v1.py";
  const tableNames = new Map();
  for (const [name, data] of Object.entries(catalog.tables)) {
    const declaration =
      files
        .get(tableFile)
        .split("\n")
        .findIndex((line) =>
          new RegExp(
            `^\\s*["']${name}["']\\s*,|^\\w+\\s*=\\s*Table\\(\\s*["']${name}["']`,
          ).test(line),
        ) + 1;
    const migrationGroup = [
      "IDENTITY",
      "INGESTION",
      "WORKFLOW",
      "TICKETING",
    ].find((group) => {
      const block = files
        .get(tableFile)
        .match(new RegExp(`^${group}\\s*=\\s*\\(([\\s\\S]*?)^\\)`, "m"));
      return block && new RegExp(`\\b${name}\\b`).test(block[1]);
    });
    const revisions = [...files.keys()].filter(
      (file) =>
        file.startsWith("migrations/versions/") &&
        (migrationGroup
          ? new RegExp(`\\b${migrationGroup}\\b`).test(files.get(file))
          : false),
    );
    const evidence = source(tableFile, declaration || 1);
    const id = entity("table:" + name, name, "table", "database", evidence, {
      parent: database,
      method: "SQLAlchemy PostgreSQL metadata",
      description: `PostgreSQL table declared in ${tableFile}.`,
      metadata: { ...data, migrations: revisions },
    });
    tableNames.set(name, id);
    edge(database, id, "contains table", evidence);
    for (const revision of revisions)
      edge(
        fileId(revision),
        id,
        "creates table",
        source(
          revision,
          files
            .get(revision)
            .split("\n")
            .findIndex((line) => line.includes(migrationGroup)) + 1,
        ),
      );
  }
  for (const [name, table] of Object.entries(catalog.tables)) {
    for (const fk of table.foreignKeys) {
      const unique = [table.primary, ...table.unique].some(
        (set) => set.length > 0 && set.every((key) => fk.columns.includes(key)),
      );
      const optional = table.columns.some(
        (column) => fk.columns.includes(column.name) && column.nullable,
      );
      fk.columns.forEach((column, i) => {
        const parts = fk.targets[i].split(".");
        const targetField = parts.pop();
        edge(
          "table:" + name,
          "table:" + parts.join("."),
          "foreign key",
          entities.get("table:" + name).sources[0],
          {
            sourceField: column,
            targetField,
            cardinality: `${unique ? "0..1" : "0..*"} → ${optional ? "0..1" : "1"}`,
            constraintColumns: fk.columns,
            onDelete: fk.onDelete,
          },
        );
      });
    }
  }

  const endpointIndex = new Map();
  const middlewareIds = [...entities.values()]
    .filter((node) => node.type === "middleware")
    .map((node) => node.id);
  for (const [path, data] of Object.entries(facts)) {
    for (const route of isTest(path) ? [] : (data.routes ?? [])) {
      const op = catalog.paths[route.path]?.[route.method.toLowerCase()];
      if (!op && !route.hidden) {
        graph.unresolved.push({
          kind: "Unregistered API declaration",
          evidence: [source(path, route.line)],
          explanation:
            "The path declared in the AST is absent from the offline OpenAPI contract.",
        });
        continue;
      }
      const id = "api:" + route.method + ":" + route.path;
      const evidence = source(path, route.line);
      const controller = definitionId(path, route.name);
      entity(
        id,
        route.method + " " + route.path,
        "endpoint",
        "backend",
        evidence,
        {
          parent: fileId(path),
          method: "FastAPI OpenAPI + Python AST",
          description: op?.summary ?? route.name,
          metadata: {
            ...safeContract(op),
            hiddenFromOpenApi: route.hidden,
            method: route.method,
            path: route.path,
            controller,
          },
        },
      );
      endpointIndex.set(
        route.method + " " + route.path.replace(/\{[^}]+\}/g, "{param}"),
        id,
      );
      edge(id, controller, "handled by", evidence);
      if (
        op?.security?.some((requirements) =>
          Object.keys(requirements).some((scheme) => /bearer/i.test(scheme)),
        )
      ) {
        const guard = "symbol:src/support_ai/auth.py#active_principal";
        if (entities.has(guard))
          edge(id, guard, "authenticated request", evidence, {
            status: "inferred",
            confidence: 0.85,
          });
      }
      if (op?.responses) {
        for (const [code, response] of Object.entries(op.responses)) {
          if (!/^[245][0-9]{2}$/.test(code)) continue;
          const responseId = entity(
            "response:" + route.method + ":" + route.path + ":" + code,
            "HTTP " + code,
            Number(code) >= 400 ? "warning" : "response",
            "backend",
            evidence,
            {
              parent: id,
              method: "FastAPI OpenAPI",
              description:
                Number(code) >= 400
                  ? "Declared error response."
                  : "Declared success response.",
              metadata: { response },
            },
          );
          edge(controller, responseId, "declares response", evidence);
        }
      }
      for (const mid of middlewareIds)
        edge(mid, id, "wraps request", entities.get(mid).sources[0]);
    }
  }
  for (const [path, operations] of Object.entries(catalog.paths)) {
    for (const [method, operation] of Object.entries(operations)) {
      if (!operation.operationId) continue;
      const id = "api:" + method.toUpperCase() + ":" + path;
      if (!entities.has(id))
        graph.unresolved.push({
          kind: "Unmapped OpenAPI operation",
          explanation:
            "The offline contract declares an operation with no matching literal decorator.",
          evidence: [source("src/support_ai/api.py")],
        });
    }
  }

  function packageId(top, name) {
    const key = name.toLowerCase().replaceAll("_", "-");
    const mapped =
      { jwt: "pyjwt", "prometheus-client": "prometheus-client" }[key] ?? key;
    return (
      packages.get(top + ":" + mapped) ??
      (top === "local-ml" ? packages.get("backend:" + mapped) : undefined)
    );
  }

  for (const [path, data] of Object.entries(facts)) {
    const bindings = new Map();
    const local = symbols.get(path);
    const top = path.startsWith("frontend/")
      ? "frontend"
      : path.includes("/local_ml/")
        ? "local-ml"
        : "backend";
    const lookup = (owner, ref) => {
      let scope = owner;
      while (scope) {
        if (local.has(scope + "." + ref))
          return definitionId(path, scope + "." + ref);
        const binding = bindings.get(scope + ":" + ref);
        if (binding) return binding;
        scope = scope.split(".").slice(0, -1).join(".");
      }
      if (local.has(ref)) return definitionId(path, ref);
      return bindings.get(":" + ref);
    };
    for (const usage of data.usages ?? []) {
      if (usage.kind !== "import") continue;
      let targetFile, member, pkg, bound;
      const isPython = pyFile(path);
      if (isPython) {
        const current = fullModule(path).split(".");
        if (!path.endsWith("/__init__.py")) current.pop();
        const match = /^(\.+)(.*)$/.exec(usage.base);
        const base = match
          ? [
              ...current.slice(0, current.length - match[1].length + 1),
              match[2],
            ]
              .filter(Boolean)
              .join(".")
          : usage.base;
        const full = [base, usage.ref].filter(Boolean).join(".");
        targetFile = modules.get(full) ?? modules.get(base);
        member =
          targetFile && modules.get(full) !== targetFile ? usage.ref : null;
        pkg = full.split(".")[0];
        bound = usage.alias;
        if (!targetFile && /^(support_ai|migrations)(\.|$)/.test(full)) {
          graph.unresolved.push({
            kind: "Unresolved internal import",
            owner: definitionId(path, usage.owner),
            explanation: full,
            evidence: [source(path, usage.line)],
          });
        }
      } else {
        targetFile = resolveTs(path, usage.base, files);
        member = usage.imported;
        pkg = usage.base
          ?.split("/")
          .slice(0, usage.base.startsWith("@") ? 2 : 1)
          .join("/");
        bound = usage.ref;
      }
      let target = targetFile ? fileId(targetFile) : null;
      if (targetFile && member && symbols.get(targetFile)) {
        const definition =
          member === "default"
            ? [...symbols.get(targetFile).values()].find((d) => d.defaultExport)
            : symbols.get(targetFile).get(member);
        if (definition) target = definitionId(targetFile, definition.name);
        if (targetFile === tableFile && tableNames.has(member))
          target = tableNames.get(member);
      }
      target ??= packageId(top, pkg ?? "");
      if (!target) continue;
      if (bound) bindings.set(usage.owner + ":" + bound, target);
      const evidence = source(path, usage.line);
      edge(
        fileId(path),
        targetFile ? fileId(targetFile) : target,
        "imports",
        evidence,
      );
      if (target !== (targetFile ? fileId(targetFile) : target)) {
        edge(
          definitionId(path, usage.owner),
          target,
          "imports symbol",
          evidence,
        );
      }
      if (
        usage.owner &&
        !isPython &&
        usage.imported === "default" &&
        local.has(usage.owner)
      ) {
        edge(definitionId(path, usage.owner), target, "loads", evidence);
        if (bound) bindings.set(":" + bound, definitionId(path, usage.owner));
      }
    }

    for (const definition of data.definitions ?? []) {
      for (const base of definition.bases ?? []) {
        const to = lookup(definition.owner, base);
        if (to)
          edge(
            definitionId(path, definition.name),
            to,
            "inherits",
            source(path, definition.line),
          );
      }
    }

    for (const usage of data.usages ?? []) {
      if (usage.kind === "import") continue;
      const evidence = source(path, usage.line);
      const from = definitionId(path, usage.owner);
      if (usage.kind === "role") {
        const item = entities.get(from);
        if (item)
          item.metadata.permissions = [
            ...new Set([...(item.metadata.permissions ?? []), usage.ref]),
          ];
        continue;
      }
      if (usage.kind === "http") {
        if (isTest(path)) continue;
        const targets = usage.method
          ? [
              endpointIndex.get(usage.method.toUpperCase() + " " + usage.ref),
            ].filter(Boolean)
          : [...endpointIndex]
              .filter(([key]) => key.endsWith(" " + usage.ref))
              .map(([, id]) => id);
        if (!targets.length)
          graph.unresolved.push({
            kind: "Unmatched frontend API path",
            owner: from,
            explanation: usage.ref,
            evidence: [evidence],
          });
        targets.forEach((target) =>
          edge(from, target, "HTTP request", evidence, {
            status: usage.inferred ? "inferred" : "declared",
            confidence: usage.inferred ? 0.82 : 1,
          }),
        );
        continue;
      }
      const [head, ...rest] = usage.ref.split(".");
      let target = lookup(usage.owner, usage.ref);
      if (!target && head === "self" && rest.length) {
        const type = usage.owner.split(".").slice(0, -1).join(".");
        if (local.has(type + "." + rest[0]))
          target = definitionId(path, type + "." + rest[0]);
      }
      if (!target && rest.length) {
        const container = lookup(usage.owner, head);
        if (container?.startsWith("file:")) {
          const imported = container.slice(5);
          if (symbols.get(imported)?.has(rest.join(".")))
            target = definitionId(imported, rest.join("."));
        }
      }
      if (tableNames.has(head) && path === tableFile && usage.owner)
        target = tableNames.get(head);
      if (usage.kind === "call" && !target && dynamicCalls.test(usage.ref)) {
        graph.unresolved.push({
          kind: "Dynamic dispatch",
          owner: from,
          explanation: "Target cannot be resolved from this call site.",
          evidence: [evidence],
        });
      }
      if (
        target &&
        (usage.kind !== "reference" ||
          target.startsWith("table:") ||
          (usage.owner && entities.get(target)?.type === "authentication"))
      ) {
        edge(
          from,
          target,
          target.startsWith("table:")
            ? "references table"
            : usage.kind === "call"
              ? "calls"
              : usage.kind === "renders"
                ? "renders"
                : "uses",
          evidence,
        );
      }
    }

    const pageIds = new Map();
    for (const page of data.pages ?? []) {
      const id = "page:" + path + "#" + (page.path ?? page.parts.join("+"));
      const parent =
        page.parents.map((line) => pageIds.get(line)).find(Boolean) ??
        fileId(path);
      const evidence = source(path, page.line);
      entity(
        id,
        page.path ?? page.parts.join(" + "),
        page.path ? "page" : "component",
        "frontend",
        evidence,
        {
          parent,
          method: "React Router JSX",
          description: page.path
            ? "Declared browser route."
            : "Pathless route wrapper.",
          metadata: { capabilities: page.capabilities, path: page.path },
        },
      );
      pageIds.set(page.line, id);
      edge(parent, id, "nests route", evidence);
      for (const part of page.parts) {
        const to = lookup(page.owner, part);
        if (to) edge(id, to, "renders", evidence);
      }
    }
  }

  analyzeDeployment(graph, files, load, JSON_SCHEMA);
  addWorkflows(graph, facts, definitionId);
  analyzeHealth(graph, facts, definitionId);
  const links = [...graph.relationships.values()].sort((a, b) =>
    a.id.localeCompare(b.id),
  );
  const outgoing = new Map(),
    incoming = new Map();
  for (const link of links) {
    (
      outgoing.get(link.source) ??
      outgoing.set(link.source, []).get(link.source)
    ).push(link);
    (
      incoming.get(link.target) ??
      incoming.set(link.target, []).get(link.target)
    ).push(link);
  }
  for (const item of entities.values()) {
    item.dependencies = [
      ...new Set((outgoing.get(item.id) ?? []).map((link) => link.target)),
    ];
    item.relationships = [
      ...(outgoing.get(item.id) ?? []),
      ...(incoming.get(item.id) ?? []),
    ].map((link) => link.id);
    if (item.type === "endpoint") {
      const traversed = new Set();
      let queue = [item.metadata.controller];
      for (let depth = 0; depth < 5; depth++) {
        const next = [];
        for (const current of queue) {
          if (traversed.has(current)) continue;
          traversed.add(current);
          for (const link of outgoing.get(current) ?? []) {
            if (["calls", "references table", "uses"].includes(link.type))
              next.push(link.target);
          }
        }
        queue = next;
      }
      const reachable = [...traversed]
        .map((id) => entities.get(id))
        .filter(Boolean);
      item.metadata.accessHints = [
        ...new Set(
          reachable.flatMap((node) => node.metadata.permissions ?? []),
        ),
      ];
      item.metadata.services = reachable
        .filter(
          (node) =>
            node.layer === "backend" &&
            node.type === "function" &&
            node.sources[0].path !== item.sources[0].path,
        )
        .map((node) => node.id);
      item.metadata.tables = reachable
        .filter((node) => node.type === "table")
        .map((node) => node.id);
    }
  }
  const result = {
    schemaVersion: 1,
    commit,
    extractedAt: new Date().toISOString(),
    fingerprint: scan.identity,
    entities: [...entities.values()].sort((a, b) => a.id.localeCompare(b.id)),
    relationships: links,
    findings: graph.findings,
    unresolved: graph.unresolved,
    schemas: catalog.schemas,
    coverage: {
      files: files.size,
      python: Object.keys(facts).filter(pyFile).length,
      typescript: Object.keys(facts).filter(tsFile).length,
      changedAst:
        changedPython.length +
        Object.keys(facts).filter(
          (file) =>
            tsFile(file) &&
            (previous.revision !== astRevision ||
              previous.hashes?.[file] !== hashes[file]),
        ).length,
      contractOperations:
        Object.keys(catalog.paths).length &&
        Object.values(catalog.paths)
          .flatMap(Object.values)
          .filter((op) => op.operationId).length,
      declaredTables: Object.keys(catalog.tables).length,
      elapsedMs: Math.round(performance.now() - started),
    },
  };
  const errors = validate(result, sourceLines);
  if (errors.length) throw new Error(errors.slice(0, 15).join("\n"));
  return {
    result,
    cache: { hashes, facts, catalogKey, catalog, revision: astRevision },
  };
}
