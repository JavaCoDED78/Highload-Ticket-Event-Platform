# Repository Agent Instructions

> Project: **Highload Ticket & Event Platform + AI Operations**  
> Architecture baseline: **Technical Specification v2.14**  
> Repository shape: **Gradle Kotlin DSL monorepo / Modular Monolith**

These instructions apply to the entire repository. More specific `AGENTS.md` files may add constraints for a subtree, but they must not weaken the rules in this file. Every agent must read this file, the applicable local `AGENTS.md`, its own `SOUL.md`, and the task card before changing code.

## 0. Mandatory Orchestrator-led Kanban execution model

The canonical ordered task source is `docs1/plan/sprints_v2_14.md`. **Only `00-tech-lead-orchestrator` may read this plan to select the next top-level task, create the parent card, decompose it and assign named agents.** Workers must never self-select, claim or pull tasks from the plan or unassigned Kanban cards.

By default, exactly one top-level sprint-plan item is active. The Orchestrator must complete its analysis, child assignments, integration, QA, review, acceptance and required approvals before selecting the next item. A blocked parent is not skipped without explicit project-owner approval. Parallel child assignments are allowed only inside the active parent, with frozen contracts, non-overlapping write sets, clear dependencies and an Orchestrator-approved integration plan.

Every worker starts only after a direct assignment from the Orchestrator. The assignment must specify one primary owner, objective, scope, allowed/forbidden paths, dependencies, references, acceptance criteria and verification. Workers may update only their own child assignment's progress/handoff/blocker and may not assign other agents, change parent scope or edit the sprint plan.

The Orchestrator owns parent selection, decomposition, assignment/reassignment, board flow, integration and parent closure. The sprint plan owns task order; approved v2.14 and ADRs own technical requirements; Kanban owns execution status; repository/test evidence owns implementation truth. Read `SPRINT_PLAN_EXECUTION_POLICY.md`, `KANBAN_BOARD_POLICY.md` and `guides/AGENT_OPERATING_GUIDE.md` before operating the board.

## 1. Instruction and decision hierarchy

Use this order when resolving instructions:

1. Explicit instructions from the project owner for the current task.
2. The latest approved project specification and approved ADRs.
3. This root `AGENTS.md` and the most specific applicable local `AGENTS.md`.
4. The assigned agent's `SOUL.md`.
5. The current task card and handoff notes.

A later approved ADR may refine the specification only within the scope explicitly approved by the project owner. If the specification, ADRs, code, and task contradict each other, do not silently choose one. Stop the affected change, report the exact conflict and its consequences to the Tech Lead, and request a decision where needed.

Do not treat generated plans, old chat messages, comments, or unapproved proposals as authoritative architecture decisions.

## 2. Product and architecture baseline

The product is a high-concurrency event and ticketing platform. Its central engineering challenge is preserving correctness during contention, duplicate delivery, timeouts, process restarts, and partial infrastructure failures.

The MVP is a **Modular Monolith**, not a fleet of microservices:

- One API Application exposes the external REST/OpenAPI surface.
- A separate Worker Application runtime hosts Temporal workers, command dispatching, relays, webhook processing, and reconciliation jobs as specified.
- Both runtime applications may use the same monorepo modules.
- Bounded contexts remain isolated through public application interfaces and independent data ownership.
- A bounded context is extracted into a separately deployed service only after an approved ADR, separate runtime/deployment, data migration, and contract tests.

Use the stack and versions selected by the repository's version catalog and approved ADRs. The specification baseline includes Java LTS, Spring Boot, PostgreSQL, Temporal, Keycloak, JUnit 5, Testcontainers, k6, OpenTelemetry, Prometheus, Grafana, GitHub Actions, and GHCR where container images are used.

Do not introduce future-release infrastructure early merely because it is familiar or convenient:

