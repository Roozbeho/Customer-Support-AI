import {
  Activity,
  ArrowLeftRight,
  Box,
  Braces,
  CircleAlert,
  CircleUserRound,
  Cloud,
  Code2,
  Database,
  FileCode2,
  FolderTree,
  GitBranch,
  Globe2,
  HardDrive,
  KeyRound,
  Layers3,
  LayoutGrid,
  ListTree,
  LockKeyhole,
  MessageSquareText,
  Network,
  PanelTop,
  Server,
  ShieldCheck,
  SquareFunction,
  Table2,
  Workflow,
  Zap,
} from "lucide-react";
import type { Entity } from "./model";

export const icons: Record<string, typeof Box> = {
  actor: CircleUserRound,
  application: Box,
  page: PanelTop,
  component: LayoutGrid,
  module: Braces,
  controller: SquareFunction,
  service: Server,
  repository: Layers3,
  function: Code2,
  class: Braces,
  model: FileCode2,
  endpoint: ArrowLeftRight,
  database: Database,
  table: Table2,
  middleware: ShieldCheck,
  authentication: KeyRound,
  identity: LockKeyhole,
  decision: GitBranch,
  event: Zap,
  operation: Activity,
  queue: ListTree,
  cache: Database,
  external: Cloud,
  infrastructure: Server,
  warning: CircleAlert,
  annotation: MessageSquareText,
  network: Network,
  gateway: Globe2,
  storage: HardDrive,
  group: FolderTree,
  hook: GitBranch,
  workflow: Workflow,
  package: Box,
  file: FileCode2,
  test: ShieldCheck,
  pipeline: Workflow,
};
export const labels: Record<string, string> = {
  actor: "Actor",
  application: "Application",
  page: "Browser route",
  component: "UI component",
  module: "Backend module",
  controller: "Controller",
  service: "Service",
  repository: "Repository",
  function: "Function",
  class: "Class",
  model: "Schema",
  endpoint: "API endpoint",
  database: "Database",
  table: "Database table",
  middleware: "Middleware",
  authentication: "Identity provider",
  identity: "OIDC client",
  decision: "Decision",
  event: "Event",
  operation: "Operation",
  queue: "Message queue",
  cache: "Cache",
  external: "External service",
  infrastructure: "Container",
  warning: "Error branch",
  annotation: "Annotation",
  network: "Network",
  gateway: "Reverse proxy",
  storage: "Object storage",
  group: "Group",
  hook: "Hook",
  workflow: "Workflow",
  package: "Package",
  test: "Test",
  pipeline: "CI job",
  migration: "Migration",
};
export function tone(entity: Entity) {
  if (entity.type === "annotation") return "amber";
  if (entity.layer === "proposed") return "violet";
  if (
    entity.type === "authentication" ||
    entity.type === "identity" ||
    entity.type === "middleware"
  )
    return "amber";
  if (
    ["database", "table", "repository", "storage", "cache"].includes(
      entity.type,
    )
  )
    return "green";
  if (
    ["external", "queue", "event", "workflow", "decision", "warning"].includes(
      entity.type,
    )
  )
    return "amber";
  if (
    entity.layer === "frontend" ||
    entity.type === "actor" ||
    entity.type === "gateway"
  )
    return "blue";
  if (entity.layer === "backend") return "violet";
  return "slate";
}
