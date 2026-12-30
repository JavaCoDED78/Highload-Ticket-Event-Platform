# Database / Migration Task

## Metadata
- **Task ID:** `DB-<number>`
- **Module/schema owner:** <module>
- **Primary owner:** `04-database-engineer`
- **Consumers:** <application/module contracts>
- **Specification/ADR references:** <references>

## 1. Purpose
<Why is the schema/query change required?>

## 2. Current schema and data
<Relevant tables, constraints, indexes, row volumes if known, migration baseline.>

## 3. Proposed change
- Tables/columns/constraints:
- Indexes and query patterns:
- Ownership boundary:
- Transaction/isolation/locking semantics:
- Data backfill/default strategy:

## 4. Invariant protection
<Describe how DB constraints/atomic SQL enforce correctness under concurrency.>

## 5. Migration safety
- **Forward compatibility:** <old app/new schema>
- **Backward compatibility:** <new app/old schema>
- **Backfill:** <batching/checkpoint/locking>
- **Expand/contract:** <steps>
- **Rollback:** <safe rollback or forward-fix only; do not assume destructive rollback>
- **Data loss risk:** <explicit assessment>

## 6. SQL and performance
- Critical queries:
- Expected access path:
- Index rationale:
- Lock contention/deadlock risk:
- EXPLAIN evidence:

## 7. Tests
- [ ] Migration from empty PostgreSQL database
- [ ] Migration from previous schema version
- [ ] Constraint and repository tests
- [ ] Concurrent transaction tests
- [ ] Idempotency tests
- [ ] Query-plan/performance check when relevant
- [ ] Testcontainers used for PostgreSQL-specific behavior

## 8. Acceptance criteria
- [ ] Module ownership is preserved.
- [ ] Migration is repeatable and compatible with rollout strategy.
- [ ] Required invariants are enforced by transaction/constraints.
- [ ] No unapproved cross-module access exists.
- [ ] Tests and observed results are recorded.