- MVP: PostgreSQL, Temporal, Keycloak, Outbox/Inbox, PSP emulator, core ticket lifecycle, reconciliation, observability and tests.
- Release 1: Kafka, Debezium/Kafka Connect, schema registry, notifications, Admission Control/Waiting Room, and Redis only when justified by measurements.
- Advanced: ClickHouse, Spring AI, pgvector, AI Assistant/Policy Gateway, Kubernetes, multi-node HA and DR.

Keep the exact release boundary from the specification. Any scope change requires explicit approval and, when architectural, an ADR.

## 3. Non-negotiable business invariants

Every implementation and test must preserve the relevant invariants below.

### Inventory

- PostgreSQL is the authoritative source of truth for inventory. Redis, caches, Temporal history, Kafka, and analytics projections must never become the sole authority for sale or reservation state.
- Reserved Seating: one `(eventId, seatId)` can have at most one active owner.
- General Admission: for each `(eventId, ticketTypeId)`, capacity accounting must remain valid; no operation may sell or allocate more than `TOTAL_CAPACITY`.
- The Inventory lifecycle distinguishes `AVAILABLE`, `HELD`, `ALLOCATED`, `SOLD`, and `BLOCKED`.
- A hold expiry timestamp does not itself release inventory. The release must be committed by an Inventory transaction.
- A `reservationId` is created and durably saved before the first Inventory call. Every retry uses the same ID and compatible request data.
- A release that wins before a late hold must prevent that same reservation ID from creating a new hold.

### Booking and payment

- Booking owns order state; Inventory owns inventory state; Payment owns payment operations and financial records; Ticketing owns issued tickets and usage state.
- Temporal orchestrates long-running processes but is not the business source of truth for those modules.
- `Booking.CONFIRMED` is allowed only after confirmed capture, Inventory `SOLD`, and successful issuance for every order unit.
- A timeout, connection reset, process crash, or lost response after an operation may have been sent means **unknown outcome**, not automatic failure.
- If capture is unknown, the Inventory resource remains `ALLOCATED` until a trustworthy result and required reconciliation/compensation. Never release it based on assumption.
- If authorize succeeds after a hold has expired or been cancelled, the late authorization must be voided. Do not recreate the expired hold.
- Pay/cancel races must be serialized by the Booking state/version and workflow arbitration rules.
- Refund amounts cannot exceed the successful capture less prior successful refunds.
- Ledger is append-only double-entry. For each posted transaction and currency, total debit equals total credit. Correct mistakes with compensating entries, not mutation of posted history.

### Ticketing

- One `booking_item_unit` or reserved seat must not produce more than one active ticket.
- Ticket issuance is idempotent by stable issuance and unit identifiers.
- A ticket can transition from `ISSUED` to `USED` at most once, including under concurrent scans.
- A used ticket is not automatically refundable unless a separately approved business policy explicitly permits it.

### Delivery and idempotency

- Delivery is **at-least-once + idempotent processing**. Never claim end-to-end exactly-once delivery.
- A repeated command, HTTP request, Workflow Activity, webhook, Outbox event, or Kafka record must not repeat its business effect.
- Use stable business operation IDs, idempotency keys, request hashes, Inbox/Outbox records, and reconciliation as appropriate.
- A repeated key with the same request hash returns the original operation/result. The same key with a different request hash is a conflict.

### Critical-path isolation

AI, analytics, notifications, and search projections are not synchronous dependencies of the purchase path. Failure of those optional paths must not roll back a valid purchase. Kafka is not required to complete an MVP purchase.

## 4. Module ownership and dependency rules

Follow the repository structure defined by the specification. Create directories only when they contain real implementation; do not create empty placeholders for hypothetical future modules.

