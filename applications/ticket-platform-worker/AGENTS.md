# Worker Application Instructions

- Own runtime wiring for Temporal workers, Workflow/Activity registration, durable command dispatch, required relays, webhook Inbox processing, and reconciliation scheduling.
- The Worker application does not own Booking, Inventory, Payment, Ticketing, or Catalog business tables.
- Workflow definitions remain separate from Activities. Workflow code must be deterministic and must not access JPA, repositories, network clients, or wall-clock APIs directly.
- Activities call owning modules through application services/contracts.
- Preserve stable Workflow IDs, command ordering, leases, idempotent dispatch, and retry semantics.
- The MVP Payment-to-Booking result relay and Workflow Signal path must not be replaced by Kafka.
- Expose queue lag, oldest outbox age, workflow/activity failure, and worker health metrics.
- Implement graceful shutdown: stop accepting new work and allow safe completion/reattempt of in-flight work.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
