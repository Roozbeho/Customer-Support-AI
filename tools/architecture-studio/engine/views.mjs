const ref = (path, line = 1) => ({ path, line });
const service = (name) => "deploy:service:" + name;
const network = (name) => "deploy:network:" + name;
const file = (path) => "file:" + path;
const lineAt = (code, condition) =>
  Math.max(1, code.split("\n").findIndex(condition) + 1);
const nameSafe = (value) =>
  typeof value === "string" && /^[\w.-]{1,90}$/.test(value);
const kind = {
  postgres: "database",
  redis: "cache",
  rabbitmq: "queue",
  keycloak: "authentication",
  edge: "gateway",
  s3: "gateway",
  seaweedfs: "storage",
  "gapgpt-proxy": "gateway",
};

export function analyzeDeployment(graph, files, yaml, schema) {
  const { entity, edge, entities } = graph;
  const declarations = [];
  for (const [path, code] of files) {
    if (!/^compose.*\.ya?ml$|^\.github\/workflows\/.*\.ya?ml$/.test(path))
      continue;
    let config;
    try {
      config = yaml(code, { schema, json: false });
    } catch {
      graph.unresolved.push({
        kind: "YAML parse failure",
        explanation: "Infrastructure declarations could not be parsed.",
        evidence: [ref(path)],
      });
      continue;
    }
    const ci = path.startsWith(".github/");
    const names = ci ? config?.jobs : config?.services;
    for (const [name, raw] of Object.entries(names ?? {})) {
      if (!nameSafe(name) || !raw || typeof raw !== "object") continue;
      const evidence = ref(
        path,
        lineAt(code, (line) => line.startsWith(`  ${name}:`)),
      );
      const id = ci ? `ci:${path}#${name}` : service(name);
      const old = entities.get(id);
      const profiles = Array.isArray(raw.profiles)
        ? raw.profiles.filter(nameSafe)
        : [];
      entity(
        id,
        name,
        ci ? "pipeline" : (kind[name] ?? "infrastructure"),
        "infrastructure",
        [...(old?.sources ?? []), evidence],
        {
          parent: "application:infrastructure",
          method: ci ? "GitHub Actions YAML" : "Compose YAML",
          description: ci
            ? "Declared CI job."
            : "Declared Compose service. Profiles and overlays affect activation.",
          metadata: {
            profiles: [
              ...new Set([...(old?.metadata.profiles ?? []), ...profiles]),
            ],
            configurations: [...(old?.metadata.configurations ?? []), path],
            verification: "Repository configuration",
          },
        },
      );
      edge(file(path), id, "declares", evidence);
      declarations.push({ id, raw, evidence, ci, path });
    }
    for (const [name, raw] of Object.entries(config?.networks ?? {})) {
      if (!nameSafe(name)) continue;
      const evidence = ref(
        path,
        lineAt(code, (line) => line.startsWith(`  ${name}:`)),
      );
      entity(
        network(name),
        name,
        "network",
        "infrastructure",
        [...(entities.get(network(name))?.sources ?? []), evidence],
        {
          parent: "application:infrastructure",
          method: "Compose YAML",
          metadata: { internal: raw?.internal === true },
          description: raw?.internal
            ? "Internal Compose network."
            : "Compose network.",
        },
      );
    }
  }
  for (const { id, raw, evidence, ci, path } of declarations) {
    const deps = ci
      ? typeof raw.needs === "string"
        ? [raw.needs]
        : raw.needs
      : raw.depends_on;
    for (const name of Array.isArray(deps) ? deps : Object.keys(deps ?? {})) {
      edge(
        id,
        ci ? `ci:${path}#${name}` : service(name),
        ci ? "job prerequisite" : "startup prerequisite",
        evidence,
      );
    }
    for (const name of Array.isArray(raw.networks)
      ? raw.networks
      : Object.keys(raw.networks ?? {})) {
      edge(id, network(name), "joins network", evidence);
    }
    const args = Array.isArray(raw.command)
      ? raw.command.join(" ")
      : typeof raw.command === "string"
        ? raw.command
        : "";
    for (const match of args.matchAll(/support_ai\.(\w+)/g)) {
      edge(id, file(`src/support_ai/${match[1]}.py`), "runs module", evidence);
    }
    for (const [setting, value] of Object.entries(raw.environment ?? {})) {
      if (
        !/_(URL|ENDPOINT|PROXY|BROKER)$/.test(setting) ||
        typeof value !== "string"
      )
        continue;
      const match =
        /\b(postgres|redis|rabbitmq|keycloak|s3|gapgpt-proxy)(?=[:/]|$)/g;
      for (const target of value.matchAll(match)) {
        const name = target[1];
        const protocol = {
          postgres: "SQL",
          redis: "Redis protocol",
          rabbitmq: "AMQP",
          keycloak: "OIDC",
          s3: "S3 over HTTP",
          "gapgpt-proxy": "HTTP",
        }[name];
        edge(id, service(name), protocol, evidence);
      }
    }
  }
  for (const [path, owner] of [
    ["deploy/edge-nginx.conf.template", "edge"],
    ["deploy/storage-nginx.conf", "s3"],
  ]) {
    const code = files.get(path);
    if (!code) continue;
    for (const match of code.matchAll(
      /set\s+(\$\w+)\s+https?:\/\/([\w-]+):\d+/g,
    )) {
      const prefix = code.slice(0, match.index);
      const line =
        lineAt(code, (part) => part.trim() === match[0] + ";") ||
        prefix.split("\n").length;
      edge(
        service(owner),
        service(match[2]),
        "HTTP reverse proxy",
        ref(path, line),
      );
    }
  }
  const main = "src/support_ai/api.py";
  const apiLine = (needle) =>
    ref(
      main,
      lineAt(files.get(main), (line) => line.includes(needle)),
    );
  edge(
    service("api"),
    "application:backend",
    "serves API",
    ref(
      "compose.yaml",
      lineAt(files.get("compose.yaml"), (line) => /^  api:/.test(line)),
    ),
  );
  edge(
    "application:backend",
    service("redis"),
    "Redis protocol",
    apiLine("Redis.from_url"),
  );
  edge(
    "application:backend",
    service("s3"),
    "S3 over HTTP",
    apiLine("S3Storage.from_file"),
  );
  edge(
    "application:backend",
    service("postgres"),
    "SQL",
    apiLine("async_engine(config)"),
  );
  edge(
    "application:backend",
    service("keycloak"),
    "OIDC verification",
    apiLine("OIDCVerifier(config"),
  );
  edge(
    service("postgres"),
    "application:database",
    "hosts schema",
    ref("migrations/env.py"),
  );
  const nginx = "deploy/edge-nginx.conf.template";
  if (files.get(nginx)?.includes("workspace-config.json")) {
    edge(
      service("edge"),
      "application:frontend",
      "serves workspace",
      ref(
        nginx,
        lineAt(files.get(nginx), (line) => line.includes("try_files")),
      ),
    );
  }
  const realm = "deploy/support-realm.json";
  if (files.has(realm)) {
    const data = JSON.parse(files.get(realm));
    for (const value of data.clients ?? []) {
      if (!nameSafe(value.clientId)) continue;
      const path = ref(
        realm,
        lineAt(files.get(realm), (line) =>
          line.includes(`"${value.clientId}"`),
        ),
      );
      const id = entity(
        "oidc:client:" + value.clientId,
        value.clientId,
        "identity",
        "security",
        path,
        {
          parent: service("keycloak"),
          description: "OIDC client declaration.",
          metadata: {
            publicClient: value.publicClient === true,
            serviceAccounts: value.serviceAccountsEnabled === true,
          },
        },
      );
      edge(id, service("keycloak"), "OIDC client", path);
      if (value.clientId === "support-browser" && value.publicClient) {
        const user = entity(
          "actor:browser",
          "Workspace user",
          "actor",
          "context",
          path,
          {
            description:
              "Browser identity boundary described by the public OIDC client.",
          },
        );
        edge(user, "application:frontend", "browser session", path);
        edge("application:frontend", id, "OIDC sign-in", path);
        edge(
          "application:frontend",
          service("edge"),
          "same-origin HTTP",
          ref("frontend/src/api/client.ts", 34),
        );
      }
    }
  }
  const broker = "src/support_ai/broker.py";
  const brokerCode = files.get(broker);
  const match = brokerCode?.match(/^WORK_QUEUES\s*=\s*\(([^\n]+)\)/m);
  if (match) {
    for (const [, key] of match[1].matchAll(/"([\w-]+)"/g)) {
      const evidence = ref(
        broker,
        lineAt(brokerCode, (line) => line.startsWith("WORK_QUEUES")),
      );
      const id = entity(
        "queue:" + key,
        key,
        "queue",
        "infrastructure",
        evidence,
        {
          parent: service("rabbitmq"),
          description: "Queue name declared in the broker's work queue tuple.",
        },
      );
      edge(service("rabbitmq"), id, "declares queue", evidence);
      edge(
        service("worker-" + key),
        id,
        "consumes queue",
        entities.get(service("worker-" + key))?.sources[0],
      );
    }
  }
  const proxy = "deploy/gapgpt_proxy.py";
  if (files.get(proxy)?.includes("api.gapgpt.ir")) {
    const evidence = ref(
      proxy,
      lineAt(files.get(proxy), (line) => line.includes("api.gapgpt.ir")),
    );
    entity("external:gapgpt", "GapGPT", "external", "context", evidence, {
      description:
        "Optional external inference boundary declared by the proxy.",
    });
    edge(
      service("gapgpt-proxy"),
      "external:gapgpt",
      "HTTPS inference",
      evidence,
    );
  }
  const overlay = "compose.local-ml.yaml";
  const socketLine = files
    .get(overlay)
    ?.split("\n")
    .findIndex((line) => line.includes("SUPPORT_AI_ML_SOCKET:"));
  if (socketLine >= 0 && files.has("src/support_ai/local_ml/supervisor.py")) {
    const evidence = ref(overlay, socketLine + 1);
    const runtime = entity(
      "runtime:local-ml",
      "Local ML supervisor",
      "service",
      "infrastructure",
      [evidence, ref("src/support_ai/local_ml/supervisor.py")],
      {
        parent: "application:infrastructure",
        description:
          "Optional host-side model execution through a Unix socket.",
      },
    );
    for (const name of ["worker-audio", "worker-text", "worker-routing"]) {
      edge(service(name), runtime, "Unix socket (ML overlay)", evidence);
    }
    const assets = "src/support_ai/local_ml/assets.py";
    const source = files.get(assets);
    if (source)
      for (const [model, adapter, className] of [
        ["Taraneh-WLarge", "asr", "Taraneh"],
        ["Mizan-v3-3B", "mizan", "Mizan"],
      ]) {
        const row = source
          .split("\n")
          .findIndex(
            (line) => line.includes("models--") && line.includes(model),
          );
        if (row < 0) continue;
        const reference = ref(assets, row + 1);
        const checkpoint = entity(
          "model:" + model,
          model,
          "model",
          "infrastructure",
          reference,
          {
            parent: runtime,
            description:
              "Pinned local model asset declared by the host adapter.",
          },
        );
        edge(runtime, checkpoint, "requires local asset", reference);
        edge(
          `symbol:src/support_ai/local_ml/${adapter}.py#${className}`,
          checkpoint,
          "loads model",
          reference,
        );
      }
  }
  for (const path of ["Dockerfile"]) {
    if (!files.has(path)) continue;
    files
      .get(path)
      .split("\n")
      .forEach((text, index) => {
        const stage = /^FROM\s+\S+\s+AS\s+([\w-]+)/i.exec(text);
        if (!stage) return;
        const evidence = ref(path, index + 1);
        const id = entity(
          `docker:${path}#${stage[1]}`,
          stage[1],
          "infrastructure",
          "infrastructure",
          evidence,
          { parent: file(path), description: "Docker build stage." },
        );
        edge(file(path), id, "build stage", evidence);
      });
  }
}

