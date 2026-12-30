# Infrastructure Instructions

- Infrastructure assets must match the approved release stage. MVP infrastructure is intentionally small; Kafka, Debezium, schema registry, Redis, ClickHouse, and Kubernetes belong to later stages as defined by the specification.
- Keep local Compose profiles focused on dependencies required by the current task.
- Never commit credentials, private keys, production connection strings, or real payment secrets. Use local placeholders and secret-management integration.
- Document ports, health checks, persistence, startup order, and cleanup for local dependencies.
- Keep API and Worker runtime roles independently runnable/configurable.
- Changes to deployment topology, backup/restore, failover, RPO/RTO, or production exposure require an ADR and project-owner approval.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
