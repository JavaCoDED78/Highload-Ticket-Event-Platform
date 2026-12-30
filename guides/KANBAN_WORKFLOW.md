# Kanban Workflow and State Model

## 1. Operating model

This is an **Orchestrator-led, assignment-based Kanban system**.

- The Orchestrator is the only agent that reads the sprint plan to select the next top-level task.
- The Orchestrator decomposes the selected item and assigns named workers.
- Workers execute only explicitly assigned child tasks.
- The board records progress and evidence; it does not provide a self-service queue.
- Exactly one top-level sprint-plan item is active by default.

## 2. End-to-end flow

```mermaid
flowchart TD
    A[docs1/plan/sprints_v2_14.md] --> B[Orchestrator selects next incomplete item]
    B --> C[Parent card: Selected]
    C --> D[Analysis and decomposition]
    D --> E{Design or approval needed?}
    E -- Yes --> F[Assign Architect / required specialist]
    F --> G[Freeze approved design and contracts]
    G --> H[Create bounded child assignments]
    E -- No --> H
    H --> I[Orchestrator assigns named primary owner]
    I --> J[Assigned worker implements]
    J --> K[Agent handoff with evidence]
    K --> L[Orchestrator validates and integrates]
    L --> M[Independent QA]
    M --> N{QA passed?}
    N -- No --> O[Orchestrator creates correction assignment]
    O --> I
    N -- Yes --> P[Independent code review]
    P --> Q{Review approved?}
    Q -- No --> O
    Q -- Yes --> R[Acceptance and human gates]
    R --> S{Parent DoD met?}
    S -- No --> O
    S -- Yes --> T[Done and update source plan marker]
    T --> U[Orchestrator selects next plan item]
    J --> V[BLOCKED overlay]
    V --> W[Orchestrator resolves / requests owner decision]
    W --> I
```

## 3. Parent item lifecycle

`SELECTED → ANALYSIS_AND_DECOMPOSITION → ACTIVE_EXECUTION → INTEGRATION → QA_VERIFICATION → CODE_REVIEW → ACCEPTANCE → DONE`

`BLOCKED` may overlay any non-terminal state. A parent is not complete merely because all implementation child cards are handed off. QA, review, integration, required approvals and source-plan update must be complete.

## 4. Child assignment lifecycle

`READY_FOR_ASSIGNMENT → ASSIGNED → IN_PROGRESS → AGENT_HANDOFF → ACCEPTED`

A correction loop may return a child assignment to `ASSIGNED` or create a new correction child under the same parent. Keep the original findings and rework history. `BLOCKED` overlays the current state.

## 5. Orchestrator checkpoints

Before selecting: inspect current parent state, previous completion marker and repository branch/commit.

Before dispatch: inspect code, specification and ADRs; define scope, paths, dependencies, contracts, expected output and tests.

At handoff: verify changed paths, diff summary, actual command outputs, test failures, assumptions and outstanding risks.

Before QA/review: ensure code is integrated and the verification baseline is clear.

Before Done: ensure child tasks are closed, evidence is linked, critical findings are resolved, required human approvals exist and the source plan marker can be updated.

## 6. Exception handling

- **Blocked prerequisite:** keep the same parent active; continue only independent child work within it.
- **Plan defect/ambiguity:** stop dispatch, record the ambiguity and ask the project owner; do not invent acceptance criteria.
- **Architecture conflict:** stop the affected work and request an ADR/owner decision.
- **Unexpected high-risk defect:** report immediately; Orchestrator decides containment and scope.
- **New work discovered:** record a finding; do not add a new top-level active item.
- **Owner-authorized skip/reorder:** record approval and update plan/board traceability before proceeding.
