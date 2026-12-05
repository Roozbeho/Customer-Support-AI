import { memo, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  BaseEdge,
  Handle,
  MarkerType,
  MiniMap,
  NodeResizer,
  Position,
  ReactFlow,
  ReactFlowProvider,
  SelectionMode,
  applyNodeChanges,
  getBezierPath,
  useReactFlow,
  useUpdateNodeInternals,
  type Connection,
  type Edge as FlowEdge,
  type EdgeProps,
  type Node,
  type NodeChange,
  type NodeProps,
} from "@xyflow/react";
import {
  ChevronDown,
  ChevronRight,
  Maximize,
  Minus,
  Pin,
  Plus,
  Scan,
  X,
  FileCode2,
} from "lucide-react";
import type { Edge, Entity, Position as SavedPosition } from "./model";
import { icons, labels, tone } from "./visual";
import { createLayoutEngine } from "./layout";

type CanvasData = {
  entity: Entity;
  active: boolean;
  pinned: boolean;
  collapsed: boolean;
  related: boolean;
  canResize: boolean;
  canDrill: boolean;
  status?: string;
  lod: number;
  onDrill: (id: string) => void;
  onToggle: (id: string) => void;
  onResize: (id: string, value: SavedPosition) => void;
};
type StudioNode = Node<CanvasData, "architecture">;
type StudioEdge = FlowEdge<
  { label: string; related: boolean; status?: string },
  "architecture"
>;
export type CanvasNode = StudioNode;
type DiagramProps = {
  nodes: Entity[];
  edges: Edge[];
  positions: Record<string, SavedPosition>;
  selected: string;
  related: Set<string>;
  pins: string[];
  collapsed: string[];
  direction: "RIGHT" | "DOWN";
  showLabels: boolean;
  showMap: boolean;
  snap: boolean;
  layoutRequest: number;
  fitRequest: number;
  projectionKey: string;
  proposal: boolean;
  annotationScope: boolean;
  dimUnrelated: boolean;
  changes: Record<string, string>;
  onSelect: (id: string) => void;
  onDrill: (id: string) => void;
  onPosition: (changes: Record<string, SavedPosition>) => void;
  onComputed: (changes: Record<string, SavedPosition>) => void;
  startingLayout?: Record<string, SavedPosition>;
  onContext: (id: string, x: number, y: number) => void;
  onToggle: (id: string) => void;
  onConnect: (connection: Connection) => void;
  onEdgeSelect: (id: string) => void;
  onSelection: (ids: string[]) => void;
  onError: (message: string) => void;
};

function subtitle(entity: Entity) {
  if (entity.type === "endpoint") return entity.metadata.path;
  if (entity.type === "table")
    return `${entity.metadata.columns?.length ?? 0} fields`;
  const hints: Record<string, string> = {
    "application:frontend": "React · Persian workspace",
    "application:backend": "FastAPI · Support API",
    "deploy:service:edge": "Nginx · HTTPS ingress",
    "deploy:service:postgres": "Authoritative data store",
    "deploy:service:redis": "Session cache",
    "deploy:service:rabbitmq": "AMQP · Background jobs",
    "deploy:service:keycloak": "OpenID Connect",
    "deploy:service:seaweedfs": "S3-compatible audio",
    "deploy:service:s3": "Private S3 gateway",
    "deploy:service:api": "API container",
    "deploy:service:gapgpt-proxy": "Optional inference proxy",
    "external:gapgpt": "External inference",
    "actor:browser": "OIDC browser session",
  };
  return (
    hints[entity.id] ||
    entity.sources[0]?.path.split("/").at(-1) ||
    entity.description
  );
}

