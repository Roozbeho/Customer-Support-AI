# Mock processing pipeline

A test or development job pins the mock provider versions and department policy when it is registered. The worker first verifies the immutable audio object. The ASR projection stores the original transcript and original-audio segment timestamps. A separate Persian normalization column supports derived text without editing the source.

```mermaid
flowchart LR
    A[Verify original audio] --> B[Persist original transcript and segments]
    B --> C[Independent classification with pinned policy]
    B --> D[Independent extraction from original transcript]
    D --> E[Summary of extracted evidence]
    D --> F[Skip summary for empty extraction]
    C --> G[Durable join]
    E --> G
    F --> G
    G --> H[Aggregation, alignment and validation]
```

The classify and extract tasks read the same immutable transcript artifact. Summarization validates its extraction IDs and original segment spans. Routing reads the decision, extraction, and original transcript. It uses original fixture evidence and separate policy-specific scores. The summary text is available for authorized presentation.

The job row serializes scheduling and stage outcomes. The routing task is eligible when both branches and any required summary have durably succeeded. A failed required branch keeps successful independent artifacts and blocks the join. Pending older validation-only runs are advanced by the watchdog using the same guarded scheduling function. Artifact and processed-event inserts commit with the stage outcome.

Routing effects commit with the fenced stage outcome. The first eligible synthetic complaint is keyed by its call and original segment ordinals and evidence offsets. PostgreSQL enforces one ticket per issue. Every later run makes fresh candidates and reviews, even when the extracted content matches. Closing a review appends a revision and preserves the prediction and proposal artifacts. A link keeps the existing ticket and assignments. Creating a ticket stores a synthetic notification intent in PostgreSQL.

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> ASSIGNED
    ASSIGNED --> OPEN: Unassign
    ASSIGNED --> IN_PROGRESS
    IN_PROGRESS --> WAITING_FOR_CUSTOMER
    WAITING_FOR_CUSTOMER --> IN_PROGRESS
    IN_PROGRESS --> RESOLVED
    WAITING_FOR_CUSTOMER --> RESOLVED
    RESOLVED --> IN_PROGRESS: Reopen
    RESOLVED --> CLOSED
    OPEN --> REJECTED
    ASSIGNED --> REJECTED
    CLOSED --> [*]
    REJECTED --> [*]
```
