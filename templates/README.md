> **Kanban rule:** Use `templates/kanban/parent-sprint-task.md` and `worker-assignment.md` for the execution hierarchy. The engineering task templates below describe technical contents of an assigned child task; they do not authorize work or task selection.

# Task and Review Templates

Use the smallest template that fully describes the work. Every task must identify a single accountable owner, allowed write set, relevant specification/ADR references, invariants, validation, and Definition of Done.

Templates:

- `tasks/feature.md` — new vertical feature.
- `tasks/bugfix.md` — reproducible defect.
- `tasks/architecture.md` — design/ADR work.
- `tasks/database-change.md` — schema, migration, or query change.
- `tasks/temporal-workflow.md` — Workflow/Activity change.
- `tasks/test-plan.md` — independent test work.
- `tasks/security-review.md` — threat/security assessment.
- `tasks/performance-test.md` — k6/benchmark work.
- `handoff.md` — agent-to-agent transfer.
- `code-review.md` — independent review report (on demand; not a mandatory pipeline gate).
- `adr.md` — architecture decision record.

Do not leave a placeholder as an implicit decision. Mark unknowns as `OPEN` and identify who must decide them.
