export type Source = { path: string; line: number; end?: number };
export type Parameter = { name: string; type?: string };
export type Column = {
  name: string;
  type: string;
  primary: boolean;
  nullable: boolean;
  unique: boolean;
  default?: string;
  references: string[];
};
export type Metadata = {
  columns?: Column[];
  indexes?: {
    name: string;
    columns: string[];
    unique: boolean;
    partial: boolean;
  }[];
  primary?: string[];
  unique?: string[][];
  migrations?: string[];
  methods?: string[];
  method?: string;
  path?: string;
  controller?: string;
  capabilities?: string[];
  permissions?: string[];
  accessHints?: string[];
  services?: string[];
  tables?: string[];
  security?: Record<string, string[]>[];
  responses?: Record<string, unknown>;
  requestBody?: unknown;
  parameters?: Parameter[];
  returns?: string;
  fields?: Parameter[];
  preview?: string;
  anchor?: string;
  directory?: string;
  [key: string]: unknown;
};
export type Entity = {
  id: string;
  name: string;
  type: string;
  layer: string;
  description: string;
  parent: string | null;
  sources: Source[];
  evidence: Source[];
  confidence: number;
  method: string;
  status: string;
  dependencies: string[];
  relationships: string[];
  metadata: Metadata;
};
export type Edge = {
  id: string;
  source: string;
  target: string;
  type: string;
  evidence: Source[];
  confidence: number;
  status: string;
  sourceField?: string;
  targetField?: string;
  cardinality?: string;
};
export type Finding = {
  kind: string;
  severity?: string;
  explanation: string;
  evidence: Source[];
  entities?: string[];
  confidence?: number;
  status?: string;
  owner?: string;
};
export type Model = {
  schemaVersion: number;
  fingerprint: string;
  commit: string;
  extractedAt: string;
  entities: Entity[];
  relationships: Edge[];
  findings: Finding[];
  unresolved: Finding[];
  coverage: {
    files: number;
    python: number;
    typescript: number;
    elapsedMs: number;
    changedAst: number;
    contractOperations: number;
    declaredTables: number;
  };
  schemas: Record<string, unknown>;
};
export type View =
  | "system"
  | "backend"
  | "frontend"
  | "database"
  | "api"
  | "workflows"
  | "dependencies"
  | "security"
  | "infrastructure";
export type Position = {
  x: number;
  y: number;
  width?: number;
  height?: number;
};
export type Filters = {
  method: string;
  module: string;
  permission: string;
  service: string;
};
export type Snapshot = {
  id: string;
  commit: string;
  extractedAt: string;
  entities: number;
  relationships: number;
};
export const emptyFilters: Filters = {
  method: "",
  module: "",
  permission: "",
  service: "",
};

export function cleanName(value: string) {
  return value.trim().slice(0, 100);
}
export function localEntity(
  name: string,
  type: string,
  parent: string | null,
  metadata: Metadata = {},
): Entity {
  return {
    id: "local:" + crypto.randomUUID(),
    name: cleanName(name),
    type,
    parent,
    layer: "proposed",
    description: "",
    sources: [],
    evidence: [],
    confidence: 0,
    method: "Manual",
    status: "proposed",
    dependencies: [],
    relationships: [],
    metadata,
  };
}
