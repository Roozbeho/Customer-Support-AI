import type { Edge, Entity, Filters, Model, View } from "./model";

export function indexGraph(model: Pick<Model, "entities" | "relationships">) {
  const nodes = new Map(model.entities.map((node) => [node.id, node]));
  const outgoing = new Map<string, Edge[]>(),
    incoming = new Map<string, Edge[]>();
  const children = new Map<string | null, Entity[]>();
  for (const edge of model.relationships) {
    if (!outgoing.has(edge.source)) outgoing.set(edge.source, []);
    if (!incoming.has(edge.target)) incoming.set(edge.target, []);
    outgoing.get(edge.source)!.push(edge);
    incoming.get(edge.target)!.push(edge);
  }
  for (const entity of model.entities) {
    if (!children.has(entity.parent)) children.set(entity.parent, []);
    children.get(entity.parent)!.push(entity);
  }
  const search = model.entities.map((entity) => ({
    id: entity.id,
    text: [
      entity.name,
      entity.type,
      entity.layer,
      ...entity.sources.map((ref) => ref.path),
    ]
      .join(" ")
      .toLowerCase(),
  }));
  return { nodes, outgoing, incoming, children, search };
}
export type Index = ReturnType<typeof indexGraph>;
export type Direction = "incoming" | "outgoing" | "both";
export function walk(
  index: Index,
  start: string,
  levels: number,
  direction: Direction,
  filter: (edge: Edge) => boolean = () => true,
) {
  const visited = new Map([[start, 0]]);
  let queue = [start];
  for (let depth = 1; depth <= levels && queue.length; depth++) {
    const next = [];
    for (const id of queue) {
      const links = [
        ...(direction === "incoming" ? [] : (index.outgoing.get(id) ?? [])),
        ...(direction === "outgoing" ? [] : (index.incoming.get(id) ?? [])),
      ];
      for (const edge of links) {
        const to = edge.source === id ? edge.target : edge.source;
        if (!visited.has(to) && filter(edge)) {
          visited.set(to, depth);
          next.push(to);
        }
      }
    }
    queue = next;
  }
  return visited;
}
export function findPath(
  index: Index,
  start: string,
  end: string,
  direction: Direction = "outgoing",
) {
  const parent = new Map<string, string | null>([[start, null]]);
  const queue = [start];
  for (let i = 0; i < queue.length; i++) {
    const cursor = queue[i];
    if (cursor === end) {
      const path = [];
      let id: string | null = cursor;
      while (id) {
        path.unshift(id);
        id = parent.get(id) ?? null;
      }
      return path;
    }
    const adjacent = [
      ...(direction === "incoming"
        ? []
        : (index.outgoing.get(cursor) ?? []).map((e) => e.target)),
      ...(direction === "outgoing"
        ? []
        : (index.incoming.get(cursor) ?? []).map((e) => e.source)),
    ];
    for (const id of adjacent) {
      if (!parent.has(id)) {
        parent.set(id, cursor);
        queue.push(id);
      }
    }
  }
  return [];
}
export function searchGraph(index: Index, query: string, limit = 30) {
  const term = query.trim().toLowerCase();
  if (!term) return [];
  const tokens = term.split(/\s+/);
  return index.search
    .filter(({ text }) => tokens.every((token) => text.includes(token)))
    .sort(
      (a, b) =>
        Number(index.nodes.get(b.id)?.name.toLowerCase().startsWith(term)) -
        Number(index.nodes.get(a.id)?.name.toLowerCase().startsWith(term)),
    )
    .slice(0, limit)
    .map(({ id }) => index.nodes.get(id)!);
}

const actionable = new Set([
  "entry point",
  "calls",
  "references table",
  "contains branch",
  "performs operation",
  "condition true",
  "condition false",
  "uses",
]);
const context = [
  "actor:browser",
  "application:frontend",
  "deploy:service:edge",
  "application:backend",
  "deploy:service:postgres",
  "deploy:service:redis",
  "deploy:service:rabbitmq",
  "deploy:service:keycloak",
  "deploy:service:seaweedfs",
  "deploy:service:s3",
  "deploy:service:api",
  "external:gapgpt",
  "deploy:service:gapgpt-proxy",
];
// Starting positions for the repository's system context. ELK remains available in the layout menu.
export const contextLayout = {
  "actor:browser": { x: 0, y: 12 },
  "application:frontend": { x: 0, y: 120 },
  "deploy:service:edge": { x: 0, y: 228 },
  "deploy:service:keycloak": { x: 0, y: 336 },
  "deploy:service:api": { x: 320, y: 44 },
  "application:backend": { x: 320, y: 152 },
  "deploy:service:rabbitmq": { x: 320, y: 260 },
  "deploy:service:gapgpt-proxy": { x: 320, y: 368 },
  "deploy:service:postgres": { x: 640, y: 12 },
  "deploy:service:redis": { x: 640, y: 112 },
  "deploy:service:s3": { x: 640, y: 212 },
  "deploy:service:seaweedfs": { x: 640, y: 312 },
  "external:gapgpt": { x: 640, y: 412 },
};

const containers = [
  "application:frontend",
  "application:backend",
  "application:database",
  "application:infrastructure",
  "application:tests",
];
function matches(entity: Entity, filters: Filters) {
  const { metadata } = entity;
  return (
    (!filters.method || metadata.method === filters.method) &&
    (!filters.module ||
      entity.sources.some(({ path }) => path.endsWith("/" + filters.module))) &&
    (!filters.permission ||
      (metadata.accessHints ?? []).includes(filters.permission)) &&
    (!filters.service || metadata.services?.includes(filters.service))
  );
}

