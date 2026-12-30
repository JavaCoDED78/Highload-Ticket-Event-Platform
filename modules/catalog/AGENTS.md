# Catalog Module Instructions

- Own events, venues/catalog venue configuration, event descriptions, published pricing/offers, organizer ownership permissions, publication/cancellation state, and Catalog read models.
- Catalog owns descriptive event data, not the live count or authoritative state of available tickets. Query Inventory for dynamic availability.
- Publish inventory configuration/offers to Inventory using the approved versioned, idempotent contract `(eventId, version)`.
- Move an event to `ON_SALE` only after Inventory confirms successful initialization.
- Preserve offer version snapshots so existing holds retain their accepted price.
- Enforce organizer resource-level authorization in addition to Keycloak role/scope checks.
- Cache only read projections; cache failure must not corrupt Catalog data or block core writes. Use Caffeine first; Redis requires measured justification and release approval.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
