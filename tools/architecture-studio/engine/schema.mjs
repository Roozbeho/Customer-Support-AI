import { createHash } from "node:crypto";

export const digest = (value) =>
  createHash("sha256").update(value).digest("hex");
export const canonical = (value) =>
  JSON.stringify(value, (_, item) =>
    item && typeof item === "object" && !Array.isArray(item)
      ? Object.fromEntries(
          Object.entries(item).sort(([a], [b]) => a.localeCompare(b)),
        )
      : item,
  );

export function createGraph() {
  const entities = new Map(),
    relationships = new Map(),
    findings = [],
    unresolved = [];
  function entity(id, name, type, layer, source, extra = {}) {
    const sources = source ? (Array.isArray(source) ? source : [source]) : [];
    entities.set(id, {
      id,
      name,
      type,
      layer,
      description: "",
      parent: null,
      sources,
      evidence: sources.map((reference) => ({
        ...reference,
        observation: type,
      })),
      confidence: 1,
      method: "static",
      status: "declared",
      metadata: {},
      ...extra,
    });
    return id;
  }
  function edge(source, target, type, evidence, extra = {}) {
    if (
      (source === target && type !== "foreign key") ||
      !entities.has(source) ||
      !entities.has(target)
    )
      return;
    const id =
      "relation:" +
      digest(
        canonical([source, target, type, extra.sourceField, extra.targetField]),
      ).slice(0, 24);
    const previous = relationships.get(id);
    if (previous) {
      if (
        evidence &&
        previous.evidence.length < 6 &&
        !previous.evidence.some(
          (item) => item.path === evidence.path && item.line === evidence.line,
        )
      )
        previous.evidence.push(evidence);
      return;
    }
    relationships.set(id, {
      id,
      source,
      target,
      type,
      evidence: evidence ? [evidence] : [],
      status: "declared",
      confidence: 1,
      ...extra,
    });
  }
  return { entities, relationships, findings, unresolved, entity, edge };
}

export function validate(model, sourceLines) {
  const errors = [];
  if (model.schemaVersion !== 1)
    errors.push("Unsupported model schema version.");
  const nodes = new Map();
  for (const node of model.entities) {
    if (nodes.has(node.id)) errors.push("Duplicate entity " + node.id);
    nodes.set(node.id, node);
    if (!node.sources.length || !node.evidence.length)
      errors.push("Entity missing evidence " + node.id);
  }
  function check(ref) {
    if (
      !ref.path ||
      /(^|\/)\.\.(\/|$)/.test(ref.path) ||
      !Number.isInteger(ref.line) ||
      ref.line < 1 ||
      (sourceLines &&
        (!sourceLines.has(ref.path) ||
          ref.line > sourceLines.get(ref.path) ||
          (ref.end && ref.end > sourceLines.get(ref.path))))
    )
      errors.push("Invalid source reference " + ref.path);
  }
  for (const node of nodes.values()) {
    node.sources.forEach(check);
    const visited = new Set([node.id]);
    let cursor = node.parent;
    while (cursor) {
      if (visited.has(cursor) || !nodes.has(cursor)) {
        errors.push("Invalid hierarchy for " + node.id);
        break;
      }
      visited.add(cursor);
      cursor = nodes.get(cursor).parent;
    }
  }
  const edges = new Set();
  for (const edge of model.relationships) {
    if (edges.has(edge.id)) errors.push("Duplicate relationship " + edge.id);
    edges.add(edge.id);
    const source = nodes.get(edge.source),
      target = nodes.get(edge.target);
    if (!source || !target || !edge.evidence.length)
      errors.push("Invalid relationship " + edge.id);
    if (
      edge.sourceField &&
      (!source?.metadata.columns?.some((c) => c.name === edge.sourceField) ||
        !target?.metadata.columns?.some((c) => c.name === edge.targetField))
    )
      errors.push("Invalid FK handles " + edge.id);
    edge.evidence.forEach(check);
  }
  for (const entry of [...model.findings, ...model.unresolved])
    entry.evidence.forEach(check);
  return errors;
}

function changes(before, after, select) {
  const old = new Map(before.map((item) => [item.id, item]));
  const next = new Map(after.map((item) => [item.id, item]));
  return {
    added: after.filter((item) => !old.has(item.id)),
    removed: before.filter((item) => !next.has(item.id)),
    modified: after
      .filter(
        (item) =>
          old.has(item.id) &&
          canonical(select(old.get(item.id))) !== canonical(select(item)),
      )
      .map((item) => ({ before: old.get(item.id), after: item })),
  };
}

export function compare(before, after) {
  return {
    entities: changes(
      before.entities,
      after.entities,
      ({ sources, evidence, ...rest }) => rest,
    ),
    relationships: changes(
      before.relationships,
      after.relationships,
      ({ evidence, ...rest }) => rest,
    ),
    contractsChanged: canonical(before.schemas) !== canonical(after.schemas),
  };
}
