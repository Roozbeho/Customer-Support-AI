# 01 — Product scope and acceptance

## Objective and baseline

Deliver a usable Persian customer support web application for the existing modular backend, not a replacement backend. Part 1 provided infrastructure, auth and asynchronous processing; Part 2 integrated Taraneh ASR, Mizan CUDA INT4 NF4 and GapGPT Qwen extraction/summary with complaint-level alignment and human review. Verify actual final code and evidence before planning. Preserve original ASR transcript and model outputs, existing durable processing, review policy, ticket idempotency, privacy and permissions. Do not add diarization or speaker labels, change model/provider, tune routing thresholds, train models, or rewrite orchestration. The backend decides processing and routing; UI observes and invokes authorized domain commands.

## P0: required for Part 3A

1. Application shell: Persian RTL, navigation, responsive desktop/tablet/mobile layouts, coherent components, accessible keyboard and focus, consistent errors and empty/loading states.
2. Keycloak login/logout/session and authorized routing/navigation; existing backend permission enforcement including object/department-level access.
3. Overview dashboard: actual accessible KPI counts and basic trends/department/status breakdowns; date/department filters where applicable. Role-aware home page.
4. Calls: searchable/filterable/sortable paginated list, permitted metadata, single audio upload with progress and safe duplicate handling, processing status and errors/retry where backend permits.
5. Call detail: secure audio playback, timestamped transcript, evidence navigation/highlighting, complaint summaries, predictions and provenance, review and ticket links, processing history. Never expose unrelated sensitive call content to a department user.
6. Complaints list/detail: multiple/zero complaints per call, original vs reviewed values, evidence, status, related ticket.
7. Human review queue/detail: approve, reject/correct only supported/approved actions, version/concurrency protection, explicit reason, audit history, no duplicate ticket creation. Preserve original AI values. If backend cannot support a needed minimal review action, propose a bounded change with tests and approval.
8. Ticket list/detail: allowed lifecycle, assignment, reassignment, department transfer, priority, internal/resolution notes and history insofar as existing contract permits or explicitly approved essential additions; server validates all transitions and access. Department work queue and basic scoped statistics.
9. Admin: role-limited management/read-only views for departments, permitted user/role metadata, policy information and audit records using existing endpoints. No generic CRUD over secrets, runtime config, Keycloak admin credentials or unapproved policy edits. Any essential missing admin functionality requires planned limited APIs; external identity administration can link to authorized Keycloak admin workflow instead of duplicating it.
10. Basic business analytics: real accessible counts, status and time trends with clear denominators/date ranges; no fabricated data or advanced ML accuracy dashboards.
11. Local deployment/docs, real API integration, offline/fixture test suite, role/authorization negatives, browser E2E and visual inspection; preserve existing Part 1/2 acceptance.

## P1 / optional after P0

Dark mode, batch upload, global search, customer history (only if actual customer records available), richer charts, read-only in-app notification list if existing API, CSV export with access control, waveform enhancements, kanban. Do not implement new notification engine, SLA schedules, external CRM, live telephony, full admin IAM or advanced analytics just to fill UI. Document unsupported features and planned Part 3B/3C handoff. Optional work must not block core acceptance or expand scope silently. No fake UI buttons, placeholder metric cards, dead navigation or demo-only pages in production. If a P0 requirement is unsupported by existing API, implement minimal approved supporting changes or flag it as an explicit acceptance blocker; never silently reclassify it.

## Out of scope

Part 3B: full notifications, SLA policy/escalation, new feedback data platform beyond preserving current corrections, CRM/ERP/call-center integrations. Part 3C: centralized logging/tracing stack, backup/DR rollout, scale/load qualification, production cluster, monitoring deployment. Retain existing infrastructure and add only required local frontend integration and security. No new vector DB, Kafka, Kubernetes, diarization, live audio stream, model fine-tuning, mobile app, or tenant architecture redesign.

## Acceptance matrix (all mandatory unless explicitly revised by user)

| Gate | Evidence |
|---|---|
| A01 | Verified Part 2 baseline and actual API/role/status map; reviewed approved plan; existing work preserved. |
| A02 | Reproducible locked frontend dependencies/build, local deployment, no prohibited download, documented environment and routes. |
| A03 | Real Keycloak login/logout/session renewal and route guards, role-aware navigation, no token/secret leakage; actual authorization negatives. |
| A04 | Real dashboard data and filters, server-side pagination, accessible loading/empty/error states, correct scopes and count definitions. |
| A05 | Valid audio upload to existing API/storage, progress, validation, duplicate prevention, correct job status and controlled polling. |
| A06 | Real stored audio and transcript retrieval, seekable authorized playback, evidence links/timestamps, multi/zero complaint cases and provenance; no fabricated speaker info. |
| A07 | Correct Mizan and extraction display: raw scores not uncalibrated probability, original evidence and human changes preserved, missing/failed results handled. |
| A08 | Review queue and actual supported review mutations; concurrency/idempotency and authorization, expected persisted ticket outcome. |
| A09 | Scoped ticket/department workflows, allowed state transitions, assignment and history; unauthorized access blocked by API. |
| A10 | Scoped admin and basic analytics; actual read/write capabilities match approved contract; no sensitive exposure. |
| A11 | Visual browser evidence on desktop and narrow viewport, RTL, keyboard, accessibility and robust forms; no placeholder/dead controls in required flows. |
| A12 | Frontend unit/component/API contract/browser E2E with actual local backend/Keycloak/mock AI and required infrastructure; negative cases; all applicable Part 1+2+3A offline regression and global quality/coverage gates. |
| A13 | No unauthorized paid calls/model downloads; reuse still-valid real AI evidence or mark invalidated gate and request authorization. Security/PII controls verified. |
| A14 | Independent review, fixes, exact final candidate evidence, docs, known limitations, Part 3B handoff, user acceptance before final tag. |

Acceptance is not production certification. Report pending/blocked gates honestly; never equate a UI screenshot or mocked network route with integrated success. User may explicitly revise scope/acceptance; record exact revision and rationale, not unilateral weakening.
