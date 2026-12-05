import ELK from "elkjs/lib/elk-api.js";
import workerUrl from "elkjs/lib/elk-worker.min.js?url";

export function createLayoutEngine() {
  const elk = new ELK({ workerFactory: () => new Worker(workerUrl) });
  return {
    async layout(
      direction: string,
      nodes: { id: string; width: number; height: number }[],
      edges: { id: string; source: string; target: string }[],
    ) {
      const result = await elk.layout({
        id: "root",
        layoutOptions: {
          "elk.algorithm": "layered",
          "elk.direction": direction,
          "elk.spacing.nodeNode": "42",
          "elk.layered.spacing.nodeNodeBetweenLayers": "90",
          "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
        },
        children: nodes,
        edges: edges
          .filter((edge) => edge.source !== edge.target)
          .map((edge) => ({
            id: edge.id,
            sources: [edge.source],
            targets: [edge.target],
          })),
      });
      return Object.fromEntries(
        (result.children ?? []).map((node) => [
          node.id,
          { x: node.x ?? 0, y: node.y ?? 0 },
        ]),
      );
    },
    close: () => elk.terminateWorker(),
  };
}
