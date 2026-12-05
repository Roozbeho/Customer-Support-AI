import { useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Code2,
  Crosshair,
  ExternalLink,
  FileCode2,
  PanelRightClose,
  Pin,
  ShieldCheck,
  X,
} from "lucide-react";
import { icons, labels, tone } from "./visual";
import { walk, type Index } from "./graph";
import type { Edge, Entity, Model, Source } from "./model";

function format(value: unknown) {
  return JSON.stringify(value, null, 2);
}
function SourceRef({ source }: { source: Source }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      className="source-ref"
      type="button"
      title="Copy repository-relative source reference"
      onClick={() =>
        void navigator.clipboard
          .writeText(`${source.path}:${source.line}`)
          .then(
            () => setCopied(true),
            () => setCopied(false),
          )
      }
    >
      <FileCode2 size={13} />
      <span>{copied ? "Source reference copied" : source.path}</span>
      <small>{source.line}</small>
    </button>
  );
}
function Section({
  title,
  children,
  open = false,
}: {
  title: string;
  children: React.ReactNode;
  open?: boolean;
}) {
  return (
    <details className="inspect-section" open={open}>
      <summary>
        {title}
        <ChevronRight size={13} />
      </summary>
      {children}
    </details>
  );
}
const content: Record<string, string> = {
  "application:backend":
    "FastAPI application factory. Registers routers, request context, body limits and error handlers.",
  "application:frontend":
    "React workspace for call operations, recorded audio, review, complaint evidence and ticket queues.",
  "deploy:service:edge":
    "Nginx serves the workspace and proxies API and identity traffic through configured locations.",
  "application:database":
    "SQLAlchemy Core declarations for the PostgreSQL schema. Alembic revisions create and grant access to the tables.",
};

