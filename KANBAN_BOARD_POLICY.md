# Kanban Board Policy

## 1. Board purpose

The Kanban board is the live execution ledger for the single active sprint-plan item. It is not a self-service task marketplace. Only the Orchestrator selects work from the sprint plan and assigns it to agents.

## 2. Board states: Hermes statuses and logical phases

The board runs on Hermes Kanban. Its statuses are the only physical states:
`triage | todo | scheduled | ready | running | blocked | review | done | archived`.

The historical logical columns below are **phases**, not physical columns.
The authoritative phase→status mapping lives in `config/kanban-board.yaml`
(`hermes_status_mapping`, `child_phase_mapping`, `parent_phases`). Agents must
not invent intermediate board states.

| Logical phase | Physical Hermes state | Meaning | Entry authority | Exit condition |
|---|---|---|---|---|
| `Selected` | parent card in `todo`, `parent_phase=Selected` | One top-level plan item has been selected from the canonical sprint file | Orchestrator | Source reference and initial scope recorded |
| `Analysis & Decomposition` | parent card in `todo`, `parent_phase=Analysis & Decomposition` | Orchestrator is inspecting requirements, code, dependencies and risks and preparing child assignments | Orchestrator | Parent contract and child-task plan are ready |
| `Ready for Assignment` | child card in `ready` | A child task is fully specified (seeded via `tools/seed_tasks.py`, specified out of triage) | Orchestrator | Orchestrator assigns a named primary owner (set at creation via `--assignee`) |
| `Assigned` | child card in `ready` with assignee | A named agent has received an explicit dispatch; manual gate `hermes kanban dispatch --max 1` starts it | Orchestrator | Dispatcher spawns the worker |
| `In Progress` | child card in `running` | Assigned agent is actively executing the bounded task | Assigned agent may update own card | Required output is ready for handoff, or a blocker is raised |
| `Agent Handoff` | child card in `review` (worker ran `request-review`) | Agent has submitted artifacts, changed-file list and evidence | Assigned worker | Orchestrator validates handoff completeness |
| `Integration` | parent card in `todo`, `parent_phase=Integration` | Orchestrator coordinates integration of completed child work | Orchestrator | Integrated change is ready for verification |
| `QA Verification` | child card in `ready`/`running` assigned to QA; parent `parent_phase=QA Verification` | Independent QA executes the approved test plan | Orchestrator assigns QA; QA reports result | PASS or documented findings |
| `Acceptance` | parent card in `todo`, `parent_phase=Acceptance` | Orchestrator checks all parent-level completion conditions and required human approvals | Orchestrator / project owner | All DoD conditions met |
| `Done` | card in `done` | Child accepted, or parent plan item complete and source plan completion marker updated | Orchestrator after approvals | Terminal state |

`blocked` is a Hermes overlay status, not a normal phase: it preserves the previous phase and requires a blocker record. `archived` hides a card and requires explicit project-owner approval. `Cancelled` is allowed only after an explicit project-owner decision (recorded as blocked+archived with an owner-approval comment, or via `edit` recovery fields).

Worker completion contract: a worker submits handoff with `request-review` and never runs `complete` on its own card. Only the Orchestrator moves a card to `done` after verifying the actual diff and evidence; `request-changes` returns the card to `ready`/`todo` still assigned to the worker.

Per project policy (commit 1441359) there is no mandatory agent-review lane. The `review` status is the normal handoff state; an independent code-reviewer pass is an on-demand assignment for high-risk changes (reassign to `code-reviewer`, then dispatch).

## 3. Parent and child cards

Use two levels:

- **Parent card:** mirrors one exact top-level item from `docs/plan/sprints_v2_14.md`. It represents the overall plan item and remains the single active parent.
- **Child assignment card:** represents a bounded piece of work assigned to one named agent (implementation, design, migration, QA, review, documentation, etc.).

The parent card is never assigned to a pool of agents. It is owned by the Orchestrator. Each child card has exactly one `Primary Owner`; supporting agents are advisory and do not share accountability.

Do not create an Epic/feature hierarchy unless the source plan item is genuinely large enough to justify it. Keep decomposition shallow and traceable.

## 4. WIP limits

