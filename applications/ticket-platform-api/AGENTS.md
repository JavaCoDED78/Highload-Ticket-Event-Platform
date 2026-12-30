# API Application Instructions

- Own external REST runtime wiring, security integration, request context/correlation IDs, and API-level configuration.
- Keep controllers/adapters thin: validate request, establish authenticated context, call a public application contract, map the result.
- Do not implement domain state transitions, reservation algorithms, payment logic, or direct database queries here.
- Do not depend on repositories, persistence packages, or JPA entities from domain modules.
- Each mutating operation must preserve the owning module's idempotency semantics and resource-level authorization.
- Do not treat a client redirect/return page as authoritative payment confirmation.
- PSP webhook signature verification and durable Inbox ownership belong to Payment; the API runtime only routes/wires the adapter.
- Keep OpenAPI contracts synchronized with API behavior and domain errors.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
