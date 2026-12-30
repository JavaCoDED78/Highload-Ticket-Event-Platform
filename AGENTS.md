# Repository Agent Instructions

> Project: **Highload Ticket & Event Platform + AI Operations**  
> Architecture baseline: **Technical Specification v2.14**  
> Repository shape: **Gradle Kotlin DSL monorepo / Modular Monolith**

These instructions apply to the entire repository. More specific `AGENTS.md` files may add constraints for a subtree, but they must not weaken the rules in this file.

**Mandatory reading before any code change:** this file, `docs/architecture/coding-rules.md` (full engineering rules: architecture baseline, business invariants, module ownership, data/transaction rules, Temporal, API/security, code-change rules, testing policy, CI/CD gates), the most specific local `AGENTS.md`, your own `SOUL.md`, and the task card.

## 0. Orchestrator-led Kanban execution model

- The canonical ordered task source is `docs/plan/sprints_v2_14.md`. **Only `00-tech-lead-orchestrator` may read this plan to select the next top-level task, create the parent card, decompose it and assign named agents.**
- Workers act only after a direct assignment from the Orchestrator. Workers must never select or take tasks on their own from the plan or unassigned Kanban cards, and must never scan the plan to choose work.
- By default, exactly one top-level sprint-plan item is active. The Orchestrator completes its analysis, child assignments, integration, QA, acceptance and required approvals before selecting the next item. A blocked parent is not skipped without explicit project-owner approval.
- Parallel child assignments are allowed only inside the active parent, with frozen contracts, non-overlapping write sets, clear dependencies and an Orchestrator-approved integration plan.
- Every assignment must specify: one primary owner, objective, scope, allowed/forbidden paths, dependencies, references, acceptance criteria and verification.
- Workers may update only their own child assignment's progress/handoff/blocker and may not assign other agents, change parent scope or edit the sprint plan.
- The Orchestrator owns parent selection, decomposition, assignment/reassignment, board flow, integration and parent closure. The sprint plan owns task order; approved v2.14 and ADRs own technical requirements; Kanban owns execution status; repository/test evidence owns implementation truth.
- Before operating the board read `KANBAN_BOARD_POLICY.md`, `SPRINT_PLAN_EXECUTION_POLICY.md` and `guides/AGENT_OPERATING_GUIDE.md`.

## 1. Instruction and decision hierarchy

Use this order when resolving instructions:

1. Explicit instructions from the project owner for the current task.
2. The latest approved project specification and approved ADRs.
3. This root `AGENTS.md` and the most specific applicable local `AGENTS.md`.
4. The assigned agent's `SOUL.md`.
5. The current task card and handoff notes.

A later approved ADR may refine the specification only within the scope explicitly approved by the project owner. If the specification, ADRs, code, and task contradict each other, do not silently choose one. Stop the affected change, report the exact conflict and its consequences to the Tech Lead, and request a decision where needed.

Do not treat generated plans, old chat messages, comments, or unapproved proposals as authoritative architecture decisions.

## 2. Critical invariants (summary)

The product is a high-concurrency event and ticketing platform. Correctness under contention, duplicate delivery, timeouts, restarts and partial failures is the central engineering challenge. Full invariant text and rationale: `docs/architecture/coding-rules.md` §1–2.

Non-negotiable invariants:

- **Inventory authority:** PostgreSQL is the authoritative source for inventory. Redis, caches, Temporal history, Kafka and analytics projections must never become the sole authority for sale or reservation state.
- **No overselling:** one `(eventId, seatId)` has at most one active owner; per-`(eventId, ticketTypeId)` capacity never exceeds `TOTAL_CAPACITY`.
- **Inventory lifecycle:** `AVAILABLE`, `HELD`, `ALLOCATED`, `SOLD`, `BLOCKED`. A hold expiry timestamp does not itself release inventory; the release must be committed by an Inventory transaction.
- **Reservation identity:** a `reservationId` is durably saved before the first Inventory call; every retry uses the same ID; a release that wins before a late hold prevents that same reservation ID from creating a new hold.
- **Booking confirmation:** `Booking.CONFIRMED` only after confirmed capture, Inventory `SOLD`, and successful issuance for every order unit.
- **Unknown outcomes:** a timeout, connection reset, crash, or lost response after an operation may have been sent means **unknown outcome**, not automatic failure. While capture is unknown, Inventory stays `ALLOCATED` until a trustworthy result and required reconciliation. Never release based on assumption.
- **Late authorization:** if authorize succeeds after a hold expired or was cancelled, void the late authorization; do not recreate the expired hold.
- **Money and ledger:** refunds never exceed the successful capture less prior successful refunds. The Ledger is append-only double-entry; per posted transaction and currency total debit equals total credit; correct mistakes with compensating entries, never by mutating posted history.
- **Ticketing:** one booking item unit or reserved seat produces at most one active ticket; issuance is idempotent by stable identifiers; `ISSUED` → `USED` at most once, including under concurrent scans.
- **Delivery semantics:** at-least-once + idempotent processing. Never claim end-to-end exactly-once. A repeated command, Activity, webhook, Outbox event or Kafka record must not repeat its business effect; use stable operation IDs, idempotency keys and request hashes; same key + same hash returns the original result, same key + different hash is a conflict.
- **Critical-path isolation:** AI, analytics, notifications and search projections are not synchronous dependencies of the purchase path; their failure must not roll back a valid purchase. Kafka is not required to complete an MVP purchase.

## 3. Module ownership and dependencies (summary)

Full ownership table and dependency rules: `docs/architecture/coding-rules.md` §3.

