# Mock AI providers

The seeded workflow pins `mock-v1` for ASR, classification, extraction and summarization. It uses deterministic Persian fixtures and runs on CPU. The approved [Part 2 integration guide](part2-integration-guide.md) specifies the typed replacement seams and the source-coordinate requirements.

Upload a valid synthetic recording with the optional multipart `scenario` field. `single_logistics` is the default. The mock ASR chooses fixture text based on that field. The audio remains subject to normal validation and storage constraints. The predictions are generated fixtures.

| Scenarios | Expected mock behavior |
|---|---|
| `single_logistics`, `single_finance` | One supported complaint with approved source evidence |
| `multiple_complaints` | Separate logistics and finance issues |
| `multiple_departments` | One issue with logistics primary and sales supporting |
| `no_complaint` | Terminal job with no ticket |
| `low_confidence`, `unknown`, `insufficient_information`, `disagreement`, `resolved` | Human review |
| `invalid_evidence`, `mixed_validation` | Invalid evidence goes to review. A separate valid complaint can route |
| `transient_failure`, `slow_provider`, `permanent_failure` | Bounded retry and terminal-stage error paths |
| `duplicate_result` | Alternate summary text over the same mock routing facts |

The policy thresholds and fixture labels are illustrative. Provider artifacts retain original transcript references and version provenance. Reprocessing creates a new run and proposals, and reviewers can link the new candidate to a stable existing issue.
