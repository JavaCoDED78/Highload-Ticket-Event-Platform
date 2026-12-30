# Shared Technical Libraries Instructions

- Shared libraries are for technical infrastructure only: security support, observability, event envelope utilities, and test support are examples from the specification.
- Extract code only when at least two modules have a real, compatible reuse case.
- Do not centralize domain rules, shared business services, shared JPA entities, cross-module repositories, or a universal idempotency database/table.
- Keep dependencies minimal and versions aligned with the central version catalog/BOM.
- Changes to a shared library require checking all consumers and running their relevant tests.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
