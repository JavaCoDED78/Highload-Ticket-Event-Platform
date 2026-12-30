# AI Agent Operating Guide — Orchestrator-Led Kanban

**Project:** Highload Ticket & Event Platform + AI Operations  
**Specification baseline:** Technical Specification v2.14  
**Canonical task source:** `docs/plan/sprints_v2_14.md`  
**Operating model:** Orchestrator-selected, agent-assigned Kanban

## 1. Purpose

This guide defines how the AI engineering team executes the project's sprint plan. The Orchestrator is the only role that selects a top-level task from the sprint plan, decomposes it and assigns named workers. Specialist agents do not self-select work.

The Kanban board is used to manage the active task, child assignments, dependencies, WIP, handoffs, verification, blockers and evidence. The sprint plan remains the ordered source backlog. The specification and approved ADRs remain the technical authority.

## 2. Four separate sources of truth

| Concern | Authority |
|---|---|
| What task comes next and its planned scope | `docs/plan/sprints_v2_14.md` |
| Architecture, domain rules and correctness | Approved v2.14 specification and accepted ADRs |
| Execution state, ownership, blockers and handoffs | Kanban board |
| What is actually implemented and verified | Repository, diff, test/CI output and linked artifacts |

The board must not become an independent backlog. A task card must reference an exact source plan item or an explicit project-owner request.

## 3. Core operating rules

1. **Exclusive task selection:** only `00-tech-lead-orchestrator` reads the plan to select the next task.
2. **One top-level item at a time:** do not activate the next plan item until the current parent is Done, except by explicit project-owner decision.
3. **Orchestrator decomposition and assignment:** the Orchestrator creates bounded child tasks and assigns a named primary worker.
4. **No worker self-selection:** agents never claim unassigned cards, inspect the plan to choose work, or initiate unassigned implementation.
5. **One primary owner:** every child task has one accountable owner; supporting agents have explicitly bounded contributions.
6. **Controlled parallelism:** multiple children of the same active parent may run concurrently only with frozen contracts, independent write sets, clear dependencies and an integration plan.
7. **Design before risky implementation:** domain, state, contract, data-ownership, transaction, idempotency, security and topology changes require design/approval first.
8. **Evidence over claims:** test/build/scan/benchmark results are reported only when actually observed.
9. **Independent QA verification:** authors do not self-certify critical behavior.
10. **Human ownership:** the project owner retains final authority for scope, architecture, high-risk behavior, release decisions and required approvals.

## 4. Agent roster

| ID | Agent | Primary responsibility |
|---|---|---|
| 00 | Tech Lead / Orchestrator | Exclusive sprint-plan selection, decomposition, assignment, flow control, integration and acceptance proposal |
| 01 | Domain / System Architect | Domain boundaries, invariants, contracts, state models and ADRs |
| 02 | Backend Engineer | Java/Spring Boot application and domain implementation |
| 03 | Workflow Engineer | Temporal Workflows, Activities, Saga orchestration and recovery |
| 04 | Database Engineer | PostgreSQL schemas, migrations, constraints, queries and transaction design |
| 05 | QA / Test Engineer | Independent test planning, concurrency/failure tests and verification |
| 06 | Code Reviewer | On-demand independent code/architecture review and findings (not a mandatory pipeline gate) |
| 07 | Platform / DevOps Engineer | Gradle/build, runtime wiring, CI/CD, containerization and observability |
| 08 | Security Engineer | Authentication, authorization, webhook/security controls and threat analysis |
| 09 | Performance Engineer | Workload design, profiling, k6 and measured performance analysis |
| 10 | Documentation Agent | Architecture docs, ADR formatting, API examples, runbooks and diagrams |

Specialists are activated only when the selected plan item requires them. Do not invoke all agents for every item.

## 5. Plan selection and strict sequencing

At the start of a cycle, the Orchestrator checks whether a parent task is already active. If yes, it resumes that parent. If not, it selects the first incomplete actionable item in the source plan's defined order.

The Orchestrator records:

- source path;
- sprint heading;
- exact task number/label and wording;
- source commit SHA or file version;
- nearby context and completion marker;
- selected parent ID.

