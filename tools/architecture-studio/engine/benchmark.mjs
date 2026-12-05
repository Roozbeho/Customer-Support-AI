import { performance } from "node:perf_hooks";
import { extract, inventory } from "./extract.mjs";
import { indexGraph, searchGraph } from "../src/graph.ts";

const scan = inventory();
const cold = extract(scan);
const warm = extract(inventory(), cold.cache);
const indexing = performance.now();
const index = indexGraph(warm.result);
const indexMs = performance.now() - indexing;
const terms = [
  "api",
  "call detail",
  "worker",
  "ticket",
  "postgres",
  "authentication",
  "oidc",
  "recording",
];
const start = performance.now();
for (let i = 0; i < 40; i++) for (const term of terms) searchGraph(index, term);
console.log(
  JSON.stringify(
    {
      files: scan.files.size,
      entities: warm.result.entities.length,
      relationships: warm.result.relationships.length,
      coldExtractionMs: cold.result.coverage.elapsedMs,
      warmExtractionMs: warm.result.coverage.elapsedMs,
      warmChangedAst: warm.result.coverage.changedAst,
      browserIndexAlgorithmMs: Number(indexMs.toFixed(2)),
      meanSearchMs: Number(
        ((performance.now() - start) / (40 * terms.length)).toFixed(2),
      ),
    },
    null,
    2,
  ),
);
