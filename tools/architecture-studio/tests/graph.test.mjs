import assert from "node:assert/strict";
import test from "node:test";
import {
  findPath,
  indexGraph,
  projectGraph,
  searchGraph,
  walk,
} from "../src/graph.ts";
import { compareModel } from "../src/history.ts";
import { mergeProposal } from "../src/store.ts";

const entities = ["a", "b", "c"].map((id) => ({
  id,
  name: id === "c" ? "PostgreSQL table" : id,
  parent: null,
  type: "module",
  layer: "backend",
  sources: [{ path: "src/actual.py", line: 1 }],
  metadata: {},
}));
const relationships = [
  { id: "ab", source: "a", target: "b", type: "calls", evidence: [] },
  { id: "bc", source: "b", target: "c", type: "calls", evidence: [] },
  { id: "ca", source: "c", target: "a", type: "calls", evidence: [] },
];
const baseline = { entities, relationships };
const index = indexGraph(baseline);

test("resolves directed shortest paths and bounded reverse impact through a cycle", () => {
  assert.deepEqual(findPath(index, "a", "c"), ["a", "b", "c"]);
  assert.deepEqual(findPath(index, "a", "c", "incoming"), ["a", "c"]);
  assert.deepEqual([...walk(index, "a", 1, "incoming").keys()], ["a", "c"]);
  assert.deepEqual(
    [...walk(index, "a", 10, "outgoing").keys()],
    ["a", "b", "c"],
  );
  assert.deepEqual(findPath(index, "a", "missing"), []);
});

test("indexes entity names and source paths and applies dependency filters", () => {
  assert.deepEqual(
    searchGraph(index, "postgresql actual.py").map((item) => item.id),
    ["c"],
  );
  const subgraph = projectGraph(index, {
    view: "dependencies",
    level: 1,
    scope: "",
    selection: "a",
    depth: 1,
    direction: "outgoing",
    focus: false,
    hidden: [],
    workflow: "",
    path: [],
    filters: {},
  });
  assert.deepEqual(
    subgraph.nodes.map((item) => item.id),
    ["a", "b"],
  );
  assert.deepEqual(
    subgraph.edges.map((item) => item.id),
    ["ab"],
  );
});

test("proposal changes preserve actual graph and retain comparison evidence", () => {
  const proposal = {
    nodes: [{ ...entities[2], id: "local:d", layer: "proposed" }],
    edges: [],
    removed: ["c", "ab"],
  };
  const proposed = mergeProposal(entities, relationships, proposal);
  assert.deepEqual(
    proposed.entities.map(({ id }) => id),
    ["a", "b", "local:d"],
  );
  assert.equal(proposed.relationships.length, 0);
  const comparison = compareModel(baseline, proposed);
  assert.deepEqual(comparison.totals, { removed: 4, added: 1 });
  assert.equal(entities.length, 3);
  assert.equal(relationships.length, 3);
});