export function projectGraph(
  index: Index,
  options: {
    view: View;
    level: number;
    scope: string;
    selection: string;
    depth: number;
    direction: Direction;
    focus: boolean;
    hidden: string[];
    filters: Filters;
    workflow: string;
    path: string[];
  },
) {
  const {
    view,
    level,
    scope,
    selection,
    focus,
    depth,
    direction,
    hidden,
    filters,
    workflow,
    path,
  } = options;
  const all = [...index.nodes.values()];
  const type = (kind: string) => all.filter((node) => node.type === kind);
  const resolve = (ids: Iterable<string>) =>
    [...ids]
      .map((id) => index.nodes.get(id))
      .filter((node): node is Entity => !!node);
  let group: Entity[];
  if (path.length) group = resolve(path);
  else if (view === "dependencies" || focus) {
    group = selection
      ? resolve(walk(index, selection, depth, direction).keys())
      : resolve(containers);
  } else if (view === "workflows" && workflow) {
    group = resolve(
      walk(index, workflow, depth + 2, "outgoing", (link) =>
        actionable.has(link.type),
      ).keys(),
    );
  } else if (
    scope &&
    view === "database" &&
    index.nodes.get(scope)?.type === "table"
  ) {
    group = resolve(
      walk(
        index,
        scope,
        1,
        "both",
        (edge) => edge.type === "foreign key",
      ).keys(),
    );
  } else if (
    scope &&
    view === "frontend" &&
    index.nodes.get(scope)?.type === "page"
  ) {
    const providers = new Set([
      "renders",
      "loads",
      "calls",
      "HTTP request",
      "nests route",
    ]);
    group = resolve(
      walk(index, scope, 5, "outgoing", (edge) =>
        providers.has(edge.type),
      ).keys(),
    );
  } else if (scope && index.nodes.get(scope)?.type === "endpoint") {
    const transit = new Set([
      "handled by",
      "calls",
      "references table",
      "declares response",
      "authenticated request",
      "uses",
    ]);
    const routes = walk(index, scope, 4, "outgoing", (edge) =>
      transit.has(edge.type),
    );
    const clients = (index.incoming.get(scope) ?? []).map(
      (edge) => edge.source,
    );
    group = resolve([...routes.keys(), ...clients]);
  } else if (scope) {
    const parent = index.nodes.get(scope);
    const children = index.children.get(scope) ?? [];
    const peers = resolve(
      walk(
        index,
        scope,
        1,
        "both",
        (edge) => edge.type !== "wraps request",
      ).keys(),
    ).slice(0, 32);
    group = [...(parent ? [parent] : []), ...children, ...peers];
  } else {
    switch (view) {
      case "system":
        group =
          level === 1
            ? resolve(context)
            : level === 2
              ? resolve(containers).concat(
                  all.filter((node) => node.id.startsWith("deploy:service:")),
                )
              : all.filter(
                  (node) =>
                    ["module", "service", "repository", "group"].includes(
                      node.type,
                    ) && !["tests", "workflow"].includes(node.layer),
                );
        break;
      case "frontend":
        group = all
          .filter(
            (node) =>
              node.layer === "frontend" &&
              (node.type === "page" ||
                node.id === "file:frontend/src/app/App.tsx" ||
                node.type === "authentication" ||
                (node.type === "component" && node.parent?.includes("/app/"))),
          )
          .concat(
            resolve(
              all
                .filter(
                  (node) => node.layer === "frontend" && node.type === "page",
                )
                .flatMap((node) =>
                  (index.outgoing.get(node.id) ?? []).map(
                    (edge) => edge.target,
                  ),
                ),
            ),
          );
        break;
      case "backend":
        group = all
          .filter(
            (node) =>
              ["backend", "database"].includes(node.layer) &&
              node.id.startsWith("file:") &&
              !["package", "migration"].includes(node.type),
          )
          .concat(type("middleware"));
        break;
      case "database":
        group = type("table");
        break;
      case "api":
        group = type("endpoint").filter((node) => matches(node, filters));
        break;
      case "workflows":
        group = type("workflow");
        break;
      case "security":
        group = all.filter(
          (node) =>
            node.type === "authentication" ||
            node.layer === "security" ||
            node.type === "middleware" ||
            node.id.startsWith("actor:") ||
            node.metadata.permissions?.length ||
            [
              "deploy:service:edge",
              "deploy:network:data",
              "deploy:network:storage",
              "external:gapgpt",
            ].includes(node.id),
        );
        break;
      case "infrastructure":
        group = all.filter(
          (node) =>
            node.id.startsWith("deploy:") ||
            node.id.startsWith("ci:") ||
            node.id.startsWith("queue:") ||
            node.id.startsWith("docker:") ||
            node.id.startsWith("runtime:") ||
            node.id.startsWith("model:") ||
            node.id.startsWith("external:"),
        );
        break;
    }
  }
  const levelNodes = [
    ...new Map(
      [
        ...group,
        ...all.filter(
          (node) =>
            node.layer === "proposed" &&
            (node.parent ?? "") === scope &&
            (!path.length || path.includes(node.id)),
        ),
      ].map((node) => [node.id, node]),
    ).values(),
  ].filter((node) => !hidden.includes(node.layer));
  const visible = levelNodes.slice(0, 130);
  const ids = new Set(visible.map((node) => node.id));
  const edges = visible
    .flatMap((node) => index.outgoing.get(node.id) ?? [])
    .filter((edge) => ids.has(edge.target));
  return {
    nodes: visible,
    edges,
    truncated: levelNodes.length - visible.length,
  };
}
