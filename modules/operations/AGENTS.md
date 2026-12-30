# Operations Module Instructions

- Operations is an administrative/read orchestration boundary for reconciliation cases, operator visibility, authorization, audit, and four-eyes controls.
- It does not own or directly mutate Catalog, Inventory, Booking, Payment, or Ticketing business tables.
- Reconciliation workers detect inconsistencies; corrective commands execute through the public API of the owning module.
- Each case must identify aggregate, owner, severity, attempts, next action, resolution reference, and audit context.
- Protect case processing with lease/optimistic lock so concurrent workers/operators cannot perform the same action twice.
- Manual financial adjustments require reason, actor identity, audit trail, and the required separate approver in production.
- An open case does not justify releasing `ALLOCATED` inventory while capture is unknown.
- Keep automated checks running when a case enters manual review.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
