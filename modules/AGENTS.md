# Domain Module Instructions

Applies to all bounded-context modules. Read root instructions before editing.

- Each module owns its domain model, application use cases, persistence, schema, migrations, and Outbox/Inbox records required by its use cases.
- Expose typed public application interfaces/ports and stable command/result DTOs.
- Keep `domain`, `application`, `persistence`, `adapter`, and `messaging` concerns separated according to actual needs; do not create empty abstractions.
- `domain` must not depend on Spring, JPA, REST, Temporal, or messaging.
- Never import another module's persistence package or entity. Never query another module's tables.
- Persist domain changes and the module's Outbox event in one local transaction.
- Keep transactions local. Do not call PSP or perform long-running/network work inside a database transaction.
- Add tests at the module's public boundary as well as unit tests for domain rules.
- Changes to public contracts, ownership, or state transitions require Tech Lead approval and usually an ADR.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