If the plan has no stable item ID, create a tracking-only ID such as `PLAN-S03-ITEM-02`. Never rewrite the source wording to fit the tracking system.

Do not select a batch of future tasks. Do not skip a blocked item. A blocked parent remains the active parent until it is resolved or the project owner explicitly authorizes a skip/reorder.

## 6. Parent/child model

A **parent card** represents one top-level sprint-plan item and is owned by the Orchestrator.

A **child assignment card** represents one bounded output assigned to one named agent. A typical decomposition may include:

- design/contract definition;
- database implementation;
- domain/application implementation;
- Temporal Workflow/Activity implementation;
- test-plan preparation;
- independent QA;
- security/performance/DevOps verification;
- documentation.

Create only the children needed for the selected plan item. Avoid over-decomposition and unnecessary agent handoffs. **Default child granularity is the plan block** (block = one PR, tasks inside executed top-down); decompose to atomic per-task cards only when a block exceeds one work session/PR or parallelism requires it. Each child has a primary owner, exact scope, file ownership, predecessor IDs, acceptance criteria, tests and handoff artifact.

## 7. Kanban workflow

Physical Hermes statuses (authoritative mapping: `config/kanban-board.yaml`):

Parent cards: `todo` (never dispatched) with an internal `parent_phase` comment:
`Selected → Analysis & Decomposition → Active Execution → Integration → QA Verification → Acceptance`, then `done`.

Child assignment cards:
`ready (Ready for Assignment / Assigned) → running (In Progress) → review (Agent Handoff, via request-review) → done (Accepted, via Orchestrator complete)`

`blocked` is an overlay flag preserving the previous state. `Cancelled`/`archived` requires project-owner approval.

See `KANBAN_BOARD_POLICY.md` and `guides/KANBAN_WORKFLOW.md` for transition permissions and board fields.

## 8. Task lifecycle in detail

### 8.1 Select

The Orchestrator selects exactly one next incomplete plan item and creates its parent card. Workers do not participate in selection.

### 8.2 Analyze

Inspect the selected task, v2.14 sections, accepted ADRs, repository code/tests, existing contracts, module ownership, dependencies and current state. Separate source facts, assumptions, risks and unresolved questions.

### 8.3 Decompose

Choose the minimum set of roles. Create child assignment cards. Define exactly what each agent must produce, what files it may edit and what it must not change.

### 8.4 Design gate

Before implementation, freeze relevant domain rules, DTOs, state transitions, database schema, transaction/idempotency semantics, event contracts, Workflow interfaces, security boundaries and release scope. Obtain owner approval when required and record ADRs.

### 8.5 Assign

Send a direct assignment to a specific agent. An agent may not begin from a board card alone unless it is explicitly assigned to it. Keep one active implementation assignment per worker.

### 8.6 Implement

The worker reads root/local AGENTS, its SOUL, the task card and supplied references; inspects current code; confirms the write set; implements only the assigned work; and updates its own child-card state.

### 8.7 Handoff

The worker submits changed paths, diff summary, contracts/migrations, exact commands and results, unrun checks, assumptions, known issues, risks and links. Unsupported claims are not accepted.

### 8.8 Integrate

The Orchestrator validates the handoff and actual repository diff. It integrates in dependency order and resolves conflicts. No overlapping writers are allowed on the same file set.

### 8.9 QA and acceptance verification

Independent QA verifies acceptance criteria and relevant negative/concurrency/failure cases. The Orchestrator verifies the handoff evidence and the actual diff, including architecture, maintainability, security, persistence, idempotency and test quality. An independent Code Reviewer (06) is assigned on demand for high-risk changes. Findings return through explicit correction assignments.

### 8.10 Acceptance and close

The Orchestrator verifies all child outputs and parent DoD. Required human approvals remain mandatory. Only then mark the parent Done and update the sprint plan completion marker. Move to the next plan item after closure.

## 9. WIP and concurrency

Initial policy:

- one active top-level plan item;
- one active implementation assignment per worker;
- one active QA execution assignment per QA agent;
- one active review assignment per reviewer;
- up to three implementation child cards in progress under the active parent, only when safely independent.

The Orchestrator may reduce these limits. It must record a reason before raising them. WIP is not a target to fill.

