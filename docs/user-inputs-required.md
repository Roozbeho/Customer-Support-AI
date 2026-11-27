# User inputs and open decisions

**Status:** Initial register. No answers are assumed to be supplied except those in the master specification. Planner: inspect repository first, ask only genuine blocking questions, add or update items. Use safe, configurable development defaults for non-blocking unknowns. Production secrets are provided via approved local secret mechanisms, not chat or Git.

| ID | Question / information | Needed for | Blocking Part 1? | Current development assumption / recommended action | Config or decision location |
|---|---|---|---|---|---|
| U01 | Actual department names, codes, responsibilities and overlaps | Routing taxonomy | No | Ten sample departments; replace with approved definitions | DB seed / admin / policy |
| U02 | Call center platform, recording API/webhooks, external IDs | Integration | No | Manual authenticated upload | Part 3 adapter |
| U03 | CRM platform, APIs, ticket ownership and external dedup | Integration | No | Persist mock tickets only | Part 3 adapter |
| U04 | Existing identity provider, realm/client and user-role lifecycle | Auth | No if dev realm allowed | Local development Keycloak; production mapping pending | OIDC settings / RBAC policy |
| U05 | Daily and peak call volume, concurrency and burst pattern | Capacity | No | Synthetic small bursts, configurable limits | Deployment/worker config |
| U06 | Typical and maximum audio duration/size and formats | Upload and model capacity | No | Choose bounded dev defaults; verify supported formats | MAX_AUDIO_* / formats |
| U07 | Single/dual channel recordings, speaker metadata and languages | ASR/diarization | No | Persian synthetic fixtures, speaker role may be unknown | Part 2 adapter |
| U08 | Servers, OS, GPU models/VRAM, RAM/disk, budget | Runtime and scaling | No unless no local execution environment | CPU-only Part 1; inspect local resources | Compose/Part 2 infrastructure |
| U09 | On-premise/cloud, domains, TLS, network and firewall requirements | Production | No | Private local Compose; not production-ready | Deployment settings |
| U10 | Production credentials and secret manager | Production | No | Development-only secrets; supply securely outside chat | Environment / secret manager |
| U11 | Recording consent, legal jurisdiction, retention, deletion and privacy rules | Data governance | No for synthetic development | No automatic deletion of customer data | Approved retention policy |
| U12 | SLA latency, availability, RPO/RTO, backup targets | Production reliability | No | No invented SLA; measure mock latency and document | Operational requirements |
| U13 | Primary/supporting routing rules, resolved complaints, urgency/escalation | Routing | No | Conservative illustrative mock policy only | Versioned policy |
| U14 | Reviewers, access boundaries and correction process | Human review | No | Example role matrix and review flow | RBAC / review policy |
| U15 | Confidence thresholds and cost of misrouting | Model calibration | No | Explicit uncalibrated fixture thresholds | Part 2 evaluation / policy |
| U16 | Existing project files, execution permissions, Docker availability and network restrictions | Implementation/testing | Inspect first; may block particular tests | Preserve work; ask only if access genuinely unavailable | Environment report |
| U17 | Labeled calls and evaluation dataset authorization | AI evaluation | No | Synthetic fixtures only in Part 1 | Part 2 evaluation |
| U18 | Reprocessing vs existing ticket dedup/merge business policy | Ticket lifecycle | No | Keep versioned results and review new routing before duplicating active real tickets | Routing/reprocessing ADR |
| U19 | Data sharing: department evidence vs full recordings, sensitive info masking | Authorization | No | Default least privilege; deny full-call access to ordinary department users | RBAC / privacy policy |
| U20 | Object storage distribution/license constraints and existing S3 provider | Infrastructure | Inspect first | MinIO as specified; ask before incompatible replacement | Storage ADR |

## Additional questions template

```text
Question ID:
Question:
Required for / affected components:
Blocking or non-blocking:
Why this matters:
Current development assumption:
Available options:
Recommended answer:
Configuration location:
User answer / approval:
Status: Open / Answered / Deferred
```

Do not invent real policies, ask for real passwords in chat, or block unrelated milestones. For a blocking question explain the concrete reason and continue all independent work. Before production, require explicit answers to production-critical items and verified security/operational controls.
