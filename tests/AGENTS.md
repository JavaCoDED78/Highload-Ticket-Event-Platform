# Test Suite Instructions

- Organize test coverage by unit, module/integration, end-to-end, performance, and fault/chaos scope as appropriate.
- Use PostgreSQL Testcontainers for PostgreSQL-specific behavior; H2 is not an acceptable substitute for locking, constraints, transaction isolation, or SQL semantics.
- Test public module contracts and forbidden dependencies, not only private implementation details.
- Required race scenarios include seat contention, GA capacity, hold expiry vs allocation, duplicate reserve, duplicate/out-of-order webhook, unknown capture, Ticketing outage after capture, Temporal crash after Activity, duplicate ticket scan, refund/validation race, and reconciliation double-claim.
- k6 tests must state the workload profile, data shape, runtime configuration, throughput, p50/p95/p99, error rate, and correctness outcomes.
- Mark environment-dependent tests clearly; do not report skipped or unrun tests as passed.
- Do not weaken a test to make implementation pass without explicit review and an explanation of the changed invariant/assumption.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
