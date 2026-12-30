# Contract Instructions

- Store external API contracts under `contracts/openapi/` and versioned event contracts under `contracts/events/<context>/v1/` as defined by the repository structure.
- Protobuf service contracts under `contracts/proto/<context>/v1/` are introduced only when a bounded context is actually extracted into a separate service and an ADR approves it.
- Never change a public contract silently. Describe compatibility impact and update producers, consumers, examples, tests, and documentation.
- Every event must have a clear owner, stable event identity, aggregate identity/version, event type, schema version, occurrence timestamp, and trace context as required by the event envelope.
- Consumers must tolerate at-least-once delivery and be idempotent.
- Validate OpenAPI/schema contracts in CI. After service extraction, run Protobuf lint and breaking-change checks.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