| Area | Owns | Must not do |
|---|---|---|
| `modules/catalog` | Events, venues/catalog venue configuration, offers/prices, publication and cancellation of events | Claim current ticket availability as its source of truth |
| `modules/inventory` | Seat state, GA capacity, reservations, hold/allocate/sold/release, inventory offers projection | Read or mutate another module's tables |
| `modules/booking` | Booking/order state, checkout, command outbox, Booking Workflow coordination, MVP Fraud rules | Own Payment, Inventory, or Ticketing persistence |
| `modules/payment` | Attempts, authorize/capture/void/refund operations, PSP adapter, webhook inbox, Ledger | Depend on Booking internals or write Booking tables |
| `modules/ticketing` | Ticket issuance, ticket state, QR/token lookup, validation and audit | Issue before the required Booking/Payment/Inventory conditions are confirmed |
| `modules/operations` | Admin/read model and reconciliation case orchestration, authorization and audit | Directly repair or mutate another module's tables |
| `applications/ticket-platform-api` | External REST wiring, security integration, runtime composition | Depend on module repositories or JPA entities |
| `applications/ticket-platform-worker` | Temporal runtime, dispatchers, relays, worker wiring and scheduled jobs | Put business data ownership in the application layer |
| `libs/*` | Reusable technical infrastructure only | Become a shared domain/business-logic module |

Mandatory dependency rules:

- A module may use another module only through its public API/application contract.
- Never import another module's `persistence` package, repository, or JPA entity.
- No cross-module SQL joins or direct cross-schema table access.
- No cross-module JPA relationships or shared JPA entities.
- No cyclic module dependencies.
- `domain` must not depend on Spring, JPA, REST, Temporal, or messaging frameworks.
- JPA entities remain inside their owning module.
- API Application depends on public module APIs, not repositories/entities.
- Worker Application depends on public APIs and the necessary Workflow/Activity adapters.
- Internal MVP module calls use typed application interfaces/ports and DTOs. Do not add gRPC for in-process modules.
- `libs` is technical-only and should be extracted only when reused by at least two modules.

## 5. Data, transaction, and persistence rules

- Each domain module owns its PostgreSQL schema and migrations.
- `spring.jpa.open-in-view=false` and `spring.jpa.hibernate.ddl-auto=validate` are the baseline unless an approved ADR says otherwise.
- Schema changes are versioned migrations; never rely on Hibernate schema generation in deployed environments.
- Keep transaction boundaries local to one owning module. Never hold a database transaction open across a PSP, network, or long-running cross-module operation.
- Persist the business change and its Outbox event in the same local transaction.
- External effects are performed after durable intent/operation records have been created.
- Do not use `float` or `double` for money. Use integer minor units plus currency metadata as specified.
- Posted Ledger entries are immutable/append-only.
- Use optimistic locking for ordinary aggregate changes and atomic conditional updates or carefully ordered locks for critical inventory transitions.
- For multi-seat locks, follow a deterministic lock order to reduce deadlocks.
- Use database time for hold-expiry comparisons where required by the specification.
- Native SQL is permitted for justified primitives such as `FOR UPDATE SKIP LOCKED` and `INSERT ... ON CONFLICT`, with tests and clear ownership.
- Review query plans and indexes for hot paths; avoid speculative indexes without a query/use-case justification.

## 6. Temporal and asynchronous processing rules

- Workflow definitions must be deterministic. Do not perform direct database, network, filesystem, random, or wall-clock operations in Workflow code. Use Temporal APIs for deterministic time and Activities for side effects.
- Workflow code must not access JPA or repositories directly.
- Activities call module application services; transactions open inside those services.
- Keep Workflow definitions separate from Activities and adapters.
- Use stable Workflow IDs and durable command outboxes for workflow start/signals where specified.
- Every externally visible side-effecting Activity/command uses a stable business operation ID.
- Classify retryable, non-retryable, and unknown outcomes explicitly. Do not map transport failure to business failure.
- Support replay tests, versioning, signals, timers, cancellation arbitration, and recovery.
- Do not use a Kafka event as a substitute for the required MVP Payment-to-Booking relay/Signal path.

