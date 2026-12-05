import {
  lazy,
  Suspense,
  useCallback,
  useDeferredValue,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type {
  FormEvent,
  PointerEvent as ReactPointerEvent,
  ReactNode,
} from "react";
import type { Connection } from "@xyflow/react";
import {
  Activity,
  ArrowDown,
  ArrowDownToLine,
  ArrowLeft,
  ArrowLeftRight,
  ArrowRight,
  ArrowUpRight,
  Boxes,
  Braces,
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  Command,
  Database,
  Eye,
  FileCode2,
  FolderTree,
  GitBranch,
  Globe2,
  History,
  Layers3,
  ListFilter,
  Map as MapIcon,
  Moon,
  Network,
  PanelBottom,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightOpen,
  Plus,
  Redo2,
  RefreshCw,
  Search,
  Server,
  ShieldCheck,
  Sun,
  Terminal,
  Undo2,
  Workflow,
  X,
} from "lucide-react";
import { icons, labels } from "./visual";
import Inspector from "./Inspector";
import {
  indexGraph,
  contextLayout,
  findPath,
  projectGraph,
  searchGraph,
  walk,
  type Direction,
} from "./graph";
import { compareModel } from "./history";
import {
  cleanName,
  emptyFilters,
  localEntity,
  type Entity,
  type Edge,
  type Model,
  type View,
  type Position,
  type Snapshot,
  type Column,
} from "./model";
import {
  editBranch,
  mergeProposal,
  useStudio,
  type Proposal,
  type SavedView,
} from "./store";
import { download, exportDiagram, planMarkdown } from "./exports";

const Canvas = lazy(() => import("./Canvas"));

const views = [
  [
    "system",
    "System overview",
    Globe2,
    "System architecture",
    "Navigate the system boundary, containers, and source-backed components.",
  ],
  [
    "backend",
    "Backend",
    Server,
    "Backend architecture",
    "Explore request handling, services, persistence, and worker modules.",
  ],
  [
    "frontend",
    "Frontend",
    Braces,
    "Frontend architecture",
    "Trace browser routes, React components, and their API consumers.",
  ],
  [
    "database",
    "Database",
    Database,
    "Database explorer",
    "Inspect PostgreSQL tables, column-level foreign keys, and Alembic history.",
  ],
  [
    "api",
    "API explorer",
    ArrowLeftRight,
    "API explorer",
    "Explore FastAPI operations, request contracts, security, and downstream tables.",
  ],
  [
    "workflows",
    "Workflows",
    Workflow,
    "Business workflows",
    "Follow registration, delivery, processing, ticketing, and review through source branches.",
  ],
  [
    "dependencies",
    "Dependencies",
    Network,
    "Dependency explorer",
    "Trace impact, inspect dependents, and find directed paths between components.",
  ],
  [
    "security",
    "Security",
    ShieldCheck,
    "Security architecture",
    "Inspect identity clients, access checks, middleware, and network boundaries.",
  ],
  [
    "infrastructure",
    "Infrastructure",
    Layers3,
    "Infrastructure",
    "Explore declared Compose services, network boundaries, build stages, and CI jobs.",
  ],
] as const;
const formats = [
  ["JSON", "json"],
  ["Markdown", "markdown"],
  ["Mermaid", "mermaid"],
  ["DBML", "dbml"],
  ["GraphML", "graphml"],
  ["SVG", "svg"],
  ["PNG", "png"],
];
const levels = ["System context", "Containers", "Components", "Code"];
const localTypes = [
  "annotation",
  "application",
  "page",
  "component",
  "module",
  "controller",
  "service",
  "repository",
  "function",
  "class",
  "endpoint",
  "database",
  "table",
  "middleware",
  "authentication",
  "decision",
  "event",
  "queue",
  "cache",
  "external",
  "infrastructure",
  "warning",
  "group",
];
const base = import.meta.env.BASE_URL;
const compact = new Intl.NumberFormat("en-US");
const time = (date: string) =>
  new Date(date).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

async function readJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(base + path, { cache: "no-store", ...init });
  if (!response.ok)
    throw new Error("The generated architecture could not be loaded.");
  return response.json();
}
function Tool({
  title,
  children,
  onClick,
  active,
  disabled,
}: {
  title: string;
  children: ReactNode;
  onClick: () => void;
  active?: boolean;
  disabled?: boolean;
}) {
  return (
    <button
      className={`icon-button ${active ? "is-active" : ""}`}
      title={title}
      aria-label={title}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  );
}
function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="dialog-inner">
        <div className="dialog-title">
          <h2>{title}</h2>
          <Tool title="Close dialog" onClick={onClose}>
            <X size={17} />
          </Tool>
        </div>
        {children}
      </div>
    </dialog>
  );
}
function resize(
  event: ReactPointerEvent,
  update: (delta: number) => void,
  axis: "x" | "y",
) {
  event.preventDefault();
  const start = axis === "x" ? event.clientX : event.clientY;
  const move = (next: PointerEvent) =>
    update((axis === "x" ? next.clientX : next.clientY) - start);
  const stop = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", stop);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", stop);
}
function validPositions(value: unknown): value is Record<string, Position> {
  return (
    !!value &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.values(value).every(
      (point) =>
        point &&
        typeof point === "object" &&
        ["x", "y"].every(
          (key) =>
            Number.isFinite(point[key]) && Math.abs(point[key]) <= 100000,
        ) &&
        ["width", "height"].every(
          (key) =>
            point[key] === undefined ||
            (Number.isFinite(point[key]) &&
              point[key] >= 24 &&
              point[key] <= 4000),
        ),
    )
  );
}