export default function Inspector({
  node,
  edge,
  model,
  index,
  select,
  close,
  pin,
  pinned,
  focus,
  back,
  forward,
  edit,
  remove,
  canBack,
  canForward,
  rootPath,
}: {
  node?: Entity;
  edge?: Edge;
  model: Model;
  index: Index;
  select: (id: string) => void;
  close: () => void;
  pin: () => void;
  pinned: boolean;
  focus: () => void;
  back: () => void;
  forward: () => void;
  edit?: () => void;
  remove?: () => void;
  canBack: boolean;
  canForward: boolean;
  rootPath: string;
}) {
  const [tab, setTab] = useState("Overview");
  const Icon = node ? (icons[node.type] ?? FileCode2) : Code2;
  const from = node ? (index.outgoing.get(node.id) ?? []) : [];
  const to = node ? (index.incoming.get(node.id) ?? []) : [];
  const issues = node
    ? model.findings.filter((finding) => finding.entities?.includes(node.id))
    : [];
  const related = node
    ? [
        ...walk(
          index,
          node.id,
          3,
          "both",
          (link) => link.type !== "wraps request",
        ).keys(),
      ]
        .map((id) => index.nodes.get(id)!)
        .filter((value) => value && value.id !== node.id)
    : [];
  const relevantTests = related.filter((item) => item.layer === "tests");
  const tables = new Set([
    ...(node?.metadata.tables ?? []),
    ...related.filter((item) => item.type === "table").map((item) => item.id),
  ]);
  const endpointIds = new Set([
    ...related
      .filter((item) => item.type === "endpoint")
      .map((item) => item.id),
    ...model.entities
      .filter(
        (item) =>
          item.type === "endpoint" &&
          (item.metadata.tables?.includes(node?.id ?? "") ||
            item.metadata.services?.includes(node?.id ?? "")),
      )
      .map((item) => item.id),
  ]);
  const nodeLink = (id: string) => {
    const target = index.nodes.get(id);
    return (
      target && (
        <button className="inspect-link" key={id} onClick={() => select(id)}>
          <span>{target.name}</span>
          <ArrowUpRight size={12} />
        </button>
      )
    );
  };
  const links = (values: Edge[], direction: "input" | "output") =>
    values.length ? (
      values.slice(0, 30).map((link) => (
        <button
          className="relationship-row"
          key={link.id}
          onClick={() =>
            select(direction === "input" ? link.source : link.target)
          }
        >
          {direction === "input" ? (
            <ArrowDownRight size={12} />
          ) : (
            <ArrowUpRight size={12} />
          )}
          <span>
            {index.nodes.get(direction === "input" ? link.source : link.target)
              ?.name ?? "Unavailable"}
          </span>
          <small>{link.type}</small>
        </button>
      ))
    ) : (
      <div className="inspect-empty">No resolved relationships.</div>
    );
  const metadataEntries = node
    ? Object.entries(node.metadata).filter(
        ([key, value]) =>
          value !== undefined &&
          ![
            "preview",
            "fingerprint",
            "parameters",
            "returns",
            "columns",
            "controller",
            "path",
            "method",
            "responses",
            "requestBody",
            "indexes",
            "unique",
            "primary",
            "tables",
            "migrations",
            "services",
            "security",
            "accessHints",
          ].includes(key),
      )
    : [];
  const source = node?.sources[0];
  return (
    <aside className="inspector" aria-label="Node inspector">
      <div className="panel-title">
        <span>
          <Crosshair size={15} /> Inspector
        </span>
        <div className="button-strip">
          <button
            className="icon-button"
            title="Previous component"
            aria-label="Previous component"
            onClick={back}
            disabled={!canBack}
          >
            <ChevronLeft size={15} />
          </button>
          <button
            className="icon-button"
            title="Next component"
            aria-label="Next component"
            onClick={forward}
            disabled={!canForward}
          >
            <ChevronRight size={15} />
          </button>
          <button
            className="icon-button"
            title="Collapse inspector"
            aria-label="Collapse inspector"
            onClick={close}
          >
            <PanelRightClose size={14} />
          </button>
        </div>
      </div>
      {edge ? (
        <div className="inspector-body">
          <div className="entity-header">
            <div className="entity-kind">Relationship</div>
            <h2>{edge.type}</h2>
            <span className="status-pill">
              {edge.status} · {Math.round(edge.confidence * 100)}%
            </span>
          </div>
          <Section title="Connected components" open>
            {nodeLink(edge.source)}
            {nodeLink(edge.target)}
          </Section>
          {edge.cardinality && (
            <Section title="Cardinality" open>
              <p>
                {edge.sourceField} → {edge.targetField} · {edge.cardinality}
              </p>
            </Section>
          )}
          <Section title="Evidence" open>
            {edge.evidence.map((ref, i) => (
              <SourceRef key={i} source={ref} />
            ))}
          </Section>
          {remove && (
            <button className="text-button" onClick={remove}>
              Remove relationship
            </button>
          )}
        </div>
      ) : node ? (
        <>
          <div className="entity-header">
            <div className="entity-heading">
              <div className={`entity-icon tone-${tone(node)}`}>
                <Icon size={21} />
              </div>
              <div>
                <div className="entity-kind">
                  {labels[node.type] ?? node.type}
                </div>
                <h2>{node.name}</h2>
              </div>
            </div>
            <div className="entity-actions">
              <span
                className={`status-pill ${node.status === "proposed" ? "proposed" : ""}`}
              >
                <i />
                {node.status === "declared" ? "Source-backed" : node.status}
              </span>
              <button
                title="Pin component"
                aria-label={pinned ? "Unpin component" : "Pin component"}
                className={`icon-button ${pinned ? "is-active" : ""}`}
                onClick={pin}
              >
                <Pin size={14} />
              </button>
              <button
                title="Focus dependencies"
                aria-label="Focus dependencies"
                className="icon-button"
                onClick={focus}
              >
                <Crosshair size={14} />
              </button>
            </div>
          </div>
          <div
            className="inspect-tabs"
            role="tablist"
            aria-label="Inspector tabs"
          >
            {["Overview", "Relations", "Source"].map((item) => (
              <button
                key={item}
                role="tab"
                aria-selected={tab === item}
                className={tab === item ? "active" : ""}
                onClick={() => setTab(item)}
              >
                {item}
              </button>
            ))}
          </div>
          <div className="inspector-body">
            {tab === "Overview" && (
              <>
                <Section title="Responsibilities" open>
                  <p>{content[node.id] || node.description || node.name}</p>
                </Section>
                <Section title="Source references" open>
                  {node.sources.length ? (
                    node.sources.map((ref, i) => (
                      <SourceRef key={i} source={ref} />
                    ))
                  ) : (
                    <p>Local workspace item.</p>
                  )}
                </Section>
                <Section title="Architecture metadata" open>
                  <dl className="inspect-meta">
                    <dt>Layer</dt>
                    <dd>{node.layer}</dd>
                    <dt>Extraction</dt>
                    <dd>{node.method}</dd>
                    <dt>Confidence</dt>
                    <dd>
                      {node.confidence
                        ? `${Math.round(node.confidence * 100)}%`
                        : "Manual"}
                    </dd>
                    <dt>Dependencies</dt>
                    <dd>{from.length} outgoing</dd>
                    <dt>Dependents</dt>
                    <dd>{to.length} incoming</dd>
                  </dl>
                </Section>
                {node.type === "endpoint" && (
                  <>
                    <Section title="Request and response" open>
                      <p>
                        {node.metadata.method} {node.metadata.path}
                      </p>
                      <dl className="inspect-meta">
                        <dt>Status codes</dt>
                        <dd>
                          {Object.keys(node.metadata.responses ?? {}).join(
                            ", ",
                          ) || "Undeclared"}
                        </dd>
                        <dt>Security</dt>
                        <dd>
                          {node.metadata.security
                            ?.flatMap(Object.keys)
                            .join(", ") || "No OpenAPI declaration"}
                        </dd>
                        <dt>Access hints</dt>
                        <dd>
                          {node.metadata.accessHints?.join(", ") ||
                            "See controller and policy"}
                        </dd>
                      </dl>
                      {node.metadata.controller &&
                        nodeLink(node.metadata.controller)}
                      <pre>
                        {format({
                          parameters: node.metadata.parameters,
                          request: node.metadata.requestBody,
                          responses: node.metadata.responses,
                        })}
                      </pre>
                    </Section>
                    <Section title="Frontend consumers">
                      {links(
                        to.filter((link) => link.type === "HTTP request"),
                        "input",
                      )}
                    </Section>
                    <Section title="Request middleware">
                      {links(
                        to.filter((link) => link.type === "wraps request"),
                        "input",
                      )}
                    </Section>
                    {node.metadata.services?.length ? (
                      <Section title="Reachable backend functions">
                        {node.metadata.services.slice(0, 35).map(nodeLink)}
                      </Section>
                    ) : null}
                    {(() => {
                      const names = [
                        ...format([
                          node.metadata.requestBody,
                          node.metadata.responses,
                        ]).matchAll(/#\/components\/schemas\/([\w.-]+)/g),
                      ].map((match) => match[1]);
                      const schemas = Object.fromEntries(
                        [...new Set(names)].map((name) => [
                          name,
                          model.schemas[name],
                        ]),
                      );
                      return names.length ? (
                        <Section title="Referenced schemas">
                          <pre>{format(schemas)}</pre>
                        </Section>
                      ) : null;
                    })()}
                  </>
                )}
                {node.metadata.columns?.length ? (
                  <Section title="Columns and constraints" open>
                    {node.metadata.columns.map((field) => (
                      <div key={field.name} className="column-detail">
                        <strong>{field.name}</strong>
                        <small>
                          {field.type} ·{" "}
                          {field.nullable ? "nullable" : "not null"}
                          {field.primary ? " · PK" : ""}
                          {field.references.length ? " · FK" : ""}
                          {field.unique ? " · unique" : ""}
                        </small>
                        {field.default && <code>{field.default}</code>}
                        {field.references.length > 0 && (
                          <code>{field.references.join(", ")}</code>
                        )}
                      </div>
                    ))}
                    <pre>
                      {format({
                        primary: node.metadata.primary,
                        unique: node.metadata.unique,
                        indexes: node.metadata.indexes,
                      })}
                    </pre>
                  </Section>
                ) : null}
                {node.metadata.migrations?.length ? (
                  <Section title="Migration history" open>
                    {node.metadata.migrations.map((path) =>
                      nodeLink("file:" + path),
                    )}
                  </Section>
                ) : null}
                {node.metadata.preview && (
                  <Section title="Signature">
                    <pre>{node.metadata.preview}</pre>
                  </Section>
                )}
                {metadataEntries.length > 0 && (
                  <Section title="Additional declarations">
                    <pre>{format(Object.fromEntries(metadataEntries))}</pre>
                  </Section>
                )}
                <Section title={`Architecture findings · ${issues.length}`}>
                  {issues.length ? (
                    issues.map((item, i) => (
                      <p key={i}>
                        {item.kind} · {item.explanation}
                      </p>
                    ))
                  ) : (
                    <p>No findings linked to this component.</p>
                  )}
                </Section>
                {(edit || remove) && (
                  <div className="inspect-edit">
                    {edit && <button onClick={edit}>Edit component</button>}
                    {remove && (
                      <button onClick={remove}>Remove component</button>
                    )}
                  </div>
                )}
              </>
            )}
            {tab === "Relations" && (
              <>
                <Section title={`Outgoing · ${from.length}`} open>
                  {links(from, "output")}
                </Section>
                <Section title={`Incoming · ${to.length}`} open>
                  {links(to, "input")}
                </Section>
                <Section title="Related API endpoints" open>
                  {endpointIds.size ? (
                    [...endpointIds].slice(0, 25).map(nodeLink)
                  ) : (
                    <p>No resolved API links.</p>
                  )}
                </Section>
                <Section title="Related database tables" open>
                  {tables.size ? (
                    [...tables].slice(0, 30).map(nodeLink)
                  ) : (
                    <p>No resolved table links.</p>
                  )}
                </Section>
                <Section title="Related tests">
                  {relevantTests.length ? (
                    relevantTests.slice(0, 25).map((item) => nodeLink(item.id))
                  ) : (
                    <p>No resolved test links.</p>
                  )}
                </Section>
              </>
            )}
            {tab === "Source" && (
              <>
                <Section title="Source references" open>
                  {node.sources.map((ref, i) => (
                    <SourceRef key={i} source={ref} />
                  ))}
                </Section>
                {source && rootPath.startsWith("/") && (
                  <a
                    className="editor-link"
                    href={`vscode://file${encodeURI(rootPath.replace(/\/$/, "") + "/" + source.path)}:${source.line}`}
                  >
                    <ExternalLink size={14} /> Open in VS Code
                  </a>
                )}
                {node.metadata.preview && (
                  <Section title="Redacted declaration preview" open>
                    <pre>{node.metadata.preview}</pre>
                  </Section>
                )}
                {node.metadata.parameters?.length && (
                  <Section title="Input parameters" open>
                    <pre>{format(node.metadata.parameters)}</pre>
                  </Section>
                )}
                {node.metadata.returns && (
                  <Section title="Output annotation" open>
                    <code>{node.metadata.returns}</code>
                  </Section>
                )}
                <div className="inspect-empty">
                  <ShieldCheck size={14} /> Source values and unrestricted file
                  contents are excluded.
                </div>
              </>
            )}
          </div>
        </>
      ) : (
        <div className="inspector-placeholder">
          <Crosshair size={28} />
          <h3>Inspect a component</h3>
          <p>Select a node or relationship on the canvas.</p>
          <button aria-label="Close inspector" onClick={close}>
            <X size={14} />
          </button>
        </div>
      )}
    </aside>
  );
}
