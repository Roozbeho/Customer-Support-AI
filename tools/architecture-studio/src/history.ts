import type { Edge, Entity, Model } from "./model";

function signature(value: Entity | Edge) {
  const { evidence, ...rest } = value;
  if ("metadata" in rest) {
    const { sources, relationships, dependencies, ...node } = rest;
    return JSON.stringify(node);
  }
  return JSON.stringify(rest);
}
function diff<T extends Entity | Edge>(before: T[], after: T[]) {
  const earlier = new Map(before.map((item) => [item.id, item]));
  const later = new Set(after.map((item) => item.id));
  const removed = before.filter((item) => !later.has(item.id));
  const marks: Record<string, string> = Object.fromEntries(
    removed.map((item) => [item.id, "removed"]),
  );
  for (const item of after) {
    const previous = earlier.get(item.id);
    if (!previous) marks[item.id] = "added";
    else if (signature(previous) !== signature(item))
      marks[item.id] = "modified";
  }
  return { removed, marks };
}

export function compareModel(
  before: Pick<Model, "entities" | "relationships">,
  after: Pick<Model, "entities" | "relationships">,
) {
  const entities = diff(before.entities, after.entities);
  const links = diff(before.relationships, after.relationships);
  const marks = { ...entities.marks, ...links.marks };
  return {
    entities: [...after.entities, ...entities.removed],
    relationships: [...after.relationships, ...links.removed],
    marks,
    totals: Object.values(marks).reduce(
      (result, change) => ({ ...result, [change]: (result[change] ?? 0) + 1 }),
      {} as Record<string, number>,
    ),
  };
}
