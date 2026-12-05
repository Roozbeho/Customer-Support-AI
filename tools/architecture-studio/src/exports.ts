import type { Edge, Entity, Model, Position } from "./model";

const xml = (value: string) =>
  value.replace(
    /[&<>"']/g,
    (char) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&apos;",
      })[char]!,
  );
const quoted = (value: string) =>
  value.replace(/[\r\n]/g, " ").replace(/"/g, "'");
const mermaid = (value: string) => xml(quoted(value)).replace(/[[\]{}|]/g, " ");
export function download(
  name: string,
  value: BlobPart,
  mime = "text/plain;charset=utf-8",
) {
  const blob = new Blob([value], { type: mime });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export function asMarkdown(nodes: Entity[], edges: Edge[], heading: string) {
  const names = new Map(nodes.map((entity) => [entity.id, entity.name]));
  return (
    `# ${heading}\n\n` +
    nodes
      .map(
        (node) =>
          `## ${node.name}\n\n${node.type} · ${node.status} · ${node.method}\n\n${node.description}\n\n` +
          node.sources
            .map((ref) => `- Source \`${ref.path}:${ref.line}\``)
            .join("\n") +
          (node.metadata.columns?.length
            ? "\n\n" +
              node.metadata.columns
                .map(
                  (column) =>
                    `- \`${column.name}\` ${column.type}${column.primary ? " (PK)" : ""}${column.nullable ? " (nullable)" : ""}`,
                )
                .join("\n")
            : "") +
          "\n\n",
      )
      .join("") +
    "## Relationships\n\n" +
    edges
      .map(
        (edge) =>
          `- ${names.get(edge.source) ?? edge.source} → ${names.get(edge.target) ?? edge.target} · ${edge.type}`,
      )
      .join("\n") +
    "\n"
  );
}
export function asMermaid(nodes: Entity[], edges: Edge[]) {
  const id = new Map(nodes.map((node, i) => [node.id, "n" + i]));
  return (
    "flowchart LR\n" +
    nodes
      .map((node) => `  ${id.get(node.id)}["${mermaid(node.name)}"]`)
      .join("\n") +
    "\n" +
    edges
      .filter((edge) => id.has(edge.source) && id.has(edge.target))
      .map(
        (edge) =>
          `  ${id.get(edge.source)} -->|${mermaid(edge.type)}| ${id.get(edge.target)}`,
      )
      .join("\n")
  );
}
export function asGraphML(nodes: Entity[], edges: Edge[]) {
  const ids = new Set(nodes.map((node) => node.id));
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n' +
    '<graphml xmlns="http://graphml.graphdrawing.org/xmlns"><key id="label" for="all" attr.name="label" attr.type="string"/>' +
    '<graph id="architecture" edgedefault="directed">' +
    nodes
      .map(
        (node) =>
          `<node id="${xml(node.id)}"><data key="label">${xml(node.name)}</data></node>`,
      )
      .join("\n") +
    edges
      .filter((edge) => ids.has(edge.source) && ids.has(edge.target))
      .map(
        (edge) =>
          `<edge id="${xml(edge.id)}" source="${xml(edge.source)}" target="${xml(edge.target)}"><data key="label">${xml(edge.type)}</data></edge>`,
      )
      .join("\n") +
    "</graph></graphml>"
  );
}
export function asDBML(nodes: Entity[], edges: Edge[]) {
  const tables = new Map(
    nodes
      .filter((node) => node.type === "table")
      .map((node) => [node.id, node]),
  );
  return (
    [...tables.values()]
      .map((table) => {
        const {
          columns = [],
          primary = [],
          unique = [],
          indexes = [],
        } = table.metadata;
        return (
          `Table "${quoted(table.name)}" {\n` +
          columns
            .map((field) => {
              const flags = [
                field.primary && primary.length === 1 ? "pk" : "",
                field.nullable ? "" : "not null",
                field.unique ? "unique" : "",
                field.default && !field.default.includes("redacted")
                  ? "default: \`" + field.default.replace(/\x60/g, "") + "\`"
                  : "",
              ].filter(Boolean);
              return `  "${quoted(field.name)}" "${quoted(field.type)}"${flags.length ? " [" + flags.join(", ") + "]" : ""}`;
            })
            .join("\n") +
          (primary.length > 1 ||
          unique.some((set) => set.length > 1) ||
          indexes.length
            ? "\n  indexes {\n" +
              [
                ...(primary.length > 1
                  ? [`    (${primary.map(quoted).join(", ")}) [pk]`]
                  : []),
                ...unique
                  .filter((set) => set.length > 1)
                  .map((set) => `    (${set.map(quoted).join(", ")}) [unique]`),
                ...indexes.map(
                  (index) =>
                    `    (${index.columns.map(quoted).join(", ")}) [name: '${quoted(index.name).replaceAll("'", "")}'${index.unique ? ", unique" : ""}]`,
                ),
              ].join("\n") +
              "\n  }"
            : "") +
          "\n}"
        );
      })
      .join("\n\n") +
    "\n\n" +
    edges
      .filter(
        (edge) =>
          edge.type === "foreign key" &&
          tables.has(edge.source) &&
          tables.has(edge.target),
      )
      .map(
        (edge) =>
          `Ref: "${quoted(tables.get(edge.source)!.name)}"."${quoted(edge.sourceField ?? "")}" > "${quoted(tables.get(edge.target)!.name)}"."${quoted(edge.targetField ?? "")}"`,
      )
      .join("\n")
  );
}

function svgDiagram(
  nodes: Entity[],
  edges: Edge[],
  positions: Record<string, Position>,
) {
  const coords = new Map(
    nodes.map((node, index) => {
      const value = positions[node.id] ?? {
        x: (index % 4) * 275,
        y: Math.floor(index / 4) * 112,
      };
      return [
        node.id,
        {
          ...value,
          width: value.width ?? (node.type === "table" ? 280 : 229),
          height:
            value.height ??
            (node.type === "table"
              ? 64 + (node.metadata.columns?.length ?? 0) * 17
              : 72),
        },
      ];
    }),
  );
  const items = [...coords.values()];
  const left = Math.min(0, ...items.map((point) => point.x)) - 28;
  const top = Math.min(0, ...items.map((point) => point.y)) - 28;
  const width =
    Math.max(280, ...items.map((point) => point.x + point.width)) - left + 28;
  const height =
    Math.max(120, ...items.map((point) => point.y + point.height)) - top + 28;
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="${left} ${top} ${width} ${height}">` +
    '<defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6" fill="#77849c"/></marker></defs>' +
    `<rect x="${left}" y="${top}" width="${width}" height="${height}" fill="#11151d"/>` +
    edges
      .filter((edge) => coords.has(edge.source) && coords.has(edge.target))
      .map((edge) => {
        const a = coords.get(edge.source)!,
          b = coords.get(edge.target)!;
        return `<path d="M ${a.x + a.width} ${a.y + 35} C ${a.x + a.width + 66} ${a.y + 35}, ${b.x - 66} ${b.y + 35}, ${b.x} ${b.y + 35}" fill="none" stroke="#77849c" marker-end="url(#arrow)"/>`;
      })
      .join("") +
    nodes
      .map((entity) => {
        const box = coords.get(entity.id)!;
        return (
          `<g transform="translate(${box.x},${box.y})"><rect rx="9" width="${box.width}" height="${box.height}" fill="#1b2230" stroke="#43516b"/>` +
          `<text x="14" y="23" fill="#9aa9c3" font-family="monospace" font-size="11">${xml(entity.type.toUpperCase())}</text>` +
          `<text x="14" y="46" fill="#f3f5ff" font-family="sans-serif" font-size="14">${xml(entity.name.slice(0, 29))}</text>` +
          (entity.metadata.columns ?? [])
            .map(
              (column, i) =>
                `<text x="14" y="${65 + 17 * i}" fill="#bed5cd" font-family="monospace" font-size="10">${xml(column.name + " " + column.type)}</text>`,
            )
            .join("") +
          "</g>"
        );
      })
      .join("") +
    "</svg>";
  return { svg, width, height };
}

export async function exportDiagram(
  format: string,
  nodes: Entity[],
  edges: Edge[],
  positions: Record<string, Position>,
  model?: Model,
) {
  const slug = model ? "architecture-model" : "architecture-diagram";
  switch (format) {
    case "json":
      return download(
        slug + ".json",
        JSON.stringify(
          model ?? { schemaVersion: 1, entities: nodes, relationships: edges },
          null,
          2,
        ),
        "application/json",
      );
    case "markdown":
      return download(
        slug + ".md",
        asMarkdown(nodes, edges, "Customer Support AI architecture"),
      );
    case "mermaid":
      return download(slug + ".mmd", asMermaid(nodes, edges));
    case "dbml":
      return download(slug + ".dbml", asDBML(nodes, edges));
    case "graphml":
      return download(slug + ".graphml", asGraphML(nodes, edges));
    case "svg":
    case "png": {
      const { svg, width, height } = svgDiagram(nodes, edges, positions);
      if (format === "svg")
        return download(slug + ".svg", svg, "image/svg+xml");
      const url = URL.createObjectURL(
        new Blob([svg], { type: "image/svg+xml" }),
      );
      try {
        const image = new Image();
        image.src = url;
        await image.decode();
        const scale = Math.min(2, 4096 / Math.max(width, height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.ceil(width * scale);
        canvas.height = Math.ceil(height * scale);
        const context = canvas.getContext("2d");
        if (!context) throw new Error("Canvas rendering is unavailable.");
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise<Blob | null>((finish) =>
          canvas.toBlob(finish, "image/png"),
        );
        if (!blob) throw new Error("Unable to render a PNG.");
        download(slug + ".png", blob, "image/png");
      } finally {
        URL.revokeObjectURL(url);
      }
    }
  }
}

export function planMarkdown(
  branch: { name: string; nodes: Entity[]; edges: Edge[]; removed: string[] },
  model: Model,
) {
  const names = new Map(
    [...model.entities, ...branch.nodes].map((node) => [node.id, node.name]),
  );
  const relationshipNames = new Map(
    model.relationships.map((edge) => [
      edge.id,
      `${names.get(edge.source)} → ${names.get(edge.target)} (${edge.type})`,
    ]),
  );
  return (
    `# ${branch.name}\n\nBaseline \`${model.commit}\`\n\n## Proposed implementation\n\n` +
    [
      ...branch.nodes.map(
        (node) => `- Add ${node.type} **${node.name}**. ${node.description}`,
      ),
      ...branch.edges.map(
        (edge) =>
          `- Connect **${names.get(edge.source) ?? edge.source}** to **${names.get(edge.target) ?? edge.target}** (${edge.type}).`,
      ),
      ...branch.removed.map(
        (id) =>
          `- Review removal of **${names.get(id) ?? relationshipNames.get(id) ?? id}** and its dependents.`,
      ),
    ].join("\n") +
    "\n\n## Verification\n\n- Review API and schema compatibility.\n- Verify permissions and affected workflows with regression tests.\n- Regenerate and validate the studio model after implementation.\n"
  );
}