No parallel edits to the same migration, Workflow, API contract, build file, module ownership area or generated source. Use isolated worktrees/branches if supported; otherwise serialize.

## 10. Blockers and scope discoveries

A blocker must include what is blocked, evidence, cause, impact, owner, next action and decision needed. The Orchestrator clears it after verifying resolution. A worker does not remove a blocker merely because it has attempted a workaround.

Out-of-scope discoveries are findings, not automatic new tasks. The Orchestrator decides whether they belong in the current parent, a later plan item or an owner-approved plan change.

## 11. Definition of Ready

A child assignment may be assigned only when it has:

- clear objective and outcome;
- parent plan item reference;
- primary owner;
- in-scope and out-of-scope boundaries;
- exact allowed/forbidden paths;
- predecessor/dependency conditions;
- relevant spec/ADR/contract references;
- frozen design where required;
- acceptance criteria;
- verification commands or a clear verification plan;
- expected handoff artifacts.

## 12. Definition of Done

A child assignment is accepted only when its own acceptance criteria and verification evidence are complete.

A parent item is Done only when:

- all required child assignments are accepted;
- integration is complete;
- required unit, integration, architecture, migration, Workflow, contract and/or performance tests passed as applicable;
- independent QA is complete and the Orchestrator has verified the acceptance evidence;
- all blocking findings are closed;
- documentation/contracts/migrations are updated;
- required human approvals are recorded;
- no unrecorded blocker or risk remains;
- the source sprint-plan item can be marked complete without altering its wording.

## 13. v2.14 architecture invariants

The Kanban process does not alter the technical baseline:

- MVP remains a Modular Monolith with API and Worker runtime roles.
- Each bounded context owns its data/persistence; no cross-module repository/entity/SQL access.
- PostgreSQL remains authoritative for inventory and financial transactions.
- Temporal orchestrates long-running processes; it is not the source of business state.
- Outbox/Inbox and at-least-once delivery with idempotent processing; no end-to-end exactly-once claim.
- Unknown payment capture outcome must not trigger unsafe inventory release.
- Inventory states `HELD`, `ALLOCATED`, `SOLD` remain distinct.
- Booking confirmation requires the specified payment, inventory and ticket issuance conditions.
- Redis/Kafka/ClickHouse/AI/Kubernetes/HA are introduced only at the release stage and under approved requirements/ADRs.
- PostgreSQL Testcontainers is required where PostgreSQL semantics matter; H2 is not a substitute.
- Workflow code remains deterministic and performs I/O through Activities.

## 14. QA and human gates

At minimum, critical tasks involving Inventory transitions, Payment/Ledger, Booking/Payment arbitration, idempotency, concurrency, migrations, Temporal versioning, authorization, CI and production topology require human diff review in addition to independent AI QA. An independent agent code review (06) may be assigned on demand for high-risk changes. The project owner retains final approval for architecture, business-policy, release scope and production decisions.

## 15. Metrics

Track parent lead time, child cycle time, throughput, WIP, work-item age, blocked time, queue time, rework rate and first-pass yield. Use metrics to improve the process, not rank agents or weaken quality gates. See `KANBAN_METRICS.md`.

## 16. Instruction hierarchy

1. Latest explicit project-owner instruction.
2. Latest approved specification and accepted ADRs.
3. Root and most-specific local `AGENTS.md`.
4. Assigned agent `SOUL.md`.
5. Parent/child task card and direct dispatch.
6. Agent preferences.

If authoritative sources conflict, stop the affected work and escalate. A child task card cannot override the specification or accepted ADRs.

## 17. Operating prompts and templates

Use:

- `templates/prompts/orchestrator-system-prompt.md` for the Orchestrator;
- `templates/prompts/worker-system-prompt.md` for every worker;
- `templates/kanban/parent-sprint-task.md` for the selected plan item;
- `templates/kanban/worker-assignment.md` for each named assignment;
- `templates/kanban/agent-handoff.md` for worker completion;
- `templates/kanban/blocked-report.md` for blockers;
- `templates/kanban/qa-report.md` for independent QA; `code-review-report.md` when an independent review is explicitly assigned.

The kit is tool-agnostic and does not itself configure agent runtimes. See `TOOL_INTEGRATION_GUIDE.md`.
