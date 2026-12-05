# Architecture Studio

A localhost workbench for exploring and redesigning the Customer Support AI architecture. It indexes the Git checkout, including tracked edits and nonignored source additions, and keeps diagrams synchronized while you work.

## Start the studio

Use Node.js 26.7.0 and npm 11.19.0, as pinned by the existing frontend environment, and the repository's Python 3.12 virtual environment with its FastAPI and SQLAlchemy dependencies installed. No containers, GPU, external AI calls, database connections, or paid React Flow features are required. Follow the repository's acquisition policy when installing missing prerequisites. The initial studio npm lockfile closure for Linux x64 was estimated at less than 145.1 MB using the sum of registry unpacked sizes for missing platform-compatible packages. Reuse an existing Chromium installation for browser verification.

From the repository root:

```bash
npm --prefix tools/architecture-studio ci --no-audit --no-fund
npm --prefix tools/architecture-studio run architecture:dev
```

Open [the local studio](http://127.0.0.1:4174). Vite binds to loopback. Keep the service local because the graph describes internal code structure. The development command starts both the extractor and the file watcher. Press Ctrl+C to stop them. Running the command again reports the URL of the existing instance. If another application owns the port, use `npm --prefix tools/architecture-studio run architecture:dev -- --port 4175`.

| Command from the repository root                                    | Purpose                                                                                               |
| ------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `npm --prefix tools/architecture-studio run architecture:generate`  | Generate a snapshot if the source fingerprint changed. Add `-- --force` to revalidate and rewrite it. |
| `npm --prefix tools/architecture-studio run architecture:watch`     | Poll eligible file hashes and regenerate on additions, edits, deletions, or a new Git HEAD.           |
| `npm --prefix tools/architecture-studio run architecture:validate`  | Verify freshness, IDs, hierarchy, edge endpoints, foreign-key handles, and source ranges.             |
| `npm --prefix tools/architecture-studio run architecture:diff`      | Compare the two latest distinct snapshots. Pass `-- OLD NEW` to compare JSON paths or snapshot IDs.   |
| `npm --prefix tools/architecture-studio run architecture:build`     | Generate, type-check, and build the studio to `dist/`.                                                |
| `npm --prefix tools/architecture-studio run architecture:benchmark` | Measure cold and warm extraction, search-index construction, and mean query time on this checkout.    |
| `npm --prefix tools/architecture-studio test`                       | Run extractor, graph, comparison, and isolated watcher tests.                                         |
| `npm --prefix tools/architecture-studio run test:browser`           | Run Chromium interaction tests. Use `STUDIO_CHROMIUM=/absolute/path/to/chrome` if needed.             |

`ARCHITECTURE_PYTHON` can select an existing compatible virtual environment. The build contains the captured snapshots and can be served with the pinned Vite preview on loopback. The development server is needed for document extraction and live refresh. `ARCHITECTURE_REPOSITORY` and `ARCHITECTURE_ARTIFACTS` support an isolated checkout with the same project structure, as exercised by the watcher test.

## Explore the repository

- **System overview** provides context, container, component, and code scopes. Double-click nodes to enter their scope and use the breadcrumb to go back.
- **Backend, Frontend, and API** show file imports, classes and functions, React routes and component relationships, resolved HTTP consumers, and FastAPI contracts. Double-click an API operation to display its controller, callers, middleware, downstream dependencies, and declared responses. Access filters use statically resolved role hints.
- **Database** renders SQLAlchemy's PostgreSQL schema as an ERD. Foreign-key edges connect to column handles. Expand a table for its fields, or select it to inspect keys, indexes, defaults, constraints, incoming relationships, and the creating Alembic revisions.
- **Workflows** opens evidence-backed code paths for call registration, outbox publishing, worker execution, routing, human review, ticket commands, reprocessing, recordings, identity, and inference. Step through source-derived decisions, failure branches, and operations.
- **Dependencies** traces incoming and outgoing dependencies by depth. Select an origin, then use **Find path** to locate a target. Large scopes are bounded. Search and drill-down provide access to entities outside the current canvas.
- **Security and Infrastructure** surface OIDC clients, role hints, middleware, Compose services and overlays, networks, Nginx routing, Docker build stages, and CI jobs. Configuration entries describe the checkout's declared topology.
- **Findings**, **Validation**, **Unresolved**, and **Extraction log** show source-backed observations, heuristic confidence, integrity status, unresolved relationships, extraction timing and Git revision.

Select a node or edge to inspect evidence. The Source tab shows a redacted declaration preview and can open VS Code after you enter the repository's absolute path in **Workspace actions**. The app copies repository-relative references for use in other editors. It serves no unrestricted file-preview API.

## Edit, compare, and export

**Actual** mode allows layout, pins, collapse state, notes and saved views. **Proposed** mode overlays a separate branch where you can add or remove components, draw connections, design table columns and foreign-key connections, and export a reviewable implementation plan. Fork a proposal to explore alternatives. Neither editing mode writes to application source.

Drag cards to adjust positions. Shift-drag to select several cards, then group selected local items with **Workspace actions**. Right-click a card for scope, pin, and dependency options. Use the layout menu to arrange horizontally or vertically, snap to a grid, and toggle labels or minimap. Save a view to preserve positions with its scope. Local workspace data persists in the browser independently of generated JSON. Export important saved views and proposals before clearing browser data or moving to a different origin.

- **Ctrl/⌘ K** opens search and view commands. **F** fits the canvas.
- **Ctrl/⌘ Z** undoes a workspace edit. **Ctrl/⌘ Shift Z** or **Ctrl/⌘ Y** redoes it.
- **Ctrl/⌘ C** and **Ctrl/⌘ V** copy and paste selected local annotations.
- **History** compares a retained source snapshot with the latest extraction and colors added, removed and modified items.
- **Export** downloads JSON, Markdown, Mermaid, GraphML, DBML and SVG for the current diagram or model. PNG exports the current diagram. DBML uses the selected tables and foreign keys. Use the Markdown export as an editable architecture reference.
- **Workspace actions** imports proposal and saved-view JSON and exports the current proposal, the latest saved view, and the proposed implementation plan.

## How facts are built and stored

| Input                | Extraction                                                                                                                                                                                           |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Python               | Python AST for definitions, signatures, decorators, import aliases, call sites, inheritance and branch structure. FastAPI's application factory provides OpenAPI without starting the app lifecycle. |
| React and TypeScript | TypeScript AST for modules, lazy imports, JSX, access guards, components and statically resolvable fetch paths and methods.                                                                          |
| PostgreSQL           | Declarations compiled from SQLAlchemy metadata using the PostgreSQL dialect. Alembic table groups establish creation provenance and foreign keys map to individual columns.                          |
| Deployment           | Parsed Compose and GitHub Actions YAML, selected Dockerfile and Nginx directives, OIDC realm client metadata, and direct client construction points in code.                                         |

`public/architecture.json` is the current schema-versioned model. `public/history/` retains up to 12 distinct snapshots per checkout. They are generated locally and ignored by Git. `.cache/index.json` keeps file fingerprints and AST results so unchanged files need no reparse. Layouts, annotations and proposed branches are stored separately by Zustand. Keys derive from repository-relative paths, qualified symbols, HTTP method and path, table name, or declared deployment name.

The metadata process imports trusted project declarations with a reduced environment, ignores dotenv files, and never enters the API lifespan or executes migrations. Run it against a checkout whose Python code you trust. Extraction excludes generated frontend declarations, dependencies, artifacts, and secret files. The model omits raw environment values, request examples, unrestricted source excerpts and deployment credentials. Source-backed declarations and inferred relationships have separate status and confidence fields.

## Coverage boundaries

- Static analysis cannot verify runtime traffic, dynamic Python dispatch, every TypeScript path construction, authorization outcomes, or the effective configuration of a deployed environment. The unresolved panel lists detected gaps, and names or nonliteral values may be absent from inferred relationships.
- The schema describes checked-in SQLAlchemy declarations and their creation revisions. Future migration-only DDL needs a matching schema extractor update. The ERD does not query database instances, and programmatic SQL through dynamic indirection is only partially resolved.
- Workflows represent source control flow and resolved calls. They do not execute or replay customer requests. Health findings flag review candidates, not measured performance or confirmed vulnerabilities. Static test links do not prove coverage.
- Diagram grouping is scope-based. The canvas caps a projection at 130 nodes and provides simplified labels at low zoom. Complete model exports can be large. Raster exports scale to a maximum dimension of 4096 pixels.
- Local editing has browser-level persistence. JSON transfers proposals and saved views between workspaces. Applying a proposal to source code remains a separate implementation task.

See [implementation and verification](IMPLEMENTATION.md) for the repository survey and recorded results.
