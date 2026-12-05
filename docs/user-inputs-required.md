# User inputs and open decisions

**Status** Reviewed input register. The revised plan was explicitly approved on November 27, 2026. Inspect the repository and environment before asking for new information. Use configurable synthetic development defaults. Supply credentials through approved local secret mechanisms.

| ID | Question / information | Needed for | Blocking Part 1? | Current development assumption / recommended action | Config or decision location |
|---|---|---|---|---|---|
| U01 | Actual department names, codes, responsibilities and overlaps | Routing taxonomy | No | Ten sample departments; replace with approved definitions | DB seed / admin / policy |
| U02 | Call center platform, recording API/webhooks, external IDs | Integration | No | Manual authenticated upload | Part 3 adapter |
| U03 | CRM platform, APIs, ticket ownership and external dedup | Integration | No | Persist mock tickets only | Part 3 adapter |
| U04 | Existing identity provider, realm/client and user-role lifecycle | Auth | No if dev realm allowed | Local development Keycloak; production mapping pending | OIDC settings / RBAC policy |
| U05 | Daily and peak call volume, concurrency and burst pattern | Capacity | No | Synthetic small bursts, configurable limits | Deployment/worker config |
| U06 | Typical and maximum audio duration/size and formats | Upload and model capacity | No | Choose bounded dev defaults; verify supported formats | MAX_AUDIO_* / formats |
| U07 | Single/dual channel recordings, speaker metadata and languages | ASR/diarization | No | Persian synthetic fixtures, speaker role may be unknown | Part 2 adapter |
| U08 | Servers, OS, GPU models/VRAM, RAM/disk, budget | Runtime and scaling | Docker access is required from M2 | CPU-only isolated runner or VM for Part 1. GPU resources and production capacity are future inputs. | Compose/Part 2 infrastructure |
| U09 | On-premise/cloud, domains, TLS, network and firewall requirements | Production | No | Private local Compose; not production-ready | Deployment settings |
| U10 | Production credentials and secret manager | Production | No | Development-only secrets; supply securely outside chat | Environment / secret manager |
| U11 | Recording consent, legal jurisdiction, retention, deletion and privacy rules | Data governance | No for synthetic development | No automatic deletion of customer data | Approved retention policy |
| U12 | SLA latency, availability, RPO/RTO, backup targets | Production reliability | No | No invented SLA; measure mock latency and document | Operational requirements |
| U13 | Primary/supporting routing rules, resolved complaints, urgency/escalation | Routing | No | Conservative illustrative mock policy only | Versioned policy |
| U14 | Reviewers, access boundaries and correction process | Human review | No | Support managers assign open reviews. Assigned reviewers get scoped evidence, with full audio/transcript requiring a separate grant. | RBAC / review policy |
| U15 | Confidence thresholds and cost of misrouting | Model calibration | No | Explicit uncalibrated fixture thresholds | Part 2 evaluation / policy |
| U16 | Authorized Docker and Compose environment | Real integration, resilience and E2E verification | Yes from M2; M1 can proceed after plan approval | Existing Docker group membership is available via `sg docker -c ...`. Docker 29.6.0 and standalone Compose 2.22.0 were observed. Live Compose qualification uses a separate test project. Keep all mandatory live gates unverified until run. | [Revised plan](implementation-plan.md#1-outcome-boundaries-and-approval) |
| U17 | Labeled calls and evaluation dataset authorization | AI evaluation | No | Synthetic fixtures only in Part 1 | Part 2 evaluation |
| U18 | Reprocessing versus existing issue dedup/merge business policy | Ticket lifecycle | No | One ticket per stable call issue, with reprocessed candidates reviewed and linked explicitly. A support manager can record a distinct issue with a reason. Real semantic equivalence and merge policy remain open. | Routing/reprocessing ADR |
| U19 | Data sharing: department evidence vs full recordings, sensitive info masking | Authorization | No | Default least privilege; deny full-call access to ordinary department users | RBAC / privacy policy |
| U20 | S3-compatible storage replacement and qualification | M2 storage and downstream gates | Live gate required. No further provider decision unless it fails. | The user conditionally authorized SeaweedFS in place of MinIO and ruled out the unmaintained Community pin and proprietary licensing. Qualify SeaweedFS 4.55 with the complete live suite. If the gate remains unmet, evaluate Garage then Ceph RGW before requesting a replacement decision. | [Storage ADR](architecture-decisions.md#adr-004--private-s3-storage-on-seaweedfs) |
| U21 | Explicit approval of the saved revised Part 1 plan | Application implementation | Yes before M1 | Resolved. The user explicitly authorized implementation of revision `32a8266` on November 27, 2026. | [Revised plan](implementation-plan.md) |
| U22 | Remote repository and CI runner access | Observing remote CI | No for local work. Required for remote CI evidence. | Deliver a pinned workflow and run equivalent gates on the authorized Docker runner. Record remote execution as unobserved until available. | M14 and final verification |
| U23 | Retention and deletion review for full customer transcripts processed by GapGPT | Operational summarization | User confirmed | On December 5, 2026 the user confirmed company export authorization and retention review, removed the cumulative request budget cap, and directed implementation. No new local retention period was supplied. | [Operational summary plan](part3a/implementation-plan.md#approved-gapgpt-summaries-for-all-uploads) |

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
