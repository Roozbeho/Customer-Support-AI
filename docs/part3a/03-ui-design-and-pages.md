# 03 — UI design, page requirements and browser quality

## Design direction

Build a bespoke, calm, professional enterprise interface for Persian support staff. Use Ant Design components and custom design tokens, not a downloaded full admin template. RTL root (`lang=fa`, `dir=rtl`, Ant Design locale/direction), right sidebar, compact header, content area, breadcrumb and contextual page actions. Prefer restrained neutral palette with clear accent and semantic status colors (not color alone), legible Persian font using existing local/system font or an approved locally bundled licensed font, consistent spacing (4/8px rhythm), readable headings, predictable tables, visible focus, generous click targets. No external font CDN or tracking. Avoid generic marketing landing page, excessive gradients, large decorative cards, emoji-only icons, dense unstructured dumps or placeholder text. Theme should support light mode as P0; dark optional after core. All user-visible operational labels in Persian; English tech IDs/paths in isolated LTR spans (`bdi`, appropriate dir). Persian numerals when appropriate; IDs, phone numbers, technical times remain unambiguous. Localize errors and date labels; choose calendar/timezone explicitly. Design keyboard interactions and dialog focus management. WCAG 2.2 AA as target; automated a11y plus manual keyboard/contrast checks, no blanket compliance claims.

## Responsive layout

Desktop-first around 1440x900, laptop 1280x800, tablet 768x1024, narrow 390x844. Sidebar collapses/drawer, tables horizontally scroll within container or compact cards, sticky controls must not cover data, dialogs fit viewport, detail split panels stack, chart legends/labels fit. No overall horizontal page overflow except purposeful contained tables. Use real UI states and consistent loading skeletons, empty states with useful actions, retry buttons, visible permission/error states, confirmation dialogs for consequential changes. Keyboard accessible audio/filters/table actions; status not solely color. Respect reduced motion.

## Route/page inventory (names illustrative)

| Page | Primary content and interactions |
|---|---|
| `/` dashboard | KPIs (calls, active/failed/processed, complaints, open/resolved tickets, pending reviews), trends and distribution from actual authorized data, date range and department filter, actionable links with matching filters. Role-aware landing view. |
| `/calls` | Server-side list/pagination, search permitted fields, date/state/source/department filters as supported, clear loading/error/empty, row actions, stable sort and URL query when useful. Mask PII by permission. |
| `/calls/new` | Single-file upload, drag/drop + keyboard picker, metadata fields mapped to actual API, local audio preview, size/format check matching server policy, progress bytes, cancel if transport supports it, duplicate-safe submit, success link, no fake completion. Batch optional only with existing capability. |
| `/calls/:id` | Header metadata, processing timeline, secure audio, transcript/evidence, complaint list, AI predictions, review/ticket links, audit/history where permitted. See 04. |
| `/complaints` and detail | Search/filter/pagination, title/summary/evidence/department/priority/status as actual data, multiple complaints per call, zero-complaint state, original vs human revisions, related ticket. |
| `/reviews` and detail | Assigned or authorized review queue, reasons/age/status, context side-by-side, allowed approval/correction/rejection actions, evidence and audit, confirmation, conflict handling and invalidation. |
| `/tickets` and detail | Scoped queue, status/priority/department/assignee filters, assignment, supported state transitions/notes/resolution, history, links, concurrency-safe mutations. |
| `/department` | Own authorized workload/assigned and unassigned tickets, status statistics and drill-down, manager controls only if permitted. No cross-department data. |
| `/admin` | Permission-gated departments, user/role metadata and policy/audit views using real supported APIs; only authorized supported mutations. Link identity administration to approved Keycloak workflow if appropriate. No raw secrets. |
| `/analytics` | Basic real aggregate trends, distribution and counts, resolution/processing time only if backend has valid timestamps; filters and definitions. No misleading confidence/accuracy. |
| `/profile`, forbidden, not-found | Safe profile, logout, accessible forbidden/not-found and recovery. No sensitive details in errors. |

Route names are proposed; document actual route/API mapping before implementing. Admin may be modular tabs rather than duplicate pages. Customer history, dark mode, kanban, notifications and export are optional with actual contracts. Do not show unavailable functions as active buttons. Use real navigation and route reload. Page title and breadcrumb localized. No mock dashboard values in integrated runtime.

## Dashboard semantics

Distinguish calls from complaints and tickets. Counts based on authoritative status and permitted date range/scope, not page length. Define date basis per metric (created/resolved/received). Rate denominator documented and zero/unknown displayed as unavailable rather than arbitrary zero. Use integer counts, sensible duration units, clear empty charts, accessible table/text alternative. No model confidence-as-accuracy; reviewed-only correction rate has explicit denominator and selection-bias caveat. Use server aggregation; no fetching every record to calculate dashboard. If data not recorded, omit optional metric with explanation. P0 baseline counts/trends require real aggregation or an approved narrow supporting API.

## Visual verification

Run local integrated app with synthetic test records and real auth. Use Playwright browser to capture key views at desktop and narrow sizes (dashboard, calls, detail with evidence, review, ticket; role/empty/error states as useful), inspect rendered screenshots and DOM; fix actual overflow, RTL alignment, clipping, focus, contrast and usability issues. Use browser console/network inspection; no ignored unexpected errors. Screenshots are sanitized synthetic-data artifacts stored locally/ignored by default; link paths in verification report. Browser screenshots are evidence, not visual generation substitutes. If browsers cannot run, report blocked gate and exact install commands per 200MB rule. No claim of visually verified design without actual inspection.