const processes = [
  ["ingestion", "Durable call registration", "registration", "register"],
  ["delivery", "Outbox delivery", "publisher", "dispatch_one"],
  ["worker", "Worker lease and execution", "worker", "task"],
  ["routing", "Routing and ticket effects", "pipeline", "_routing"],
  ["review", "Human review disposition", "reviews", "_resolve"],
  ["ticket", "Ticket commands", "support_commands", "_ticket_command"],
  ["reprocess", "Call reprocessing", "support_commands", "reprocess"],
  ["recording", "Recording access", "recordings", "audio"],
  ["identity", "Authenticated request", "auth", "active_principal"],
  ["inference", "Real inference dispatch", "real_pipeline", "execute"],
];

export function addWorkflows(graph, facts, symbol) {
  for (const [key, name, module, entry] of processes) {
    const path = `src/support_ai/${module}.py`;
    const anchor = symbol(path, entry);
    const origin = graph.entities.get(anchor)?.sources[0];
    if (!origin) continue;
    const id = graph.entity(
      "workflow:" + key,
      name,
      "workflow",
      "workflow",
      origin,
      {
        description:
          "Static code path. Branches list source order within each function.",
        metadata: { anchor },
      },
    );
    graph.edge(id, anchor, "entry point", origin);
  }
  const known = new Set(
    processes
      .map(([, , module]) => module)
      .concat("workflow", "ticket_effects", "gapgpt_state"),
  );
  for (const [path, data] of Object.entries(facts)) {
    const decisions = new Map();
    if (
      !known.has(path.split("/").at(-1)?.replace(/\.py$/, "")) ||
      !path.startsWith("src/support_ai/")
    )
      continue;
    const ordinal = new Map();
    for (const branch of data.branches ?? []) {
      const owner = symbol(path, branch.owner);
      if (!graph.entities.has(owner) || !branch.owner) continue;
      const key = owner + ":" + branch.kind + ":" + branch.label;
      const next = ordinal.get(key) ?? 0;
      ordinal.set(key, next + 1);
      const evidence = ref(path, branch.line);
      const id = graph.entity(
        `decision:${key}:${next}`,
        branch.label,
        branch.kind === "operation"
          ? "operation"
          : branch.kind === "Raise" || branch.kind === "ExceptHandler"
            ? "warning"
            : "decision",
        "workflow",
        evidence,
        {
          parent: owner,
          method: "Python AST",
          description: `${branch.kind} in ${branch.owner}`,
          metadata: { statement: branch.kind },
        },
      );
      const [parentLine, label] = branch.context ?? [];
      const decision = decisions.get(owner + ":" + parentLine);
      if (branch.kind === "If") decisions.set(owner + ":" + branch.line, id);
      graph.edge(
        decision ?? owner,
        id,
        decision
          ? label
          : branch.kind === "operation"
            ? "performs operation"
            : "contains branch",
        evidence,
      );
    }
  }
}

