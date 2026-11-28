# Application authorization

PostgreSQL holds application roles, department memberships, and ingest source grants. On every protected request, FastAPI checks the active identity and loads its current grants. The user identity projection returns the caller's own ID and scopes. User enrollment, listing, changes and detail require an active `super_admin`. Administrative writes recheck the actor after acquiring the advisory transaction lock. An expected version prevents overwriting a concurrent edit, and the application preserves at least one active administrator.

Support managers and super administrators can access full recordings and original transcripts. Each access is audited. Integration services can see registrations and processing status within their source grants. Auditors can read sanitized call metadata. ML engineers can retrieve prediction artifacts for synthetic transcripts.

Enrollment and permission changes append audit records with actor, action, resource and request correlation ID. Idempotent user enrollment is scoped to the administrator and requires a matching verified principal and permission command on replay.

A ticket is visible through a current primary or supporting assignment in an active department. The same scope applies to approved complaints and evidence excerpts. Complaint evidence is sliced by Unicode offsets from the recorded source segment. Department history responses expose action and state while manager responses also include actor, reason and assignment details. Full prediction maps require a support manager, super administrator or synthetic ML permission.

Primary department managers can assign an eligible local member and transition a ticket. Primary department employees can transition their assigned ticket. Supporting departments have read access. Privileged rejection and edits to routing or priority require a support manager or super administrator. Assignment and routing edits append history and clear an assignee when the new primary department makes the assignment ineligible.

An AI reviewer can see an open review and its scoped evidence while assigned. Managers can assign and resolve any review. Resolution, reassignment, membership changes and department deactivation affect subsequent requests.