## 7. API, contracts, security, and observability

- REST DTOs are not JPA entities. Controllers/adapters stay thin: validate input, establish security context, call an application facade, map the result.
- Every mutating API that can create/change business state or cause an external effect must have idempotency semantics.
- Define domain errors, deadlines/timeouts, payload limits, and resource-level authorization.
- Keycloak roles/scopes do not replace ownership checks. For example, an organizer role alone does not authorize changes to every event.
- Validate JWT claims and algorithms according to the specification and approved configuration.
- PSP webhook handling must verify the original request bytes/signature and replay window before accepting the event. Durably save to the webhook Inbox before acknowledging success.
- Do not log credentials, payment secrets, full sensitive payloads, or raw access tokens.
- Trace context and correlation identifiers must cross HTTP, Temporal, and enabled messaging boundaries.
- Use structured logs and metrics for failure, queue lag, outbox age, lock contention, workflow errors, and business outcomes.
- Do not introduce AI into a synchronous purchase decision. When AI is added, it can call only explicitly approved tools through the Policy/Tool Gateway; it has no direct SQL, Redis, or Kafka access.

## 8. Engineering and code-change rules

Before editing:

1. Read this file and the most specific local `AGENTS.md`.
2. Read the relevant `SOUL.md` and task card.
3. Inspect the current code, tests, Gradle configuration, and relevant specification/ADRs.
4. Identify the exact files and contracts in scope.
5. Report conflicts, missing requirements, or unsafe assumptions before implementation.

While editing:

- Make the smallest complete vertical change that satisfies the task.
- Follow existing naming, formatting, package, and dependency conventions.
- Do not perform unrelated refactoring or mass formatting.
- Do not add a dependency without explaining why it is needed and checking the approved version catalog.
- Do not change public contracts, state machines, database ownership, release scope, or build logic without explicit approval/ADR as applicable.
- Do not weaken or delete a failing test to make a build green. Fix the implementation or propose an explicitly reviewed test change.
- Do not claim tests, builds, migrations, benchmarks, or scans passed unless you ran them and observed the result.
- Keep generated files and lockfiles consistent with the repository's established process.
- Do not commit secrets, production credentials, customer data, or local environment files.

Parallel work:

- Tech Lead is the sole coordinator and assigns one owner per file or clearly separated file set.
- Parallelize only tasks with stable interfaces and non-overlapping write sets.
- Do not ask two agents to modify the same migration, Workflow, API contract, or build file concurrently.
- Use isolated branches/worktrees when the execution environment supports them. Otherwise serialize conflicting changes.
- Integrate only after the handoff includes changed files, contract changes, tests run, and known issues.

## 9. Testing policy

Use the real technology where correctness depends on it. PostgreSQL Testcontainers is required for database semantics; H2 is not a substitute for PostgreSQL behavior.

Select tests by change type:

- Domain/state logic: unit tests for invariants and allowed/forbidden transitions.
- Persistence: PostgreSQL Testcontainers, migration-from-empty and migration-from-previous-version tests, constraints, locking, isolation, and query behavior.
- Module API: application contract tests and boundary tests.
- Architecture: ArchUnit/dependency tests for module boundaries and cycles.
- Temporal: Workflow tests for success, retries, timeout/unknown results, signals, timers, cancellation, replay/versioning, crash/recovery and compensation.
- Payment/webhook: signature, duplicate, out-of-order, delayed, unknown, and idempotent operation tests.
- Ticketing: duplicate issuance and concurrent validation tests.
- End-to-end: full purchase/refund/cancellation scenarios at the relevant release stage.
- Load: k6 profiles with workload assumptions, p50/p95/p99, throughput, errors and correctness outcomes.
- Fault injection: process termination and dependency outages only in the applicable test environment.

Mandatory correctness outcomes include zero overselling, zero duplicate capture effects, zero duplicate active tickets, at most one successful ticket use, balanced posted Ledger transactions, and no release of Inventory while capture outcome is unknown.