const ArchitectureNode = memo(function ArchitectureNode({
  id,
  data,
  selected,
}: NodeProps<StudioNode>) {
  const {
    entity,
    active,
    collapsed,
    related,
    canResize,
    canDrill,
    status,
    lod,
    onToggle,
    onResize,
    onDrill,
    pinned,
  } = data;
  const Icon = icons[entity.type] ?? FileCode2;
  const color = tone(entity);
  const fields = entity.metadata.columns ?? [];
  const expanded = fields.length > 0 && !collapsed;
  const internals = useUpdateNodeInternals();
  useEffect(() => {
    internals(id);
  }, [id, expanded, lod, internals]);
  const method = entity.type === "endpoint" ? entity.metadata.method : null;
  return (
    <article
      className={`architecture-node tone-${color} ${selected || active ? "selected" : ""} ${related ? "related" : ""} ${status ?? ""}`}
      aria-label={entity.name}
      data-entity={id}
      onDoubleClick={(event) => {
        event.stopPropagation();
        onDrill(id);
      }}
    >
      <NodeResizer
        isVisible={Boolean(selected && canResize)}
        minWidth={220}
        minHeight={76}
        onResizeEnd={(_, change) => onResize(id, change)}
      />
      <Handle type="target" position={Position.Left} id="input" />
      <div className="node-main">
        <div className="node-symbol">
          <Icon size={17} strokeWidth={1.85} />
        </div>
        <div className="node-text">
          <div className="node-kind">
            {method ?? labels[entity.type] ?? entity.type}
          </div>
          <div className="node-name">
            {entity.type === "endpoint" ? entity.metadata.path : entity.name}
          </div>
          {lod > 0 && entity.type !== "endpoint" && (
            <div className="node-subtitle">{subtitle(entity)}</div>
          )}
        </div>
        {fields.length > 0 && (
          <button
            className="node-toggle nodrag"
            type="button"
            aria-label={expanded ? "Collapse table" : "Expand table"}
            onClick={() => onToggle(id)}
          >
            {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
        )}
        {pinned && <Pin size={12} className="node-pin" />}
      </div>
      {expanded && (
        <div className="field-list">
          {fields.map((field) => (
            <div className="field" key={field.name}>
              <Handle id={field.name} type="target" position={Position.Left} />
              <span className="field-keys">
                {field.primary
                  ? "PK"
                  : field.references.length
                    ? "FK"
                    : field.unique
                      ? "UQ"
                      : ""}
              </span>
              <span title={field.name}>{field.name}</span>
              <small title={field.type}>{field.type}</small>
              <Handle id={field.name} type="source" position={Position.Right} />
            </div>
          ))}
        </div>
      )}
      {lod >= 2 && canDrill && !expanded && (
        <div className="node-hint">Double-click to explore</div>
      )}
      <Handle type="source" position={Position.Right} id="output" />
    </article>
  );
});

const ArchitectureEdge = memo(function ArchitectureEdge(
  props: EdgeProps<StudioEdge>,
) {
  const {
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    id,
    markerEnd,
    data,
    selected,
  } = props;
  const [curve, x, y] = getBezierPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    curvature: 0.28,
  });
  return (
    <>
      <BaseEdge
        id={id}
        path={curve}
        markerEnd={markerEnd}
        style={{ strokeWidth: selected || data?.related ? 2 : 1.4 }}
      />
      {data?.label && (
        <text x={x} y={y - 6} className="edge-caption" textAnchor="middle">
          {data.label}
        </text>
      )}
    </>
  );
});
const nodeTypes = { architecture: ArchitectureNode };
const edgeTypes = { architecture: ArchitectureEdge };

function dimensions(entity: Entity, collapsed: boolean, saved?: SavedPosition) {
  if (entity.type === "table")
    return {
      width: Math.max(saved?.width ?? 0, 284),
      height:
        75 + (collapsed ? 0 : (entity.metadata.columns?.length ?? 0) * 23 + 4),
    };
  return { width: saved?.width ?? 229, height: saved?.height ?? 76 };
}
function handles(
  entity: Entity,
  width: number,
  collapsed: boolean,
): StudioNode["handles"] {
  const handlesAt = (
    left: string,
    right: string,
    y: number,
  ): NonNullable<StudioNode["handles"]> => [
    {
      id: left,
      type: "target",
      position: Position.Left,
      x: -3,
      y,
      width: 6,
      height: 6,
    },
    {
      id: right,
      type: "source",
      position: Position.Right,
      x: width - 3,
      y,
      width: 6,
      height: 6,
    },
  ];
  return [
    ...handlesAt("input", "output", 33),
    ...(!collapsed
      ? (entity.metadata.columns ?? []).flatMap((column, i) =>
          handlesAt(column.name, column.name, 83 + i * 23),
        )
      : []),
  ];
}