export default function App() {
  const [model, setModel] = useState<Model>();
  const [history, setHistory] = useState<Snapshot[]>([]);
  const [prior, setPrior] = useState<Model>();
  const [view, setView] = useState<View>("system");
  const [tabs, setTabs] = useState<View[]>(["system"]);
  const [scope, setScope] = useState("");
  const [level, setLevel] = useState(1);
  const [selected, setSelected] = useState("application:backend");
  const [edgeId, setEdgeId] = useState("");
  const [selectionHistory, setSelectionHistory] = useState({
    ids: ["application:backend"],
    index: 0,
  });
  const [multi, setMulti] = useState<string[]>([]);
  const [leftOpen, setLeftOpen] = useState(() => window.innerWidth > 620);
  const [rightOpen, setRightOpen] = useState(() => window.innerWidth > 900);
  const [leftWidth, setLeftWidth] = useState(226);
  const [rightWidth, setRightWidth] = useState(314);
  const [bottomHeight, setBottomHeight] = useState(168);
  const [bottomOpen, setBottomOpen] = useState(true);
  const [bottomTab, setBottomTab] = useState("Findings");
  const [repoOpen, setRepoOpen] = useState(false);
  const [mode, setMode] = useState<"actual" | "proposed">("actual");
  const [direction, setDirection] = useState<"RIGHT" | "DOWN">("RIGHT");
  const [follow, setFollow] = useState<Direction>("both");
  const [depth, setDepth] = useState(2);
  const [focus, setFocus] = useState(false);
  const [workflow, setWorkflow] = useState("");
  const [step, setStep] = useState(-1);
  const [path, setPath] = useState<string[]>([]);
  const [pathTarget, setPathTarget] = useState("");
  const [query, setQuery] = useState("");
  const deferredQuery = useDeferredValue(query);
  const [command, setCommand] = useState(false);
  const [showLabels, setShowLabels] = useState(true);
  const [showMap, setShowMap] = useState(true);
  const [snap, setSnap] = useState(true);
  const [hidden, setHidden] = useState<string[]>([]);
  const [filters, setFilters] = useState(emptyFilters);
  const [layoutRequest, setLayoutRequest] = useState(0);
  const [fitRequest, setFitRequest] = useState(0);
  const [context, setContext] = useState<{
    id: string;
    x: number;
    y: number;
  }>();
  const [menu, setMenu] = useState("");
  const [modal, setModal] = useState("");
  const [editing, setEditing] = useState("");
  const [newType, setNewType] = useState("annotation");
  const [message, setMessage] = useState("");
  const [loadError, setLoadError] = useState("");
  const [syncError, setSyncError] = useState("");
  const [busy, setBusy] = useState(false);
  const [exportAll, setExportAll] = useState(false);
  const [rootPath, setRootPath] = useState(
    () => localStorage.getItem("studio-repository-path") ?? "",
  );
  const [generated, setGenerated] = useState<Record<string, Position>>({});
  const importRef = useRef<HTMLInputElement>(null);
  const copy = useRef<Entity[]>([]);
  const modelRef = useRef<Model | undefined>(undefined);
  const loadedFingerprint = useRef("");
  const refreshTicket = useRef(0);

  const workspace = useStudio((state) => state.workspace);
  const theme = useStudio((state) => state.theme);
  const update = useStudio((state) => state.update);
  const undo = useStudio((state) => state.undo);
  const redo = useStudio((state) => state.redo);
  const setTheme = useStudio((state) => state.setTheme);
  const canUndo = useStudio((state) => state.past.length > 0);
  const canRedo = useStudio((state) => state.future.length > 0);
  const branch = workspace.branches.find(
    (item) => item.id === workspace.activeBranch,
  );
  const diagramKey = [
    mode,
    mode === "proposed" ? workspace.activeBranch : "",
    view,
    scope,
    level,
    workflow,
  ].join("|");
  const positions = workspace.positions[diagramKey] ?? {};
  const viewInfo = views.find(([id]) => id === view)!;
  const layers = [
    "context",
    "frontend",
    "backend",
    "database",
    "security",
    "infrastructure",
    "workflow",
    "tests",
    "proposed",
  ];

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useEffect(() => {
    if (!message) return;
    const timeout = setTimeout(() => setMessage(""), 3800);
    return () => clearTimeout(timeout);
  }, [message]);

  const load = useCallback(async () => {
    if (document.visibilityState === "hidden" && modelRef.current) return;
    const sequence = ++refreshTicket.current;
    try {
      const feed = await readJson<Snapshot[]>("history/index.json");
      if (sequence !== refreshTicket.current) return;
      if (
        feed[0]?.id !== loadedFingerprint.current ||
        feed[0]?.extractedAt !== modelRef.current?.extractedAt
      ) {
        const current = await readJson<Model>("architecture.json");
        if (sequence !== refreshTicket.current) return;
        if (current.schemaVersion !== 1)
          throw new Error("This architecture schema version is unsupported.");
        modelRef.current = current;
        loadedFingerprint.current = current.fingerprint.slice(0, 20);
        setModel(current);
        setHistory(feed);
      }
      setLoadError("");
      if (import.meta.env.DEV) {
        const status = await readJson<{ error?: string }>(
          "history/status.json",
        ).catch(() => undefined);
        if (sequence === refreshTicket.current)
          setSyncError(status?.error ?? "");
      }
    } catch (error) {
      if (sequence === refreshTicket.current)
        setLoadError(
          error instanceof Error ? error.message : "Extraction unavailable.",
        );
    }
  }, []);
  useEffect(() => {
    void load();
    const poll = setInterval(() => {
      void load();
    }, 3200);
    document.addEventListener("visibilitychange", load);
    return () => {
      clearInterval(poll);
      document.removeEventListener("visibilitychange", load);
    };
  }, [load]);
  async function refresh() {
    setBusy(true);
    try {
      if (import.meta.env.DEV) {
        const response = await fetch(base + "__architecture/refresh", {
          method: "POST",
          headers: { "X-Architecture-Studio": "refresh" },
        });
        if (!response.ok && response.status !== 409)
          throw new Error("Extraction failed. Check the studio terminal.");
      }
      await load();
      setMessage("Architecture refreshed");
    } catch (error) {
      setMessage(String(error));
    } finally {
      setBusy(false);
    }
  }

  const effective = useMemo(
    () =>
      mergeProposal(
        model?.entities ?? [],
        model?.relationships ?? [],
        mode === "proposed" ? branch : undefined,
      ),
    [model, mode, branch],
  );
  const comparison = useMemo(
    () =>
      mode === "proposed" && model
        ? compareModel(model, effective)
        : prior && model
          ? compareModel(prior, model)
          : undefined,
    [model, effective, mode, prior],
  );
  const graph = useMemo(() => {
    const graphData = mode === "actual" && comparison ? comparison : effective;
    return indexGraph({
      entities: [...graphData.entities, ...workspace.annotations],
      relationships: graphData.relationships,
    });
  }, [effective, workspace.annotations, mode, comparison]);
  const node = graph.nodes.get(selected);
  const edge = edgeId
    ? [...graph.outgoing.values()].flat().find((item) => item.id === edgeId)
    : undefined;
  const results = useMemo(
    () => searchGraph(graph, deferredQuery, 24),
    [graph, deferredQuery],
  );
  const edgeResults = useMemo(
    () =>
      deferredQuery.trim()
        ? effective.relationships
            .filter((edge) =>
              [
                edge.type,
                graph.nodes.get(edge.source)?.name,
                graph.nodes.get(edge.target)?.name,
              ]
                .join(" ")
                .toLowerCase()
                .includes(deferredQuery.trim().toLowerCase()),
            )
            .slice(0, 8)
        : [],
    [graph, effective, deferredQuery],
  );
  const diagram = useMemo(
    () =>
      projectGraph(graph, {
        view,
        level,
        scope,
        selection: selected,
        depth,
        direction: follow,
        focus,
        hidden,
        filters,
        workflow,
        path,
      }),
    [
      graph,
      view,
      level,
      scope,
      selected,
      depth,
      follow,
      focus,
      hidden,
      filters,
      workflow,
      path,
    ],
  );
  const orderedWorkflow = useMemo(() => {
    if (!workflow) return [];
    const sequence = walk(graph, workflow, depth + 2, "outgoing");
    return diagram.nodes
      .filter((item) => item.id !== workflow)
      .sort(
        (a, b) =>
          (sequence.get(a.id) ?? 99) - (sequence.get(b.id) ?? 99) ||
          (a.sources[0]?.line ?? 0) - (b.sources[0]?.line ?? 0),
      );
  }, [workflow, graph, depth, diagram.nodes]);
  const related = useMemo(() => {
    if (path.length) return new Set(path);
    if (step >= 0 && orderedWorkflow[step])
      return new Set([orderedWorkflow[step].id]);
    if (focus || view === "dependencies")
      return new Set(walk(graph, selected, depth, follow).keys());
    return new Set<string>();
  }, [
    path,
    focus,
    view,
    graph,
    selected,
    depth,
    follow,
    step,
    orderedWorkflow,
  ]);

  const statistics = useMemo(() => {
    const entities = model?.entities ?? [];
    return {
      systems: entities.filter((item) => item.type === "application").length,
      endpoints: entities.filter((item) => item.type === "endpoint").length,
      tables: entities.filter((item) => item.type === "table").length,
      workflows: entities.filter((item) => item.type === "workflow").length,
      files: entities.filter((item) => item.id.startsWith("file:")),
    };
  }, [model]);

  const select = useCallback((id: string) => {
    setSelected(id);
    setEdgeId("");
    setRightOpen(true);
    setSelectionHistory((old) =>
      old.ids[old.index] === id
        ? old
        : {
            ids: [...old.ids.slice(0, old.index + 1), id],
            index: old.index + 1,
          },
    );
  }, []);
  function navigateSelection(delta: number) {
    const index = selectionHistory.index + delta;
    const id = selectionHistory.ids[index];
    if (id) {
      setSelected(id);
      setEdgeId("");
      setSelectionHistory({ ...selectionHistory, index });
    }
  }
  function changeView(next: View) {
    setView(next);
    if (window.innerWidth <= 620) setLeftOpen(false);
    setScope("");
    setFocus(false);
    setWorkflow("");
    setPath([]);
    setStep(-1);
    setMenu("");
    setTabs((old) => (old.includes(next) ? old : [...old, next]));
  }
  function closeTab(event: React.MouseEvent, item: View) {
    event.stopPropagation();
    const next = tabs.filter((tab) => tab !== item);
    setTabs(next.length ? next : ["system"]);
    if (view === item) changeView(next.at(-1) ?? "system");
  }
  function drill(id: string) {
    const target = graph.nodes.get(id);
    if (!target) return;
    select(id);
    setPath([]);
    setFocus(false);
    if (target.type === "workflow") {
      setWorkflow(id);
      setStep(-1);
      if (view !== "workflows") {
        changeView("workflows");
        setWorkflow(id);
      }
      return;
    }
    setScope(id);
    if (view === "system")
      setLevel(
        target.id.startsWith("symbol:") || target.id.startsWith("file:")
          ? 4
          : 3,
      );
  }
  function jump(id: string) {
    setCommand(false);
    setQuery("");
    if (
      view === "database" &&
      graph.nodes.get(id)?.type === "table" &&
      id !== scope
    ) {
      drill(id);
      return;
    }
    if (diagram.nodes.some((item) => item.id === id)) {
      select(id);
      return;
    }
    drill(id);
  }
  const storePositions = useCallback(
    (value: Record<string, Position>) => {
      update((current) => ({
        ...current,
        positions: {
          ...current.positions,
          [diagramKey]: { ...current.positions[diagramKey], ...value },
        },
      }));
    },
    [diagramKey, update],
  );
  const toggleCollapse = useCallback(
    (id: string) =>
      update((current) => ({
        ...current,
        collapsed: current.collapsed.includes(id)
          ? current.collapsed.filter((item) => item !== id)
          : [...current.collapsed, id],
      })),
    [update],
  );
  function pin(id: string) {
    update((current) => ({
      ...current,
      pins: current.pins.includes(id)
        ? current.pins.filter((item) => item !== id)
        : [...current.pins, id],
      positions: {
        ...current.positions,
        [diagramKey]: {
          ...current.positions[diagramKey],
          ...(positions[id]
            ? {}
            : generated[id]
              ? { [id]: generated[id] }
              : {}),
        },
      },
    }));
  }
  function beginEdit(id?: string) {
    setContext(undefined);
    setEditing(id ?? "");
    setNewType(
      id
        ? (graph.nodes.get(id)?.type ?? "annotation")
        : mode === "actual"
          ? "annotation"
          : "service",
    );
    setModal("component");
  }
  function addOrEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const name = cleanName(String(values.get("name")));
    if (!name) return;
    const previous = graph.nodes.get(editing);
    const columns: Column[] = String(values.get("columns") ?? "")
      .split("\n")
      .filter((line) => line.trim())
      .slice(0, 60)
      .map((line) => {
        const [name, type, flags] = line.split(",");
        return {
          name: name.trim(),
          type: type?.trim() || "TEXT",
          primary: flags?.includes("pk") ?? false,
          nullable: !(flags?.includes("required") || flags?.includes("pk")),
          unique: flags?.includes("unique") ?? false,
          references: [],
        };
      });
    const data = previous ?? localEntity(name, newType, scope || null);
    const next = {
      ...data,
      name,
      type: newType,
      description: String(values.get("description") ?? "").slice(0, 4000),
      status: newType === "annotation" ? "annotation" : "proposed",
      metadata:
        newType === "table"
          ? {
              columns,
              primary: columns
                .filter((column) => column.primary)
                .map((column) => column.name),
            }
          : {},
    };
    update((current) =>
      next.type === "annotation"
        ? {
            ...current,
            annotations: [
              ...current.annotations.filter((item) => item.id !== next.id),
              next,
            ],
          }
        : editBranch(current, (revision) => ({
            ...revision,
            nodes: [
              ...revision.nodes.filter((item) => item.id !== next.id),
              next,
            ],
          })),
    );
    select(next.id);
    setModal("");
    setMessage(previous ? "Component updated" : "Component added");
  }
  function remove(id: string) {
    if (workspace.annotations.some((item) => item.id === id)) {
      update((current) => ({
        ...current,
        annotations: current.annotations.filter((item) => item.id !== id),
      }));
    } else if (mode === "proposed" && branch) {
      update((current) =>
        editBranch(current, (revision) => {
          const local =
            revision.nodes.some((item) => item.id === id) ||
            revision.edges.some((item) => item.id === id);
          return local
            ? {
                ...revision,
                nodes: revision.nodes.filter((item) => item.id !== id),
                edges: revision.edges.filter(
                  (item) =>
                    item.id !== id && item.source !== id && item.target !== id,
                ),
              }
            : { ...revision, removed: [...new Set([...revision.removed, id])] };
        }),
      );
    } else return;
    if (selected === id) setSelected("");
    setEdgeId("");
    setContext(undefined);
    setMessage("Removed from workspace");
  }
  function connect(connection: Connection) {
    if (mode !== "proposed" || connection.source === connection.target) return;
    const sourceField =
      connection.sourceHandle && connection.sourceHandle !== "output"
        ? connection.sourceHandle
        : undefined;
    const targetField =
      connection.targetHandle && connection.targetHandle !== "input"
        ? connection.targetHandle
        : undefined;
    const type =
      sourceField && targetField ? "foreign key" : "proposed dependency";
    update((current) =>
      editBranch(current, (revision) =>
        revision.edges.some(
          (item) =>
            item.source === connection.source &&
            item.target === connection.target &&
            item.sourceField === sourceField &&
            item.targetField === targetField,
        )
          ? revision
          : {
              ...revision,
              edges: [
                ...revision.edges,
                {
                  id: "local-edge:" + crypto.randomUUID(),
                  source: connection.source,
                  target: connection.target,
                  type,
                  sourceField,
                  targetField,
                  status: "proposed",
                  confidence: 0,
                  evidence: [],
                },
              ],
            },
      ),
    );
  }
  function buildGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = cleanName(
      String(new FormData(event.currentTarget).get("name")),
    );
    if (!name) return;
    const group = localEntity(name, "group", scope || null);
    const moved = new Set(multi);
    if (mode === "proposed")
      update((current) =>
        editBranch(current, (revision) => ({
          ...revision,
          nodes: [
            ...revision.nodes.map((item) =>
              moved.has(item.id) ? { ...item, parent: group.id } : item,
            ),
            group,
          ],
        })),
      );
    else
      update((current) => ({
        ...current,
        annotations: [
          ...current.annotations.map((item) =>
            moved.has(item.id) ? { ...item, parent: group.id } : item,
          ),
          { ...group, status: "annotation" },
        ],
      }));
    setModal("");
    select(group.id);
  }
  function savedView(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = cleanName(
      String(new FormData(event.currentTarget).get("name")),
    );
    if (!name) return;
    update((current) => ({
      ...current,
      saved: [
        ...current.saved,
        {
          name,
          view,
          scope,
          level,
          positions: Object.fromEntries(
            diagram.nodes
              .map((item) => [
                item.id,
                positions[item.id] ?? generated[item.id],
              ])
              .filter(([, point]) => point),
          ),
        },
      ],
    }));
    setModal("");
    setMessage("View saved");
  }
  function restoreView(preset: SavedView) {
    changeView(preset.view);
    setScope(preset.scope);
    setLevel(preset.level);
    const key = [
      mode,
      mode === "proposed" ? workspace.activeBranch : "",
      preset.view,
      preset.scope,
      preset.level,
      "",
    ].join("|");
    update((current) => ({
      ...current,
      positions: { ...current.positions, [key]: preset.positions },
    }));
    setMenu("");
  }
  function createBranch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = cleanName(
      String(new FormData(event.currentTarget).get("name")),
    );
    if (!name) return;
    const id = crypto.randomUUID();
    update((current) => ({
      ...current,
      activeBranch: id,
      branches: [
        ...current.branches,
        {
          id,
          name,
          nodes: branch?.nodes ?? [],
          edges: branch?.edges ?? [],
          removed: branch?.removed ?? [],
        },
      ],
    }));
    setMode("proposed");
    setModal("");
  }
  async function importWorkspace(file?: File) {
    if (!file) return;
    try {
      if (file.size > 2_000_000) throw new Error();
      const value = JSON.parse(await file.text());
      if (value.version !== 1) throw new Error();
      if (value.kind === "view") {
        const preset: SavedView = value.view;
        if (
          !preset ||
          !views.some(([key]) => key === preset.view) ||
          !validPositions(preset.positions) ||
          typeof preset.scope !== "string" ||
          !Number.isInteger(preset.level) ||
          preset.level < 1 ||
          preset.level > 4 ||
          typeof preset.name !== "string"
        )
          throw new Error();
        update((current) => ({
          ...current,
          saved: [
            ...current.saved,
            { ...preset, name: cleanName(preset.name) },
          ],
        }));
      } else if (value.kind === "proposal") {
        const candidate: Proposal = value.proposal;
        if (
          !candidate ||
          typeof candidate.name !== "string" ||
          !Array.isArray(candidate.nodes) ||
          !Array.isArray(candidate.edges) ||
          !Array.isArray(candidate.removed) ||
          !candidate.removed.every((id) => typeof id === "string")
        )
          throw new Error();
        const allIds = new Set(model?.entities.map((item) => item.id));
        const ids = new Set<string>();
        const nodes = candidate.nodes.map((item): Entity => {
          if (
            !item ||
            typeof item.id !== "string" ||
            !/^local:[\w-]+$/.test(item.id) ||
            ids.has(item.id) ||
            typeof item.name !== "string" ||
            !localTypes.includes(item.type) ||
            item.type === "annotation"
          )
            throw new Error();
          ids.add(item.id);
          allIds.add(item.id);
          const columns = Array.isArray(item.metadata?.columns)
            ? item.metadata.columns.slice(0, 60).map((field) => {
                if (
                  !field ||
                  typeof field.name !== "string" ||
                  typeof field.type !== "string"
                )
                  throw new Error();
                return {
                  name: field.name.slice(0, 100),
                  type: field.type.slice(0, 100),
                  primary: !!field.primary,
                  nullable: !!field.nullable,
                  unique: !!field.unique,
                  references: [],
                };
              })
            : [];
          return {
            ...localEntity(
              item.name,
              item.type,
              null,
              columns.length ? { columns } : {},
            ),
            id: item.id,
            parent: typeof item.parent === "string" ? item.parent : null,
            description:
              typeof item.description === "string"
                ? item.description.slice(0, 4000)
                : "",
          };
        });
        const byId = new Map(nodes.map((item) => [item.id, item]));
        for (const item of nodes) {
          const seen = new Set([item.id]);
          let parent = item.parent;
          while (parent && byId.has(parent)) {
            if (seen.has(parent)) throw new Error();
            seen.add(parent);
            parent = byId.get(parent)?.parent ?? null;
          }
          if (item.parent && !allIds.has(item.parent)) item.parent = null;
        }
        const edges = candidate.edges.map((item): Edge => {
          if (
            !item ||
            !allIds.has(item.source) ||
            !allIds.has(item.target) ||
            typeof item.type !== "string"
          )
            throw new Error();
          return {
            id: "local-edge:" + crypto.randomUUID(),
            source: item.source,
            target: item.target,
            type: item.type.slice(0, 100),
            status: "proposed",
            confidence: 0,
            evidence: [],
            sourceField:
              typeof item.sourceField === "string"
                ? item.sourceField.slice(0, 100)
                : undefined,
            targetField:
              typeof item.targetField === "string"
                ? item.targetField.slice(0, 100)
                : undefined,
          };
        });
        const id = crypto.randomUUID();
        update((current) => ({
          ...current,
          activeBranch: id,
          branches: [
            ...current.branches,
            {
              id,
              name: cleanName(candidate.name),
              nodes,
              edges,
              removed: candidate.removed,
            },
          ],
        }));
        setMode("proposed");
      } else throw new Error();
      setMessage("Workspace import complete");
    } catch {
      setMessage("The file is not a valid proposal or saved view.");
    }
  }

  useEffect(() => {
    function shortcuts(event: KeyboardEvent) {
      const target = event.target as HTMLElement;
      const modifier = event.ctrlKey || event.metaKey;
      const typing =
        /INPUT|TEXTAREA|SELECT/.test(target.tagName) ||
        target.isContentEditable;
      const key = event.key.toLowerCase();
      if (modifier && key === "k") {
        event.preventDefault();
        setCommand((open) => !open);
        return;
      }
      if (typing || modal || command) return;
      if (modifier && key === "z") {
        event.preventDefault();
        if (event.shiftKey) redo();
        else undo();
      }
      if (modifier && key === "y") {
        event.preventDefault();
        redo();
      }
      if (key === "escape") {
        setContext(undefined);
        setMenu("");
        setFocus(false);
        setPath([]);
      }
      if (key === "f" && !modifier) setFitRequest((old) => old + 1);
      if (modifier && key === "c") {
        const selectedIds = new Set(multi.length ? multi : [selected]);
        const annotations = workspace.annotations.filter((item) =>
          selectedIds.has(item.id),
        );
        if (annotations.length) {
          event.preventDefault();
          copy.current = annotations;
          setMessage("Annotations copied");
        }
      }
      if (modifier && key === "v" && copy.current.length) {
        event.preventDefault();
        const pasted = copy.current.map((item) => ({
          ...item,
          id: "local:" + crypto.randomUUID(),
          parent: scope || null,
        }));
        update((current) => ({
          ...current,
          annotations: [...current.annotations, ...pasted],
        }));
        setMessage("Annotations pasted");
      }
    }
    window.addEventListener("keydown", shortcuts);
    return () => window.removeEventListener("keydown", shortcuts);
  }, [
    undo,
    redo,
    update,
    workspace.annotations,
    multi,
    selected,
    scope,
    modal,
    command,
  ]);

  function chooseMenu(name: string) {
    setMenu((old) => (old === name ? "" : name));
    setContext(undefined);
  }
  const menuButton = (name: string, icon: ReactNode, text?: string) => (
    <button
      className={`toolbar-button ${menu === name ? "is-active" : ""}`}
      type="button"
      aria-label={name}
      title={name}
      aria-expanded={menu === name}
      onClick={() => chooseMenu(name)}
    >
      {icon}
      {text && (
        <>
          <span>{text}</span>
          <ChevronDown size={12} />
        </>
      )}
    </button>
  );

  const sourceFiles = statistics.files
    .filter((item) => item.layer !== "tests")
    .slice(0, 120);
  const workflowLabel = graph.nodes.get(workflow)?.name;
  const breadcrumb = [];
  let cursor = graph.nodes.get(scope);
  const visited = new Set();
  while (cursor && !visited.has(cursor.id)) {
    breadcrumb.unshift(cursor);
    visited.add(cursor.id);
    cursor = cursor.parent ? graph.nodes.get(cursor.parent) : undefined;
  }
  const panelFindings =
    bottomTab === "Unresolved" ? model?.unresolved : model?.findings;
  const targetResults = searchGraph(graph, pathTarget, 12).filter(
    (item) => item.id !== selected,
  );

  return (
    <div className="studio-shell">
      <header className="global-header">
        <div className="brand">
          <div className="brand-icon">
            <Boxes size={22} strokeWidth={1.9} />
          </div>
          <div>
            <strong>Architecture Studio</strong>
            <small>Customer Support AI</small>
          </div>
        </div>
        <button
          className="global-search"
          onClick={() => {
            setCommand(true);
            setQuery("");
          }}
        >
          <Search size={16} />
          <span>Search components, files, and relationships</span>
          <kbd>
            <Command size={11} /> K
          </kbd>
        </button>
        <div className="header-end">
          <div className="mode-toggle" aria-label="Architecture editing mode">
            {(["actual", "proposed"] as const).map((item) => (
              <button
                key={item}
                aria-pressed={mode === item}
                className={mode === item ? "active" : ""}
                onClick={() => {
                  setMode(item);
                  setPrior(undefined);
                  setPath([]);
                }}
              >
                {item === "actual" ? (
                  <ShieldCheck size={14} />
                ) : (
                  <GitBranch size={14} />
                )}
                {item === "actual" ? "Actual" : "Proposed"}
              </button>
            ))}
          </div>
          <span className="header-divider" />
          <Tool
            title={theme === "dark" ? "Light theme" : "Dark theme"}
            onClick={setTheme}
          >
            {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
          </Tool>
        </div>
      </header>
      <div
        className="studio-body"
        style={
          {
            "--left-width": leftOpen ? leftWidth + "px" : "0px",
            "--right-width": rightOpen ? rightWidth + "px" : "0px",
            "--bottom-height": bottomOpen ? bottomHeight + "px" : "36px",
          } as React.CSSProperties
        }
      >
        {leftOpen && (
          <aside className="left-sidebar" aria-label="Architecture navigation">
            <div className="sidebar-heading">
              <span>WORKSPACE</span>
              <Tool
                title="Collapse navigation"
                onClick={() => setLeftOpen(false)}
              >
                <PanelLeftClose size={14} />
              </Tool>
            </div>
            <nav className="view-list">
              {views.map(([id, title, Icon]) => (
                <button
                  key={id}
                  className={view === id ? "active" : ""}
                  aria-current={view === id ? "page" : undefined}
                  onClick={() => changeView(id)}
                >
                  <Icon size={16} strokeWidth={1.9} />
                  {title}
                  {view === id && <span className="nav-indicator" />}
                </button>
              ))}
            </nav>
            <div className="sidebar-separator" />
            <button
              className="sidebar-heading repo-heading"
              aria-expanded={repoOpen}
              onClick={() => setRepoOpen(!repoOpen)}
            >
              <span>
                <FolderTree size={14} /> REPOSITORY
              </span>
              {repoOpen ? (
                <ChevronDown size={13} />
              ) : (
                <ChevronRight size={13} />
              )}
            </button>
            {repoOpen && (
              <div className="repo-tree">
                {sourceFiles.map((item) => (
                  <button
                    key={item.id}
                    title={item.description}
                    onClick={() => drill(item.id)}
                  >
                    <FileCode2 size={13} />
                    {item.description}
                  </button>
                ))}
              </div>
            )}
            {workspace.saved.length > 0 && (
              <div className="saved-links">
                <div className="sidebar-heading">
                  <span>SAVED VIEWS</span>
                </div>
                {workspace.saved.map((preset, i) => (
                  <button key={i} onClick={() => restoreView(preset)}>
                    <MapIcon size={14} />
                    {preset.name}
                  </button>
                ))}
              </div>
            )}
            <div className="sidebar-foot">
              <div className="source-card">
                <div className="source-card-icon">
                  <GitBranch size={15} />
                </div>
                <div>
                  <strong>Local repository</strong>
                  <small>
                    {model
                      ? `HEAD · ${model.commit.slice(0, 7)}`
                      : "Indexing source"}
                  </small>
                </div>
              </div>
              <div className="sidebar-status">
                <i className={loadError || syncError ? "bad" : ""} />
                {loadError || syncError
                  ? "Extraction needs attention"
                  : model
                    ? "Repository indexed"
                    : "Loading architecture"}
              </div>
            </div>
            <div
              className="resize-handle resize-right"
              onPointerDown={(event) =>
                resize(
                  event,
                  (delta) =>
                    setLeftWidth(
                      Math.max(174, Math.min(350, leftWidth + delta)),
                    ),
                  "x",
                )
              }
            />
          </aside>
        )}
        <main className="main-workspace">
          <div className="tabs-row" role="tablist" aria-label="Open diagrams">
            {!leftOpen && (
              <Tool title="Expand navigation" onClick={() => setLeftOpen(true)}>
                <PanelLeftOpen size={16} />
              </Tool>
            )}
            {tabs.map((item) => {
              const info = views.find(([id]) => id === item)!;
              const Icon = info[2];
              return (
                <div
                  key={item}
                  className={`diagram-tab ${item === view ? "active" : ""}`}
                >
                  <button
                    role="tab"
                    aria-selected={item === view}
                    onClick={() => changeView(item)}
                  >
                    <Icon size={14} />
                    {info[1]}
                  </button>
                  {tabs.length > 1 && (
                    <button
                      className="tab-close"
                      aria-label={`Close ${info[1]} tab`}
                      onClick={(event) => closeTab(event, item)}
                    >
                      <X size={12} />
                    </button>
                  )}
                </div>
              );
            })}
            {!rightOpen && (
              <div className="open-inspector">
                <Tool
                  title="Expand inspector"
                  onClick={() => setRightOpen(true)}
                >
                  <PanelRightOpen size={16} />
                </Tool>
              </div>
            )}
          </div>
          <div className="workspace-heading">
            <div className="breadcrumbs">
              <button onClick={() => changeView(view)}>Architecture</button>
              <ChevronRight size={12} />
              <span>{viewInfo[1]}</span>
              {breadcrumb.slice(-3).map((item) => (
                <span className="crumb" key={item.id}>
                  <ChevronRight size={12} />
                  <button onClick={() => drill(item.id)}>{item.name}</button>
                </span>
              ))}
              {workflowLabel && (
                <>
                  <ChevronRight size={12} />
                  <span>{workflowLabel}</span>
                </>
              )}
            </div>
            <div className="heading-line">
              <div>
                <h1>{viewInfo[3]}</h1>
                <p>{viewInfo[4]}</p>
              </div>
              <div className="heading-actions">
                <button
                  className="toolbar-button"
                  onClick={refresh}
                  disabled={busy}
                  title="Refresh repository architecture"
                >
                  <RefreshCw size={15} className={busy ? "spin" : ""} />
                  <span>Refresh</span>
                </button>
                <button
                  className="primary-button"
                  onClick={() => {
                    setExportAll(false);
                    setModal("export");
                  }}
                >
                  <ArrowDownToLine size={15} /> Export
                </button>
              </div>
            </div>
            {model && (
              <div className="quick-stats">
                <button
                  onClick={() => {
                    setBottomTab("Validation");
                    setBottomOpen(true);
                  }}
                >
                  <Boxes size={14} />
                  <strong>{compact.format(model.entities.length)}</strong>
                  <span>Entities</span>
                </button>
                <button
                  onClick={() => {
                    changeView("dependencies");
                    setFocus(true);
                  }}
                >
                  <Network size={14} />
                  <strong>{compact.format(model.relationships.length)}</strong>
                  <span>Relationships</span>
                </button>
                <button onClick={() => changeView("api")}>
                  <ArrowLeftRight size={14} />
                  <strong>{statistics.endpoints}</strong>
                  <span>Endpoints</span>
                </button>
                <button onClick={() => changeView("database")}>
                  <Database size={14} />
                  <strong>{statistics.tables}</strong>
                  <span>Tables</span>
                </button>
              </div>
            )}
          </div>
          <div className="graph-toolbar">
            {view === "system" && (
              <div className="level-picker" aria-label="C4 view">
                {levels.map((item, index) => (
                  <button
                    key={item}
                    className={level === index + 1 ? "active" : ""}
                    aria-pressed={level === index + 1}
                    onClick={() => {
                      setLevel(index + 1);
                      const sourceFile = node?.sources[0]?.path;
                      const codeScope =
                        sourceFile && graph.nodes.has("file:" + sourceFile)
                          ? "file:" + sourceFile
                          : selected;
                      setScope(
                        index === 3 ? codeScope : index === 2 ? selected : "",
                      );
                    }}
                  >
                    {item}
                  </button>
                ))}
              </div>
            )}
            {view !== "system" && (
              <div className="scope-control">
                {scope || workflow || path.length > 0 ? (
                  <button
                    className="toolbar-button"
                    onClick={() => {
                      setScope("");
                      setWorkflow("");
                      setPath([]);
                      setStep(-1);
                    }}
                  >
                    <ArrowLeft size={14} /> <span>Overview</span>
                  </button>
                ) : (
                  <span>{diagram.nodes.length} visible components</span>
                )}
                {view === "dependencies" && (
                  <>
                    <select
                      aria-label="Dependency direction"
                      value={follow}
                      onChange={(event) =>
                        setFollow(event.target.value as Direction)
                      }
                    >
                      <option value="both">Both directions</option>
                      <option value="outgoing">Dependencies</option>
                      <option value="incoming">Dependents</option>
                    </select>
                    <select
                      aria-label="Dependency depth"
                      value={depth}
                      onChange={(event) => setDepth(Number(event.target.value))}
                    >
                      {[1, 2, 3, 4, 5].map((value) => (
                        <option value={value} key={value}>
                          Depth {value}
                        </option>
                      ))}
                    </select>
                    <button
                      className="toolbar-button"
                      onClick={() => {
                        setPathTarget("");
                        setModal("path");
                      }}
                    >
                      <GitBranch size={14} /> Find path
                    </button>
                  </>
                )}
                {view === "workflows" && workflow && (
                  <div className="stepper">
                    <Tool
                      title="Previous workflow step"
                      disabled={step < 0}
                      onClick={() => setStep(step - 1)}
                    >
                      <ArrowLeft size={14} />
                    </Tool>
                    <span>
                      {step < 0
                        ? "Entry point"
                        : `Step ${step + 1} / ${orderedWorkflow.length}`}
                    </span>
                    <Tool
                      title="Next workflow step"
                      disabled={step >= orderedWorkflow.length - 1}
                      onClick={() => {
                        setStep(step + 1);
                        if (orderedWorkflow[step + 1])
                          select(orderedWorkflow[step + 1].id);
                      }}
                    >
                      <ArrowRight size={14} />
                    </Tool>
                  </div>
                )}
              </div>
            )}
            <div className="graph-tools">
              <div className="menu-anchor">
                {menuButton("Layout options", <Layers3 size={15} />, "Layout")}
                {menu === "Layout options" && (
                  <div className="dropdown">
                    <button
                      onClick={() => {
                        setDirection("RIGHT");
                        setLayoutRequest((n) => n + 1);
                        setMenu("");
                      }}
                    >
                      <ArrowRight size={14} /> Auto layout horizontally
                    </button>
                    <button
                      onClick={() => {
                        setDirection("DOWN");
                        setLayoutRequest((n) => n + 1);
                        setMenu("");
                      }}
                    >
                      <ArrowDown size={14} /> Auto layout vertically
                    </button>
                    <button onClick={() => setSnap(!snap)}>
                      <Check size={14} className={snap ? "" : "invisible"} />{" "}
                      Snap to grid
                    </button>
                    <button onClick={() => setShowMap(!showMap)}>
                      <Check size={14} className={showMap ? "" : "invisible"} />{" "}
                      Minimap
                    </button>
                    <button onClick={() => setShowLabels(!showLabels)}>
                      <Check
                        size={14}
                        className={showLabels ? "" : "invisible"}
                      />{" "}
                      Edge labels
                    </button>
                  </div>
                )}
              </div>
              <div className="menu-anchor">
                {menuButton("Filters", <ListFilter size={15} />)}
                {menu === "Filters" && (
                  <div className="dropdown filters">
                    {view === "api" && (
                      <>
                        {[
                          [
                            "method",
                            "HTTP method",
                            [
                              ...new Set(
                                model?.entities
                                  .filter((item) => item.type === "endpoint")
                                  .map((item) => item.metadata.method ?? "") ??
                                  [],
                              ),
                            ],
                          ],
                          [
                            "module",
                            "Module",
                            [
                              ...new Set(
                                model?.entities
                                  .filter((item) => item.type === "endpoint")
                                  .map(
                                    (item) =>
                                      item.sources[0].path.split("/").at(-1) ??
                                      "",
                                  ) ?? [],
                              ),
                            ],
                          ],
                          [
                            "permission",
                            "Access hint",
                            [
                              ...new Set(
                                model?.entities.flatMap(
                                  (item) => item.metadata.accessHints ?? [],
                                ) ?? [],
                              ),
                            ],
                          ],
                          [
                            "service",
                            "Backend function",
                            [
                              ...new Set(
                                model?.entities.flatMap(
                                  (item) => item.metadata.services ?? [],
                                ) ?? [],
                              ),
                            ],
                          ],
                        ].map(([key, title, values]) => (
                          <label key={String(key)}>
                            {title}
                            <select
                              value={filters[key as keyof typeof filters]}
                              onChange={(event) =>
                                setFilters({
                                  ...filters,
                                  [String(key)]: event.target.value,
                                })
                              }
                            >
                              <option value="">All</option>
                              {(values as string[])
                                .filter(Boolean)
                                .sort()
                                .map((value) => (
                                  <option key={value} value={value}>
                                    {graph.nodes.get(value)?.name ?? value}
                                  </option>
                                ))}
                            </select>
                          </label>
                        ))}
                      </>
                    )}
                    <div className="menu-label">Visible layers</div>
                    {layers.map((layer) => (
                      <button
                        key={layer}
                        onClick={() =>
                          setHidden((old) =>
                            old.includes(layer)
                              ? old.filter((item) => item !== layer)
                              : [...old, layer],
                          )
                        }
                      >
                        <Check
                          size={14}
                          className={hidden.includes(layer) ? "invisible" : ""}
                        />{" "}
                        {layer}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              <div className="menu-anchor">
                {menuButton("Workspace actions", <Plus size={16} />)}
                {menu === "Workspace actions" && (
                  <div className="dropdown">
                    <button
                      onClick={() => {
                        beginEdit();
                        setMenu("");
                      }}
                    >
                      <Plus size={14} />
                      {mode === "actual" ? "Add annotation" : "Add component"}
                    </button>
                    <button
                      onClick={() => {
                        setModal("save");
                        setMenu("");
                      }}
                    >
                      <MapIcon size={14} /> Save current view
                    </button>
                    <button
                      onClick={() => {
                        setModal("group");
                        setMenu("");
                      }}
                    >
                      <Boxes size={14} /> Group selected local items
                    </button>
                    <button
                      onClick={() => {
                        importRef.current?.click();
                        setMenu("");
                      }}
                    >
                      <ArrowUpRight size={14} /> Import view or proposal
                    </button>
                    {workspace.saved.length > 0 && (
                      <button
                        onClick={() => {
                          download(
                            "saved-view.json",
                            JSON.stringify(
                              {
                                version: 1,
                                kind: "view",
                                view: workspace.saved.at(-1),
                              },
                              null,
                              2,
                            ),
                            "application/json",
                          );
                          setMenu("");
                        }}
                      >
                        <ArrowDownToLine size={14} /> Export latest saved view
                      </button>
                    )}
                    {mode === "proposed" && (
                      <>
                        <button
                          onClick={() => {
                            setModal("branch");
                            setMenu("");
                          }}
                        >
                          <GitBranch size={14} /> Fork proposal
                        </button>
                        <button
                          onClick={() => {
                            setModal("proposal");
                            setMenu("");
                          }}
                        >
                          <ArrowDownToLine size={14} /> Proposal and plan
                        </button>
                      </>
                    )}
                    <button
                      onClick={() => {
                        setModal("editor");
                        setMenu("");
                      }}
                    >
                      <Terminal size={14} /> Configure editor path
                    </button>
                  </div>
                )}
              </div>
              <Tool title="Undo" onClick={undo} disabled={!canUndo}>
                <Undo2 size={15} />
              </Tool>
              <Tool title="Redo" onClick={redo} disabled={!canRedo}>
                <Redo2 size={15} />
              </Tool>
              <Tool
                title="Architecture history"
                onClick={() => setModal("history")}
              >
                <History size={16} />
              </Tool>
            </div>
          </div>
          <div
            className="canvas-host"
            onClick={() => {
              if (menu) setMenu("");
              if (context) setContext(undefined);
            }}
          >
            {model ? (
              <Suspense
                fallback={
                  <div className="canvas-loading">Loading graph engine…</div>
                }
              >
                <Canvas
                  nodes={diagram.nodes}
                  edges={diagram.edges}
                  positions={positions}
                  selected={selected}
                  related={related}
                  pins={workspace.pins}
                  collapsed={workspace.collapsed}
                  direction={direction}
                  showLabels={showLabels}
                  showMap={showMap}
                  snap={snap}
                  layoutRequest={layoutRequest}
                  fitRequest={fitRequest}
                  projectionKey={
                    diagramKey + "|" + focus + "|" + JSON.stringify(filters)
                  }
                  proposal={mode === "proposed"}
                  annotationScope={workspace.annotations.length > 0}
                  dimUnrelated={focus || path.length > 0 || step >= 0}
                  changes={comparison?.marks ?? {}}
                  onSelect={select}
                  onDrill={drill}
                  onPosition={storePositions}
                  onToggle={toggleCollapse}
                  onComputed={setGenerated}
                  startingLayout={
                    mode === "actual" &&
                    view === "system" &&
                    level === 1 &&
                    !scope &&
                    !focus
                      ? contextLayout
                      : undefined
                  }
                  onContext={(id, x, y) => setContext({ id, x, y })}
                  onConnect={connect}
                  onEdgeSelect={(id) => {
                    setEdgeId(id);
                    setRightOpen(true);
                  }}
                  onSelection={setMulti}
                  onError={setMessage}
                />
              </Suspense>
            ) : (
              <div className="canvas-loading">
                <Activity size={20} />
                {loadError || "Loading extracted repository architecture…"}
              </div>
            )}
            <div className="canvas-badge">
              <span className={mode === "proposed" ? "proposed-dot" : ""} />
              {mode === "actual" ? (
                "Actual architecture"
              ) : (
                <select
                  aria-label="Proposal branch"
                  value={workspace.activeBranch}
                  onChange={(event) =>
                    update((current) => ({
                      ...current,
                      activeBranch: event.target.value,
                    }))
                  }
                >
                  {workspace.branches.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              )}
              {focus && (
                <button
                  aria-label="Exit dependency focus"
                  onClick={() => setFocus(false)}
                >
                  <X size={12} />
                </button>
              )}
            </div>
            {comparison && (
              <div className="comparison-badge">
                <span className="added">+{comparison.totals.added ?? 0}</span>
                <span className="modified">
                  ~{comparison.totals.modified ?? 0}
                </span>
                <span className="removed">
                  −{comparison.totals.removed ?? 0}
                </span>
                {prior && (
                  <button
                    onClick={() => setPrior(undefined)}
                    aria-label="Clear comparison"
                  >
                    <X size={12} />
                  </button>
                )}
              </div>
            )}
            {diagram.truncated > 0 && (
              <div className="graph-limit">
                {diagram.truncated} additional components · use search or drill
                down
              </div>
            )}
            <div className="canvas-legend">
              <span>
                <i className="blue" />
                Interface
              </span>
              <span>
                <i className="violet" />
                Application
              </span>
              <span>
                <i className="green" />
                Data
              </span>
              <span>
                <i className="amber" />
                External / security
              </span>
            </div>
          </div>
          <section className="bottom-panel" aria-label="Architecture health">
            <div
              className="resize-handle resize-top"
              onPointerDown={(event) =>
                resize(
                  event,
                  (delta) =>
                    setBottomHeight(
                      Math.max(110, Math.min(390, bottomHeight - delta)),
                    ),
                  "y",
                )
              }
            />
            <div className="bottom-tabs">
              {["Findings", "Validation", "Unresolved", "Extraction log"].map(
                (item) => (
                  <button
                    key={item}
                    className={item === bottomTab ? "active" : ""}
                    onClick={() => {
                      setBottomTab(item);
                      setBottomOpen(true);
                    }}
                  >
                    {item === "Findings" ? (
                      <Activity size={14} />
                    ) : item === "Validation" ? (
                      <ShieldCheck size={14} />
                    ) : item === "Unresolved" ? (
                      <CircleAlert size={14} />
                    ) : (
                      <Terminal size={14} />
                    )}
                    <span>{item}</span>
                    {item === "Findings" && model && (
                      <small>{model.findings.length}</small>
                    )}
                  </button>
                ),
              )}
              <Tool
                title={
                  bottomOpen ? "Collapse health panel" : "Expand health panel"
                }
                onClick={() => setBottomOpen(!bottomOpen)}
              >
                <PanelBottom size={14} />
              </Tool>
            </div>
            {bottomOpen && (
              <div className="bottom-content">
                {(bottomTab === "Findings" || bottomTab === "Unresolved") &&
                panelFindings?.length
                  ? panelFindings.map((item, index) => (
                      <button
                        className="finding-row"
                        key={index}
                        onClick={() => {
                          const id =
                            item.entities?.[0] ??
                            item.owner ??
                            (item.evidence[0] &&
                              "file:" + item.evidence[0].path);
                          if (id) jump(id);
                        }}
                      >
                        <CircleAlert
                          size={14}
                          className={
                            item.severity === "warning"
                              ? "warning-text"
                              : "info-text"
                          }
                        />
                        <strong>{item.kind}</strong>
                        <span>{item.explanation}</span>
                        {item.confidence !== undefined && (
                          <small>{Math.round(item.confidence * 100)}%</small>
                        )}
                      </button>
                    ))
                  : null}
                {(bottomTab === "Findings" || bottomTab === "Unresolved") &&
                  model &&
                  !panelFindings?.length && (
                    <p>No entries for this extraction.</p>
                  )}
                {bottomTab === "Validation" && model && (
                  <div className="validation-grid">
                    <div>
                      <Check size={17} />
                      <strong>Graph integrity verified</strong>
                      <span>
                        Entity IDs, hierarchy, edge targets and source ranges
                      </span>
                    </div>
                    <div>
                      <Database size={17} />
                      <strong>
                        {model.coverage.declaredTables} schema tables
                      </strong>
                      <span>SQLAlchemy PostgreSQL declarations</span>
                    </div>
                    <div>
                      <ShieldCheck size={17} />
                      <strong>
                        {model.coverage.contractOperations} OpenAPI operations
                      </strong>
                      <span>Offline FastAPI application contract</span>
                    </div>
                  </div>
                )}
                {bottomTab === "Extraction log" && model && (
                  <div className="extraction-log">
                    <p>
                      {model.extractedAt} · {model.commit}
                    </p>
                    <p>
                      {model.coverage.files} files · {model.coverage.python}{" "}
                      Python ASTs · {model.coverage.typescript} TypeScript ASTs
                    </p>
                    <p>
                      {model.coverage.changedAst} ASTs regenerated ·{" "}
                      {model.coverage.elapsedMs} ms extraction
                    </p>
                    {(syncError || loadError) && (
                      <p className="warning-text">{syncError || loadError}</p>
                    )}
                  </div>
                )}
              </div>
            )}
          </section>
        </main>
        {rightOpen && model && (
          <div className="right-panel">
            <div
              className="resize-handle resize-left"
              onPointerDown={(event) =>
                resize(
                  event,
                  (delta) =>
                    setRightWidth(
                      Math.max(254, Math.min(540, rightWidth - delta)),
                    ),
                  "x",
                )
              }
            />
            <Inspector
              node={node}
              edge={edge}
              model={model}
              index={graph}
              select={jump}
              close={() => setRightOpen(false)}
              pin={() => selected && pin(selected)}
              pinned={workspace.pins.includes(selected)}
              focus={() => {
                setFocus(true);
                setPath([]);
              }}
              back={() => navigateSelection(-1)}
              forward={() => navigateSelection(1)}
              canBack={selectionHistory.index > 0}
              canForward={
                selectionHistory.index < selectionHistory.ids.length - 1
              }
              rootPath={rootPath}
              edit={
                node?.id.startsWith("local:") && node.type !== "group"
                  ? () => beginEdit(node.id)
                  : undefined
              }
              remove={
                (mode === "proposed" || node?.status === "annotation") &&
                (edge || node)
                  ? () => remove(edge?.id ?? node!.id)
                  : undefined
              }
            />
          </div>
        )}
      </div>
      <footer className="status-bar">
        <span>
          <i className={loadError || syncError ? "bad" : ""} />
          {loadError || syncError
            ? "Extraction attention"
            : model
              ? "Extraction ready"
              : "Loading extraction"}
        </span>
        <span>
          <GitBranch size={12} /> {model?.commit.slice(0, 7) ?? "—"}
        </span>
        <span className="footer-visibility">
          <Eye size={12} /> {diagram.nodes.length} nodes ·{" "}
          {diagram.edges.length} edges
        </span>
        <div>
          {model && <span>Synced {time(model.extractedAt)}</span>}
          <span>Static analysis</span>
        </div>
      </footer>
      <input
        type="file"
        accept=".json,application/json"
        hidden
        ref={importRef}
        onChange={(event) => {
          void importWorkspace(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      {context && (
        <div
          className="context-menu dropdown"
          style={{
            left: Math.min(context.x, window.innerWidth - 214),
            top: Math.min(context.y, window.innerHeight - 190),
          }}
        >
          <button
            onClick={() => {
              drill(context.id);
              setContext(undefined);
            }}
          >
            <ArrowUpRight size={14} /> Drill into component
          </button>
          <button
            onClick={() => {
              pin(context.id);
              setContext(undefined);
            }}
          >
            <MapIcon size={14} />
            {workspace.pins.includes(context.id)
              ? "Unpin position"
              : "Pin position"}
          </button>
          <button
            onClick={() => {
              select(context.id);
              setFocus(true);
              setContext(undefined);
            }}
          >
            <Network size={14} /> Focus dependencies
          </button>
          {(mode === "proposed" ||
            graph.nodes.get(context.id)?.status === "annotation") && (
            <button onClick={() => remove(context.id)}>
              <X size={14} /> Remove from diagram
            </button>
          )}
        </div>
      )}
      {command && (
        <Modal title="Search architecture" onClose={() => setCommand(false)}>
          <div className="search-input">
            <Search size={18} />
            <input
              autoFocus
              aria-label="Search components"
              value={query}
              placeholder="Search by name, type, or source path"
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && results[0]) {
                  event.preventDefault();
                  jump(results[0].id);
                }
              }}
            />
          </div>
          <div className="search-results">
            {!deferredQuery.trim() ? (
              views.map(([id, title, Icon]) => (
                <button
                  key={id}
                  onClick={() => {
                    changeView(id);
                    setCommand(false);
                  }}
                >
                  <Icon size={16} />
                  <span>{title}</span>
                  <small>Open diagram</small>
                </button>
              ))
            ) : (
              <>
                {results.map((item) => {
                  const Icon = icons[item.type] ?? FileCode2;
                  return (
                    <button key={item.id} onClick={() => jump(item.id)}>
                      <Icon size={16} />
                      <span>{item.name}</span>
                      <small>{item.sources[0]?.path ?? item.type}</small>
                    </button>
                  );
                })}
                {edgeResults.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => {
                      setEdgeId(item.id);
                      setCommand(false);
                      setRightOpen(true);
                    }}
                  >
                    <ArrowLeftRight size={16} />
                    <span>{item.type}</span>
                    <small>
                      {graph.nodes.get(item.source)?.name} →{" "}
                      {graph.nodes.get(item.target)?.name}
                    </small>
                  </button>
                ))}
                {!results.length && !edgeResults.length && (
                  <p>No matching repository entities or relationships.</p>
                )}
              </>
            )}
          </div>
        </Modal>
      )}
      {modal && (
        <Modal
          title={
            {
              component: editing
                ? "Edit workspace item"
                : mode === "actual"
                  ? "Add annotation"
                  : "Add proposed component",
              export: "Export architecture",
              history: "Architecture history",
              path: "Find dependency path",
              save: "Save view",
              group: "Group selected items",
              branch: "Fork proposal",
              proposal: "Export proposal",
              editor: "Local editor integration",
            }[modal] ?? ""
          }
          onClose={() => setModal("")}
        >
          {modal === "component" && (
            <form className="dialog-form" onSubmit={addOrEdit}>
              <label>
                Name
                <input
                  name="name"
                  autoFocus
                  defaultValue={graph.nodes.get(editing)?.name}
                  required
                  maxLength={100}
                />
              </label>
              {mode === "proposed" && !editing && (
                <label>
                  Type
                  <select
                    value={newType}
                    onChange={(event) => setNewType(event.target.value)}
                  >
                    {localTypes.map((type) => (
                      <option key={type} value={type}>
                        {labels[type] ?? type}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                Description
                <textarea
                  name="description"
                  rows={3}
                  defaultValue={graph.nodes.get(editing)?.description}
                />
              </label>
              {newType === "table" && (
                <label>
                  Columns (name, type, flags)
                  <textarea
                    name="columns"
                    rows={5}
                    placeholder="id, UUID, pk"
                    defaultValue={graph.nodes
                      .get(editing)
                      ?.metadata.columns?.map((column) =>
                        [
                          column.name,
                          column.type,
                          column.primary
                            ? "pk"
                            : column.nullable
                              ? ""
                              : "required",
                        ].join(", "),
                      )
                      .join("\n")}
                  />
                </label>
              )}
              <button className="primary-button" type="submit">
                {editing ? "Save changes" : "Add to diagram"}
              </button>
            </form>
          )}
          {modal === "export" && (
            <div className="dialog-form">
              <label>
                Export scope
                <select
                  value={exportAll ? "all" : "view"}
                  onChange={(event) =>
                    setExportAll(event.target.value === "all")
                  }
                >
                  <option value="view">Current diagram</option>
                  <option value="all">Complete architecture</option>
                </select>
              </label>
              <div className="export-options">
                {formats.map(([title, format]) => (
                  <button
                    key={format}
                    disabled={exportAll && format === "png"}
                    onClick={() => {
                      const nodes = exportAll
                        ? effective.entities
                        : diagram.nodes;
                      const edges = exportAll
                        ? effective.relationships
                        : diagram.edges;
                      void exportDiagram(
                        format,
                        nodes,
                        edges,
                        { ...generated, ...positions },
                        exportAll && model
                          ? { ...model, entities: nodes, relationships: edges }
                          : undefined,
                      ).then(
                        () => setMessage(`${title} export ready`),
                        () => setMessage("Export failed."),
                      );
                      setModal("");
                    }}
                  >
                    <ArrowDownToLine size={14} />
                    {title}
                  </button>
                ))}
              </div>
            </div>
          )}
          {modal === "history" && (
            <div className="history-list">
              {history.length <= 1 && (
                <p>
                  A second repository snapshot is needed to compare changes.
                </p>
              )}
              {history.map((item, index) => (
                <button
                  key={item.id}
                  disabled={index === 0}
                  onClick={() => {
                    void readJson<Model>(`history/${item.id}.json`).then(
                      (value) => {
                        setPrior(value);
                        setMode("actual");
                        setModal("");
                        setMessage(
                          "Comparing the selected snapshot with the current architecture",
                        );
                      },
                      () => setMessage("Snapshot unavailable."),
                    );
                  }}
                >
                  <History size={16} />
                  <span>
                    <strong>
                      {item.commit.slice(0, 9)} {index === 0 ? "· Current" : ""}
                    </strong>
                    <small>
                      {new Date(item.extractedAt).toLocaleString()} ·{" "}
                      {item.entities} nodes
                    </small>
                  </span>
                  <ChevronRight size={15} />
                </button>
              ))}
            </div>
          )}
          {modal === "path" && (
            <div className="dialog-form">
              <p>Start at {node?.name ?? "a selected component"}.</p>
              <label>
                Find destination
                <input
                  autoFocus
                  value={pathTarget}
                  onChange={(event) => setPathTarget(event.target.value)}
                />
              </label>
              <div className="search-results">
                {targetResults.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => {
                      const route = findPath(graph, selected, item.id, follow);
                      if (!route.length)
                        setMessage(
                          "No resolved path in the selected direction.",
                        );
                      else {
                        setPath(route);
                        setFocus(true);
                        setModal("");
                      }
                    }}
                  >
                    <Network size={14} />
                    <span>{item.name}</span>
                    <small>{item.type}</small>
                  </button>
                ))}
              </div>
            </div>
          )}
          {["save", "group", "branch"].includes(modal) && (
            <form
              className="dialog-form"
              onSubmit={
                modal === "save"
                  ? savedView
                  : modal === "group"
                    ? buildGroup
                    : createBranch
              }
            >
              <label>
                Name
                <input autoFocus name="name" required maxLength={100} />
              </label>
              {modal === "group" && (
                <p>
                  Shift-drag to select several local items before creating a
                  group.
                </p>
              )}
              <button className="primary-button" type="submit">
                {modal === "save"
                  ? "Save view"
                  : modal === "group"
                    ? "Create group"
                    : "Fork proposal"}
              </button>
            </form>
          )}
          {modal === "proposal" && branch && model && (
            <div className="export-options">
              <button
                onClick={() =>
                  download(
                    "architecture-proposal.json",
                    JSON.stringify(
                      { version: 1, kind: "proposal", proposal: branch },
                      null,
                      2,
                    ),
                    "application/json",
                  )
                }
              >
                <ArrowDownToLine size={14} /> Proposal JSON
              </button>
              <button
                onClick={() =>
                  download(
                    "implementation-plan.md",
                    planMarkdown(branch, model),
                  )
                }
              >
                <ArrowDownToLine size={14} /> Implementation plan
              </button>
            </div>
          )}
          {modal === "editor" && (
            <form
              className="dialog-form"
              onSubmit={(event) => {
                event.preventDefault();
                const value = String(
                  new FormData(event.currentTarget).get("path"),
                ).trim();
                if (value && !value.startsWith("/")) {
                  setMessage("Enter an absolute repository path.");
                  return;
                }
                setRootPath(value);
                localStorage.setItem("studio-repository-path", value);
                setModal("");
              }}
            >
              <label>
                Absolute repository path
                <input
                  name="path"
                  autoFocus
                  defaultValue={rootPath}
                  placeholder="/home/you/repos/project"
                />
              </label>
              <p>
                Enables VS Code links in the inspector. The path is stored in
                this browser.
              </p>
              <button className="primary-button" type="submit">
                Save editor path
              </button>
            </form>
          )}
        </Modal>
      )}
      {message && (
        <div className="toast" role="status">
          {message}
          <button aria-label="Dismiss message" onClick={() => setMessage("")}>
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
