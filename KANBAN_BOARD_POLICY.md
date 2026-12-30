# Kanban Board Policy

## 1. Board purpose

The Kanban board is the live execution ledger for the single active sprint-plan item. It is not a self-service task marketplace. Only the Orchestrator selects work from the sprint plan and assigns it to agents.

## 2. Recommended columns

| Column | Meaning | Entry authority | Exit condition |
|---|---|---|---|
| `Selected` | One top-level plan item has been selected from the canonical sprint file | Orchestrator | Source reference and initial scope recorded |
| `Analysis & Decomposition` | Orchestrator is inspecting requirements, code, dependencies and risks and preparing child assignments | Orchestrator | Parent contract and child-task plan are ready |
| `Ready for Assignment` | A child task is fully specified and can be assigned | Orchestrator | Orchestrator assigns a named primary owner |
| `Assigned` | A named agent has received an explicit dispatch | Orchestrator | Agent acknowledges and starts, or reports a blocker |
| `In Progress` | Assigned agent is actively executing the bounded task | Assigned agent may update own card | Required output is ready for handoff, or a blocker is raised |
| `Agent Handoff` | Agent has submitted artifacts, changed-file list and evidence | Assigned agent | Orchestrator validates handoff completeness |
| `Integration` | Orchestrator coordinates integration of completed child work | Orchestrator | Integrated change is ready for verification |
| `QA Verification` | Independent QA executes the approved test plan | Orchestrator assigns QA; QA reports result | PASS or documented findings |
| `Code Review` | Independent reviewer examines the change and evidence | Orchestrator assigns reviewer; reviewer reports result | APPROVE or documented findings |
| `Acceptance` | Orchestrator checks all parent-level completion conditions and required human approvals | Orchestrator / project owner | All DoD conditions met |
| `Done` | Parent plan item is complete and source plan completion marker may be updated | Orchestrator after approvals | Terminal state |

`BLOCKED` is an overlay/flag, not a normal workflow column. It preserves the card's last active column and requires a blocker record. `Cancelled` is allowed only after an explicit project-owner decision.

A single Kanban product may use different visual names, but the semantics and permission model must remain equivalent.

## 3. Parent and child cards

Use two levels:

- **Parent card:** mirrors one exact top-level item from `docs1/plan/sprints_v2_14.md`. It represents the overall plan item and remains the single active parent.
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
- status, started/updated timestamps;
- handoff and findings links.

## 7. Transition permissions

| Transition/action | Allowed actor |
|---|---|
| Select parent from sprint plan | Orchestrator only |
| Create/decompose parent into children | Orchestrator only |
| Assign/reassign primary owner | Orchestrator only |
| `Assigned` → `In Progress` | Assigned worker |
| `In Progress` → `Agent Handoff` | Assigned worker |
| Raise/clear own blocker | Assigned worker may raise; Orchestrator clears after verifying resolution |
| QA result / review result | Assigned QA/reviewer writes result; cannot self-approve implementation |
| `Integration`, `Acceptance`, `Done` | Orchestrator, with human approval where required |
| Change sprint item wording/order/scope | Project owner only |
| Mark sprint checkbox complete | Orchestrator after parent DoD |

If the board tool does not support granular permissions, enforce these rules through agent prompts, tool wrappers and Orchestrator review. Do not treat the UI's ability to drag a card as authorization.

## 8. WIP and aging alerts

The Orchestrator checks at least:

- one active parent only;
- no worker has more than one active implementation assignment;
- all `Assigned` cards have an explicit owner and dispatch;
- `In Progress` cards have recent progress or a blocker;
- handoffs have a reviewer/next action;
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