function DashboardFlow(props: DiagramProps) {
  const {
    nodes: entities,
    edges: links,
    positions,
    selected,
    related,
    pins,
    collapsed,
    direction,
    projectionKey,
    layoutRequest,
    fitRequest,
    changes,
    dimUnrelated,
  } = props;
  const flow = useReactFlow<StudioNode, StudioEdge>();
  const [computed, setComputed] = useState<Record<string, SavedPosition>>({});
  const [drag, setDrag] = useState<Record<string, SavedPosition>>({});
  const [lod, setLod] = useState(1);
  const worker = useRef<ReturnType<typeof createLayoutEngine> | null>(null);
  const selection = useRef(new Set<string>());
  const ticket = useRef(0);
  const properties = useRef(props);
  properties.current = props;
  const projection = useRef({ entities, positions, links, collapsed });
  projection.current = { entities, positions, links, collapsed };

  useEffect(() => {
    const client = createLayoutEngine();
    worker.current = client;
    return () => {
      ticket.current++;
      client.close();
      worker.current = null;
    };
  }, []);

  useEffect(() => {
    selection.current.clear();
    setDrag({});
  }, [projectionKey]);

  const last = useRef(layoutRequest);
  const geometry = entities
    .map((node) => [node.id, collapsed.includes(node.id)])
    .flat()
    .join("|");
  const edgeGeometry = links.map((edge) => edge.id).join("|");
  useEffect(() => {
    const { entities, positions, links, collapsed } = projection.current;
    const persist = last.current !== layoutRequest;
    last.current = layoutRequest;
    const generation = ++ticket.current;
    const startingLayout = properties.current.startingLayout;
    const plan =
      !persist &&
      startingLayout &&
      entities.every((item) => startingLayout[item.id])
        ? Promise.resolve(startingLayout)
        : worker.current?.layout(
            direction,
            entities.map((entity) => ({
              id: entity.id,
              ...dimensions(
                entity,
                collapsed.includes(entity.id),
                positions[entity.id],
              ),
            })),
            links,
          );
    void plan
      ?.then((next) => {
        if (generation !== ticket.current) return;
        setComputed(next);
        properties.current.onComputed(next);
        if (persist) {
          const { pins, positions } = properties.current;
          const reset = Object.fromEntries(
            Object.entries(next).map(([id, point]) => [
              id,
              pins.includes(id) && positions[id]
                ? positions[id]
                : { ...positions[id], ...point },
            ]),
          );
          properties.current.onPosition(reset);
        }
        const values = entities.map((item) => {
          const position =
            ((!persist || properties.current.pins.includes(item.id)) &&
              positions[item.id]) ||
            next[item.id];
          return {
            ...position,
            ...dimensions(
              item,
              collapsed.includes(item.id),
              positions[item.id],
            ),
          };
        });
        if (values.length) {
          const x = Math.min(...values.map((p) => p.x));
          const y = Math.min(...values.map((p) => p.y));
          const width = Math.max(...values.map((p) => p.x + p.width)) - x;
          const height = Math.max(...values.map((p) => p.y + p.height)) - y;
          requestAnimationFrame(() => {
            if (generation === ticket.current)
              void flow.fitBounds({ x, y, width, height }, { padding: 0.18 });
          });
        }
      })
      .catch(() => {
        if (generation === ticket.current)
          properties.current.onError(
            "ELK could not lay out the view. Manual positions remain available.",
          );
      });
  }, [projectionKey, direction, layoutRequest, geometry, edgeGeometry, flow]);

  useEffect(() => {
    if (fitRequest) void flow.fitView({ padding: 0.18, duration: 250 });
  }, [fitRequest, flow]);

  const graphNodes: StudioNode[] = entities.map((entity, index) => {
    const position = drag[entity.id] ??
      positions[entity.id] ??
      computed[entity.id] ?? {
        x: (index % 4) * 272,
        y: Math.floor(index / 4) * 126,
      };
    const isCollapsed = collapsed.includes(entity.id);
    const previous = positions[entity.id];
    const size = dimensions(entity, isCollapsed, previous);
    const selectedNode = selection.current.has(entity.id);
    return {
      id: entity.id,
      type: "architecture",
      position,
      selected: selectedNode,
      initialWidth: size.width,
      initialHeight: size.height,
      measured: size,
      handles: handles(entity, size.width, isCollapsed),
      draggable: !pins.includes(entity.id),
      style: {
        width: size.width,
        ...(entity.type !== "table" && previous?.height
          ? { height: size.height }
          : {}),
        opacity:
          !dimUnrelated ||
          !related.size ||
          related.has(entity.id) ||
          selected === entity.id
            ? 1
            : 0.23,
      },
      data: {
        entity,
        active: selected === entity.id,
        related: related.has(entity.id),
        pinned: pins.includes(entity.id),
        canResize: entity.type !== "table",
        collapsed: isCollapsed,
        canDrill: true,
        status: changes[entity.id],
        lod,
        onDrill: props.onDrill,
        onToggle: props.onToggle,
        onResize: (id, value) => props.onPosition({ [id]: value }),
      },
    };
  });

  const graphEdges = useMemo<StudioEdge[]>(
    () =>
      links.map((link) => {
        const changed = changes[link.id];
        const active = related.has(link.source) && related.has(link.target);
        return {
          id: link.id,
          type: "architecture",
          source: link.source,
          target: link.target,
          sourceHandle:
            (!collapsed.includes(link.source) && link.sourceField) || "output",
          targetHandle:
            (!collapsed.includes(link.target) && link.targetField) || "input",
          animated: active && /HTTP|AMQP|queue|entry point/.test(link.type),
          markerEnd: {
            type: MarkerType.ArrowClosed,
            width: 14,
            height: 14,
            color: active ? "#a99bff" : "#596579",
          },
          className: `${active ? "edge-related" : ""} ${changed ?? ""}`,
          data: {
            label:
              props.showLabels && lod > 0
                ? (link.cardinality ?? link.type)
                : "",
            related: active,
            status: changed,
          },
        };
      }),
    [links, collapsed, changes, related, props.showLabels, lod],
  );

  function onChange(changes: NodeChange<StudioNode>[]) {
    const moving = changes.flatMap((change) =>
      change.type === "position" && change.position
        ? [[change.id, change.position] as const]
        : [],
    );
    if (moving.length)
      setDrag((current) => ({ ...current, ...Object.fromEntries(moving) }));
    if (changes.some((change) => change.type === "select")) {
      const updated = applyNodeChanges(
        changes.filter((change) => change.type === "select"),
        graphNodes,
      );
      selection.current = new Set(
        updated.filter((node) => node.selected).map((node) => node.id),
      );
      props.onSelection([...selection.current]);
    }
  }

  return (
    <ReactFlow<StudioNode, StudioEdge>
      nodes={graphNodes}
      edges={graphEdges}
      nodeTypes={nodeTypes}
      edgeTypes={edgeTypes}
      colorMode="dark"
      onlyRenderVisibleElements
      onNodesChange={onChange}
      onNodeClick={(_, node) => props.onSelect(node.id)}
      zoomOnDoubleClick={false}
      onEdgeClick={(_, edge) => props.onEdgeSelect(edge.id)}
      onNodeContextMenu={(event, node) => {
        event.preventDefault();
        props.onContext(node.id, event.clientX, event.clientY);
      }}
      onNodeDragStop={(_, node, moved) => {
        const affected = moved.length ? moved : [node];
        props.onPosition(
          Object.fromEntries(
            affected.map((item) => [
              item.id,
              { ...positions[item.id], ...item.position },
            ]),
          ),
        );
        setDrag({});
      }}
      onConnect={props.onConnect}
      nodesConnectable={props.proposal}
      onMoveEnd={(_, viewport) =>
        setLod(viewport.zoom < 0.45 ? 0 : viewport.zoom > 1.05 ? 2 : 1)
      }
      minZoom={0.08}
      maxZoom={2.25}
      fitView
      fitViewOptions={{ padding: 0.19, maxZoom: 1.02 }}
      snapToGrid={props.snap}
      snapGrid={[16, 16]}
      selectionMode={SelectionMode.Partial}
      multiSelectionKeyCode={["Meta", "Control"]}
      selectionKeyCode="Shift"
      deleteKeyCode={null}
      proOptions={{ hideAttribution: true }}
      defaultEdgeOptions={{ type: "architecture" }}
    >
      <Background
        variant={BackgroundVariant.Dots}
        gap={20}
        color="var(--dots)"
        size={1}
      />
      {props.showMap && (
        <MiniMap<StudioNode>
          pannable
          zoomable
          ariaLabel="Architecture minimap"
          nodeColor={(node) =>
            ({
              blue: "#5085d3",
              violet: "#8977e4",
              green: "#43a38d",
              amber: "#b28c59",
              slate: "#68758a",
            })[tone(node.data.entity)]
          }
          maskColor="var(--map-mask)"
        />
      )}
      <div className="canvas-controls" aria-label="Canvas controls">
        <button
          title="Zoom in"
          aria-label="Zoom in"
          onClick={() => void flow.zoomIn()}
        >
          <Plus size={16} />
        </button>
        <button
          title="Zoom out"
          aria-label="Zoom out"
          onClick={() => void flow.zoomOut()}
        >
          <Minus size={16} />
        </button>
        <button
          title="Fit diagram"
          aria-label="Fit diagram"
          onClick={() => void flow.fitView({ padding: 0.2, duration: 240 })}
        >
          <Scan size={16} />
        </button>
        <button
          title="Fullscreen"
          aria-label="Fullscreen"
          onClick={() => {
            if (document.fullscreenElement) void document.exitFullscreen();
            else
              void document
                .querySelector(".canvas-host")
                ?.requestFullscreen()
                .catch(() => props.onError("Fullscreen is unavailable."));
          }}
        >
          <Maximize size={15} />
        </button>
      </div>
      {props.annotationScope && (
        <span className="canvas-note">Annotations are stored locally.</span>
      )}
      {!entities.length && (
        <div className="canvas-empty">
          <X size={20} />
          <strong>No matching components</strong>
          <span>Adjust your filters or choose a different view.</span>
        </div>
      )}
    </ReactFlow>
  );
}

export default function Canvas(props: DiagramProps) {
  return (
    <ReactFlowProvider>
      <DashboardFlow {...props} />
    </ReactFlowProvider>
  );
}
