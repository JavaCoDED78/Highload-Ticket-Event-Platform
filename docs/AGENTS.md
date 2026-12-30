# Documentation Instructions

- Documentation must describe implemented and approved behavior, not aspirations presented as facts.
- Link every architectural claim to the relevant approved ADR/specification section where practical.
- Update docs in the same change as API, schema, event, state-machine, failure-handling, or operational behavior changes.
- ADRs record context, decision, alternatives, consequences, status, and approval. Do not backdate or silently rewrite accepted decisions.
- Runbooks must include detection signals, impact, safe automated behavior, operator steps, escalation, and recovery verification.
- Diagrams must match actual contracts and transition rules. Label illustrative/unapproved designs explicitly.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