export function analyzeHealth(graph, facts, symbol) {
  const imported = new Map(),
    indegree = new Map();
  for (const e of graph.relationships.values()) {
    indegree.set(e.target, (indegree.get(e.target) ?? 0) + 1);
    if (e.type === "imports" && e.target.startsWith("file:")) {
      if (!imported.has(e.source)) imported.set(e.source, []);
      imported.get(e.source).push(e.target);
    }
  }
  function report(kind, severity, explanation, nodes, confidence) {
    const evidence = nodes.flatMap(
      (id) => graph.entities.get(id)?.sources.slice(0, 1) ?? [],
    );
    if (evidence.length)
      graph.findings.push({
        kind,
        severity,
        explanation,
        entities: nodes,
        confidence,
        evidence,
        status: confidence === 1 ? "static observation" : "heuristic",
      });
  }
  const done = new Set(),
    active = new Set(),
    trail = [],
    cycles = new Set();
  function visit(id) {
    if (active.has(id)) {
      const nodes = trail.slice(trail.indexOf(id));
      const key = [...nodes].sort().join("|");
      if (!cycles.has(key)) {
        cycles.add(key);
        report(
          "Circular import",
          "warning",
          "Import edges form a cycle in the static graph.",
          nodes,
          1,
        );
      }
      return;
    }
    if (done.has(id)) return;
    active.add(id);
    trail.push(id);
    for (const target of imported.get(id) ?? []) visit(target);
    trail.pop();
    active.delete(id);
    done.add(id);
  }
  for (const id of imported.keys()) visit(id);
  const shapes = new Map();
  for (const [path, data] of Object.entries(facts)) {
    if (!path.startsWith("src/support_ai/")) continue;
    for (const definition of data.definitions ?? []) {
      if (!definition.shape) continue;
      const group = shapes.get(definition.shape) ?? [];
      shapes.set(definition.shape, [...group, symbol(path, definition.name)]);
    }
  }
  for (const nodes of shapes.values()) {
    if (nodes.length > 1)
      report(
        "Similar control structure",
        "info",
        "These functions share an AST statement shape. Review manually for potential duplication.",
        nodes,
        0.45,
      );
  }
  for (const item of graph.entities.values()) {
    const outgoing = imported.get(item.id)?.length ?? 0;
    const incoming = indegree.get(item.id) ?? 0;
    if (outgoing >= 14)
      report(
        "Module coupling",
        "info",
        `${outgoing} local imports widen the change surface.`,
        [item.id],
        0.75,
      );
    if (incoming >= 18 && !item.id.startsWith("application:"))
      report(
        "High fan-in",
        "info",
        `${incoming} static relationships target this entity. Review dependents before changing its contract.`,
        [item.id],
        1,
      );
    if (
      item.type === "endpoint" &&
      !item.metadata.security?.length &&
      item.metadata.path.startsWith("/api/v1/")
    ) {
      report(
        "Security declaration review",
        "warning",
        "OpenAPI declares no security requirement. Review controller and middleware policy for this operation.",
        [item.id],
        0.65,
      );
    }
    if (
      item.type === "function" &&
      item.layer === "backend" &&
      item.sources[0].end - item.sources[0].line >= 120
    ) {
      report(
        "Large function",
        "info",
        "This function spans at least 120 lines. Review its orchestration, branching and transaction scope.",
        [item.id],
        0.8,
      );
    }
    if (item.type === "module" && incoming === 0 && !/\/__/.test(item.id)) {
      report(
        "No resolved static dependents",
        "info",
        "May be an entry point or dynamically loaded. Verify usage before removal.",
        [item.id],
        0.4,
      );
    }
  }
}
