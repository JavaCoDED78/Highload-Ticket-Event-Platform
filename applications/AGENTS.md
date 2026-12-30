# Application Runtime Instructions

Applies to API and Worker applications. Read the root `AGENTS.md` first.

- Applications are composition/runtime layers, not owners of domain persistence.
- API Application wires REST adapters, authentication/security, public module APIs, and runtime configuration.
- Worker Application wires Temporal workers, Activities, command dispatchers, Payment relay, webhook processing, and reconciliation jobs as specified.
- Applications may depend on public module APIs and required adapters, but never on module repositories or JPA entities.
- Keep configuration and wiring explicit. Do not move business rules from modules into application bootstrap code.
- Keep API and Worker deployable as separate runtime roles; do not split bounded contexts into services without an approved ADR.
- Ensure graceful shutdown, readiness/liveness, trace propagation, and bounded concurrency.
- Keep environment-specific secrets outside source control.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