Initial limits:

| Scope | Initial limit |
|---|---:|
| Active top-level sprint-plan parent | 1 |
| Active implementation assignment per worker | 1 |
| Active review assignment per reviewer | 1 |
| Active QA execution assignment per QA agent | 1 |
| Parent child cards in `In Progress` | 3 total, unless Orchestrator records a reason to use fewer; raising this requires explicit rationale |
| Expedite work | 0 by default; owner approval required, and it must not bypass the active parent silently |

These are guardrails, not performance targets. The Orchestrator may lower WIP. Raising WIP requires a recorded reason and must not violate the one-parent-item rule.

## 5. Priority and class of service

The source sprint order is the default priority order. Agents do not reprioritize work.

Use labels for risk/handling, not to bypass sequence:

- `STANDARD` — normal work in source-plan order.
- `FIXED_DATE` — an explicitly approved external date; include the date and source.
- `EXPEDITE` — a critical issue requiring project-owner approval; never used as a self-assigned shortcut.
- `RESEARCH` — a bounded investigation with an explicit question, timebox/effort bound and expected recommendation.

## 6. Card fields

Every parent card must contain:

- Parent Plan Item ID;
- exact source path, sprint heading and task label;
- source plan commit/version or selection timestamp;
- source wording / acceptance criteria reference;
- spec and ADR references;
- parent owner (`00-tech-lead-orchestrator`);
- current status and blocker state;
- child assignment links;
- decision log;
- parent Definition of Done and final evidence.

Every child card must contain:

- Assignment ID and Parent Plan Item ID;
- exact primary owner agent ID;
- supporting agents, if any;
- objective, in-scope and out-of-scope;
- allowed paths and forbidden paths;
- predecessor/dependency IDs;
- approved contract references;
- acceptance criteria;
- verification commands and expected artifacts;
- `review_required` flag when the plan task carries the 🔍 line-by-line review mark (owner review must be recorded on the card before Done);
- status, started/updated timestamps;
- handoff and findings links.

## 7. Transition permissions

| Transition/action | Allowed actor |
|---|---|
| Select parent from sprint plan | Orchestrator only |
| Create/decompose parent into children | Orchestrator only |
| Assign/reassign primary owner | Orchestrator only |
| `ready` → `running` (start work) | Dispatcher via manual `hermes kanban dispatch --max 1`, triggered by Orchestrator |
| `running` → `review` (handoff) | Assigned worker via `hermes kanban request-review <id>` |
| Raise/clear own blocker | Assigned worker may raise (`block`); Orchestrator clears (`unblock`) after verifying resolution |
| QA result / review result | Assigned QA/reviewer writes result; cannot self-approve implementation |
| `review` → `done` (accept) / `review` → `ready|todo` (changes) | Orchestrator only (`complete` / `request-changes`) after verifying the actual diff and evidence |
| Parent `done` transition | Orchestrator, with human approval where required |
| Change sprint item wording/order/scope | Project owner only |
| Mark sprint checkbox complete | Orchestrator after parent DoD |
| Archive any card | Project owner approval required (destructive to board visibility) |

If the board tool does not support granular permissions, enforce these rules through agent prompts, tool wrappers and Orchestrator review. Do not treat the UI's ability to drag a card as authorization.

## 8. WIP and aging alerts

The Orchestrator checks at least:

- one active parent only;
- no worker has more than one active implementation assignment;
- all `Assigned` cards have an explicit owner and dispatch;
- `In Progress` cards have recent progress or a blocker;
- handoffs have a next action and owner;
- blockers have owner, next action and decision request;
- no parent is marked `Done` while child cards or required checks remain open.

Alert thresholds should be configured after observing real cycle times. Do not fabricate universal deadlines. An aging card triggers investigation, not an automatic reassignment.

## 9. Source of truth and synchronization

- Sprint item wording/order: sprint plan file.
- Architecture and business requirements: v2.14 specification plus accepted ADRs.
- Live execution status/ownership/evidence: Kanban board.
- Implementation truth: repository and test/CI outputs.
- Decisions/approvals: board decision log and linked ADR/approval record.

When sources disagree, stop the affected work and escalate; do not silently overwrite one source with another.