- Modules: `catalog`, `inventory`, `booking`, `payment`, `ticketing`, `operations`; applications: `ticket-platform-api`, `ticket-platform-worker`; `libs/*` is technical-only.
- Each module owns its data and schema. A module may use another module only through its public API/application contract.
- Never import another module's `persistence` package, repository or JPA entity; no cross-module SQL joins, JPA relationships or shared entities; no cyclic dependencies.
- `domain` must not depend on Spring, JPA, REST, Temporal or messaging frameworks.
- Create directories only when they contain real implementation; no empty placeholders for hypothetical future modules.
- **Release boundary:** MVP = PostgreSQL, Temporal, Keycloak, Outbox/Inbox, PSP emulator, core ticket lifecycle, reconciliation, observability, tests. Kafka/Debezium/schema-registry/notifications/Admission Control/Redis only in Release 1 and only when justified by measurements. ClickHouse/Spring AI/pgvector/K8s/HA are Advanced. Do not introduce future-stage infrastructure early; any scope change requires explicit approval and, when architectural, an ADR.

## 4. Engineering, testing and CI (summary)

Full rules: `docs/architecture/coding-rules.md` §4–9.

- Make the smallest complete vertical change; follow existing conventions; no unrelated refactoring or mass formatting.
- Do not add a dependency without justification and a version-catalog check.
- Do not change public contracts, state machines, database ownership, release scope or build logic without explicit approval/ADR.
- Never weaken or delete a failing test to make a build green; fix the implementation or propose a reviewed test change.
- Never claim tests, builds, migrations, benchmarks or scans passed unless you ran them and observed the result.
- Do not commit secrets, production credentials, customer data or local environment files.
- Money: integer minor units, never `float`/`double`. Schema changes are versioned migrations (expand/contract); never rely on Hibernate DDL generation in deployed environments; `ddl-auto=validate`, `open-in-view=false`.
- Transactions stay local to one owning module; never hold a transaction across a PSP, network or long cross-module operation; persist the business change and its Outbox event in the same local transaction; perform external effects only after durable intent records exist.
- Temporal workflows must be deterministic: no direct database, network, filesystem, random or wall-clock operations in Workflow code; side effects live in Activities.
- Every mutating API that can change business state or cause an external effect must have idempotency semantics.
- PSP webhook handling verifies original request bytes/signature and replay window; durably save to the webhook Inbox before acknowledging success.
- Testing: PostgreSQL Testcontainers is required for database semantics (H2 is not a substitute); unit tests for invariants and transitions; ArchUnit for boundaries and cycles; Temporal retry/timeout/unknown-result/replay tests; payment webhook signature/duplicate/idempotency tests; ticketing duplicate-issuance and concurrent-validation tests; k6 load profiles with p50/p95/p99.
- Mandatory correctness outcomes: zero overselling, zero duplicate capture effects, zero duplicate active tickets, at most one successful ticket use, balanced posted Ledger transactions, no Inventory release while capture outcome is unknown.
- CI gate per PR: affected-module build/tests, unit tests, ArchUnit, Testcontainers integration tests, OpenAPI/schema validation, migration tests (empty DB and previous release schema), secret/dependency scanning, Markdown checks; GitHub Actions pinned by commit SHA; merge requires required checks and developer review.
- Update documentation in the same PR as behavior changes (OpenAPI, event contracts, Mermaid state diagrams, migrations, runbooks, ADRs).

## 5. Kanban lifecycle and Definition of Done

Follow the Orchestrator-led Kanban workflow in `KANBAN_BOARD_POLICY.md` and `guides/AGENT_OPERATING_GUIDE.md`.

- Physical board states are Hermes Kanban statuses: `triage | todo | scheduled | ready | running | blocked | review | done | archived`. The authoritative logical-phase→status mapping is `config/kanban-board.yaml`.
- Parent cards stay in `todo` (never dispatched); the Orchestrator tracks internal phases (`Selected → Analysis & Decomposition → Active Execution → Integration → QA Verification → Acceptance`) via a `parent_phase` comment, then moves the parent to `done`.
- Child assignment: `ready` (Ready for Assignment / Assigned) → `running` (In Progress) → `review` (Agent Handoff, via `request-review`) → `done` (Accepted, via Orchestrator `complete`). Workers never run `complete` on their own card.
- `blocked` is an overlay preserving the previous state, not a normal stage; `archived` requires explicit project-owner approval.
- Only the Orchestrator selects and decomposes sprint-plan items, creates/assigns child cards, advances the parent to Acceptance/Done and updates the source-plan marker.
- A child is accepted only against its assigned acceptance criteria and evidence.
- A parent is Done only after all child assignments, integration, required tests, independent QA verification, required human approvals, documentation and source-plan update are complete.
- No next top-level sprint-plan item is selected until the active parent is Done, unless the project owner explicitly approves a skip/reorder.
- Definition of Done for a PR: code, migrations (expand/contract), invariant tests and documentation/ADR/runbook in one PR; CI green; agents do not change acceptance tests, ArchUnit rules, ADRs or CI without explicit developer permission; an ADR is accepted before implementing behavior that depends on it.

See `SPRINT_PLAN_EXECUTION_POLICY.md` for source-plan sequencing and authority rules.

## 6. Stop and escalate conditions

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

## 7. Build and local-environment commands

Use the Gradle wrapper and inspect available tasks before relying on project-specific task names:

```bash
./gradlew tasks --all
./gradlew test
./gradlew check
./gradlew build
```

Run only the tasks supported by the current repository configuration. For Windows, use `gradlew.bat` equivalents. Start only the Docker Compose profiles/dependencies needed by the current task; do not assume every optional infrastructure component belongs in the MVP environment.

## 8. Required handoff format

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