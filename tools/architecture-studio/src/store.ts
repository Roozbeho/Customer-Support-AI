import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Edge, Entity, Position, View } from "./model";

export type Proposal = {
  id: string;
  name: string;
  nodes: Entity[];
  edges: Edge[];
  removed: string[];
};
export type SavedView = {
  name: string;
  view: View;
  scope: string;
  level: number;
  positions: Record<string, Position>;
};
type Workspace = {
  positions: Record<string, Record<string, Position>>;
  pins: string[];
  collapsed: string[];
  annotations: Entity[];
  branches: Proposal[];
  activeBranch: string;
  saved: SavedView[];
};
const initial: Workspace = {
  positions: {},
  pins: [],
  collapsed: [],
  annotations: [],
  branches: [
    {
      id: "draft",
      name: "Working proposal",
      nodes: [],
      edges: [],
      removed: [],
    },
  ],
  activeBranch: "draft",
  saved: [],
};
type Studio = {
  workspace: Workspace;
  past: Workspace[];
  future: Workspace[];
  theme: "dark" | "light";
  update: (fn: (workspace: Workspace) => Workspace) => void;
  undo: () => void;
  redo: () => void;
  setTheme: () => void;
};
export const useStudio = create<Studio>()(
  persist(
    (set) => ({
      workspace: initial,
      past: [],
      future: [],
      theme: "dark",
      update: (fn) =>
        set(({ workspace, past }) => ({
          workspace: fn(workspace),
          past: [...past.slice(-39), workspace],
          future: [],
        })),
      undo: () =>
        set(({ workspace, past, future }) =>
          past.length
            ? {
                workspace: past.at(-1)!,
                past: past.slice(0, -1),
                future: [workspace, ...future],
              }
            : {},
        ),
      redo: () =>
        set(({ workspace, past, future }) =>
          future.length
            ? {
                workspace: future[0],
                past: [...past, workspace],
                future: future.slice(1),
              }
            : {},
        ),
      setTheme: () =>
        set(({ theme }) => ({ theme: theme === "dark" ? "light" : "dark" })),
    }),
    {
      name: "support-architecture-workspace-v1",
      partialize: ({ workspace, theme }) => ({ workspace, theme }),
    },
  ),
);

export function mergeProposal(
  entities: Entity[],
  relationships: Edge[],
  branch?: Proposal,
) {
  if (!branch) return { entities, relationships };
  const removed = new Set(branch.removed);
  const remaining = entities.filter((node) => !removed.has(node.id));
  const baseline = new Map(entities.map((node) => [node.id, node]));
  function survivingParent(node: Entity) {
    let parent = node.parent;
    while (parent && removed.has(parent))
      parent = baseline.get(parent)?.parent ?? null;
    return parent;
  }
  return {
    entities: [...remaining, ...branch.nodes].map((node) => ({
      ...node,
      parent: survivingParent(node),
    })),
    relationships: [...relationships, ...branch.edges].filter(
      (edge) =>
        !removed.has(edge.source) &&
        !removed.has(edge.target) &&
        !removed.has(edge.id),
    ),
  };
}

export function editBranch(
  workspace: Workspace,
  mutate: (branch: Proposal) => Proposal,
): Workspace {
  return {
    ...workspace,
    branches: workspace.branches.map((branch) =>
      branch.id === workspace.activeBranch ? mutate(branch) : branch,
    ),
  };
}