## 10. CI/CD and documentation gates

For pull requests, the intended CI gate includes affected-module build/tests, unit tests, ArchUnit, PostgreSQL/Temporal Testcontainers integration tests, OpenAPI/schema validation, migration tests, secret/dependency scanning, and Markdown checks.

Additional gates:

- Module API/contract changes run affected contract tests and consumers.
- Migrations run against an empty database and the previous release schema.
- Temporal Workflow changes pass replay tests using saved histories where available.
- GitHub Actions dependencies are pinned by commit SHA according to the repository policy.
- Merge requires required checks and developer review.
- Images are built once and promoted by immutable digest; API and Worker may deploy as separate runtime roles.
- Migration rollout follows expand/contract principles. Application rollback must not assume destructive migration rollback is safe.
- Kubernetes is not required for MVP.

Update documentation in the same PR as behavior changes:

| Change | Required documentation |
|---|---|
| External API | OpenAPI, examples, domain errors |
| Module API | contract documentation and tests |
| Event | versioned event contract and event catalog |
| State transition | Mermaid state diagram and transition table |
| Database | migration and data/schema description |
| Failure handling | runbook, alert, reconciliation policy |
| Architecture decision | approved ADR before implementation |

## 11. Kanban lifecycle and Definition of Done

Follow the Orchestrator-led Kanban workflow in `KANBAN_BOARD_POLICY.md` and `guides/AGENT_OPERATING_GUIDE.md`.

- Parent: `Selected → Analysis & Decomposition → Active Execution → Integration → QA Verification → Code Review → Acceptance → Done`.
- Child assignment: `Ready for Assignment → Assigned → In Progress → Agent Handoff → Accepted`.
- `BLOCKED` is an overlay preserving the previous state, not a normal stage.
- Only the Orchestrator selects and decomposes sprint-plan items, creates/assigns child cards, advances the parent to Acceptance/Done and updates the source plan marker.
- A child is accepted only against its assigned acceptance criteria and evidence.
- A parent is Done only after all child assignments, integration, required tests, independent QA/review, required human approvals, documentation and source-plan update are complete.
- No next top-level sprint-plan item is selected until the active parent is Done, unless the project owner explicitly approves a skip/reorder.

See `SPRINT_PLAN_EXECUTION_POLICY.md` for source-plan sequencing and authority rules.

## 12. Stop and escalate conditions

Stop the affected work and escalate to Tech Lead if:

- A task requires violating an invariant or crossing module ownership boundaries.
- Requirements or state transitions are ambiguous in a way that changes business behavior.
- A new infrastructure component or service extraction is proposed outside the approved release scope.
- A migration could lose data or cannot safely roll forward.
- A payment/inventory outcome is unknown and no safe recovery contract exists.
- Security boundaries, personal data, payment data, or credentials are at risk.
- Existing code contradicts the specification or approved ADRs.
- Two agents have conflicting changes to the same contract or file.

Do not conceal the blocker by making an undocumented assumption.

## 13. Build and local-environment commands

Use the Gradle wrapper and inspect available tasks before relying on project-specific task names:

```bash
./gradlew tasks --all
./gradlew test
./gradlew check
./gradlew build
```

Run only the tasks supported by the current repository configuration. For Windows, use `gradlew.bat` equivalents. Start only the Docker Compose profiles/dependencies needed by the current task; do not assume every optional infrastructure component belongs in the MVP environment.

## 14. Required handoff format

Every agent handoff must state:

- Task ID and status.
- Summary of work completed.
- Files created/modified/deleted.
- Contracts, schema, state, or dependency changes.
- Tests/commands executed and observed outcomes.
- Tests not executed and why.
- Known issues, risks, and assumptions.
- Follow-up action and proposed owner.
- Any decision requiring project-owner approval.
