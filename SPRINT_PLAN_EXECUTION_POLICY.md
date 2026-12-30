# Sprint Plan Execution Policy

**Canonical source plan:** `docs/plan/sprints_v2_14.md`  
**Architecture baseline:** Technical Specification v2.14

## 1. Purpose and authority

The sprint plan is the ordered source backlog for implementation work. The Kanban board is the execution-control view. The two have different responsibilities:

- `docs/plan/sprints_v2_14.md` defines the planned work, its wording, grouping and order.
- The Kanban board records the currently selected plan item, decomposition, assignment, execution state, evidence, blockers and acceptance.
- The approved v2.14 specification and accepted ADRs define architecture and correctness constraints.

The board must not become an independently curated competing backlog. Do not create speculative work items that are not traceable to a plan item or explicitly approved project-owner request.

## 2. Exclusive selection authority

Only `00-tech-lead-orchestrator` may:

1. Read the sprint plan to determine which item is next.
2. Select/pull a top-level plan item into active execution.
3. Interpret the selected item and create its parent Kanban card.
4. Decompose it into implementation and verification subtasks.
5. Assign a specific primary worker/agent to each subtask.
6. Reassign work or change its scope, priority, sequence or acceptance criteria.
7. Decide that the parent plan item is ready for final acceptance and closure.

No other agent may self-select, claim, reserve, pull, reorder or start a plan item. A worker acts only after receiving an explicit assignment from the Orchestrator.

Workers must not scan the sprint plan for their next task, choose a task because it matches their skills, or treat an unassigned board card as permission to start work.

## 3. Strict one-parent-item-at-a-time rule

By default, there may be only **one active top-level sprint-plan item** at a time.

The execution sequence is:

1. Find the first not-completed actionable item in the plan's defined order.
2. Select it and move it into Orchestrator Analysis.
3. Inspect its requirements, specification references, ADRs, repository state and dependencies.
4. Decompose it into bounded subtasks and assign each subtask to a named agent.
5. Complete implementation, integration, verification and acceptance for that parent item.
6. Mark the source plan item complete only after its Definition of Done is met.
7. Only then select the next item in the plan.

Do not silently skip an item because it is difficult, inconvenient, blocked or appears lower priority. If the active item cannot proceed, set it to `BLOCKED` and request a decision. The project owner may explicitly authorize a skip, deferment or reorder; record that decision in the parent card and, where appropriate, an ADR or plan change.

## 4. Controlled parallelism inside the active item

The one-at-a-time rule applies to top-level items from the sprint plan. It does not forbid parallel work inside the one active parent item.

The Orchestrator may dispatch multiple child assignments under the same parent only when all of the following are true:

- Their scopes and acceptance criteria are clear.
- Shared API, domain, database, event and workflow contracts are approved/frozen before dependent implementation begins.
- File ownership/write sets do not overlap.
- Dependencies are recorded and satisfied.
- Each child has exactly one primary owner.
- The Orchestrator has a clear integration order.

If any condition is not met, serialize the work. Parallelism is a deliberate Orchestrator decision, never a worker decision.

## 5. Plan item identity and traceability

Every parent card must preserve an exact reference to the source plan:

- source path: `docs/plan/sprints_v2_14.md`;
- sprint heading;
- exact task label/number as written in the file;
- source line range or a short exact quoted heading/task label;
- plan version/commit SHA when available;
- current completion marker as observed at selection time.

If the source item has no stable identifier, the Orchestrator creates a tracking ID such as `PLAN-S07-ITEM-03`. This ID is a tracking identifier only; it must not replace or rewrite the source plan's wording.

Every child card must include `Parent Plan Item ID`. Child work must not become detached from the source plan item.

## 6. Source plan changes and completion markers

Workers must never edit, reorder, renumber or mark sprint-plan items complete.

The Orchestrator may update a completion checkbox/marker only after:

- all required child tasks are complete;
- required tests and verification evidence are attached;
- blocking findings are closed;
- required human approvals have been obtained;
- the parent Definition of Done is satisfied.

Changing task wording, scope, sequence, acceptance criteria or sprint membership requires explicit project-owner approval. Do not silently rewrite the plan to fit an implementation.

If the plan file changes while an item is active, the Orchestrator compares the new version with the selected card, records the change and resolves its impact before proceeding. Workers continue against the last explicitly dispatched task contract until the Orchestrator issues an updated assignment.

## 7. How workers receive tasks

A worker receives a direct, explicit assignment containing:

- assignment ID and parent plan item ID;
- worker role and primary-owner designation;
- exact objective and bounded scope;
- specification/ADR/repository references;
- exact allowed and forbidden file paths;
- dependencies and frozen contracts;
- acceptance criteria and verification commands;
- expected artifacts and handoff format;
- permitted board transitions;
- any deadline or priority that was explicitly approved.

A worker may ask the Orchestrator to clarify or re-scope a task. It must not expand its own scope or create new assignments.

## 8. Worker discoveries outside scope

If a worker discovers a defect, missing prerequisite, architecture conflict, security issue or useful follow-up outside its assignment:

1. Do not silently fix it unless it is necessary and within the assigned scope.
2. Record a concise finding with evidence and impact.
3. Notify the Orchestrator.
4. The Orchestrator decides whether to add it to the current parent, create a follow-up tied to an approved plan item, or request project-owner approval for a plan change.

Critical safety or correctness hazards must be reported immediately, even when outside scope.

## 9. Blocked item policy

A blocked parent item stops progression to the next sprint-plan item by default. The Orchestrator records the blocker, owner, evidence, next action and decision needed. Only the project owner may authorize bypassing the blocked item or changing the sequence.

A blocked child subtask blocks only its dependent child tasks. The Orchestrator may continue independent child tasks under the same parent if their scopes are safe and the top-level plan item remains the active item.

## 10. Non-negotiable rule

**The Orchestrator owns selection and assignment. Workers own execution of explicitly assigned subtasks. The sprint plan owns task order. The specification and accepted ADRs own system requirements. The Kanban board owns execution visibility.**
