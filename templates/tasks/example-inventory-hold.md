> **Kanban note:** This is an illustrative engineering child-task example, not a claim that this exact item exists in `docs/plan/sprints_v2_14.md`. It may be activated only if the Orchestrator selects a matching source-plan item and directly assigns it.

# Example Feature Task — Reserved Seating Inventory Hold

> This is a worked example for training the agent team. Replace illustrative paths and ADR references with repository evidence before dispatch.

## Metadata
- **Task ID:** `TASK-INV-001`
- **Title:** Implement idempotent Reserved Seating hold
- **Status:** `ANALYSIS`
- **Primary owner:** `02-backend-engineer` (only after direct Orchestrator dispatch and design approval)
- **Supporting agents:** `01-domain-system-architect`, `04-database-engineer`, `05-qa-test-engineer`, `06-code-reviewer`
- **Optional specialist:** `09-performance-engineer` after correctness gates pass
- **Target release:** `MVP`
- **Specification references:** v2.14 sections covering Inventory, Booking/Hold invariants, persistence, concurrency, and testing
- **ADR references:** Applicable approved Inventory/idempotency ADRs; identify exact IDs from the repository

## 1. Goal

Provide an Inventory-owned application operation that creates a temporary hold for a requested set of Reserved Seating seats without allowing two active reservations to own the same seat.

## 2. Current behavior and context

The Tech Lead must inspect the current Inventory module, public application API, schema/migrations, persistence conventions, idempotency support, tests and ADRs before this task becomes READY.

## 3. Scope

### In scope
- Inventory-owned application contract for creating a Reserved Seating hold.
- Stable `reservationId` and `bookingId` association.
- Inventory-owned persistence and migrations required by the accepted design.
- Atomic acquisition of the requested seat set and transition to `HELD`.
- Hold expiry metadata using database-time semantics.
- Idempotent replay of the same command.
- Conflict behavior for reuse of an identity with a different request payload.
- Release-before-hold behavior required by the established command model.
- PostgreSQL integration and concurrency tests.

### Out of scope
- Payment authorization/capture, Booking Workflow orchestration, Ticket Issuance.
- Redis, Kafka, Debezium or new infrastructure.
- Service extraction or topology changes.
- General Admission unless the Architect explicitly identifies a shared implementation dependency and the Tech Lead approves the scope change.

## 4. Design and contracts

Agent 01 must confirm the exact public application contract, DTOs, idempotency scope, identity reuse semantics, concurrency strategy, transaction boundary, expiry semantics, release-before-delayed-hold behavior and domain error mapping. No implementation agent may independently invent or alter these decisions.

## 5. Business invariants

- A seat has no more than one active reservation owner.
- The requested seat set is atomic unless the approved contract explicitly defines partial success.
- Same command identity + same payload does not create a second business effect.
- Same identity + different payload returns a conflict without a new side effect.
- Seat acquisition depends on a conditional state transition, not an application-side read-then-save race.
- Hold expiry uses approved database-time semantics.
- A delayed hold must not resurrect a reservation already released/cancelled under the same identity.
- No cross-module SQL, repository or entity access is allowed.

## 6. Acceptance criteria

1. A valid request for available seats creates one Inventory reservation and moves all requested seats to `HELD`.
2. A request containing an unavailable/ineligible seat fails according to the approved contract and leaves no partial reservation.
3. Two concurrent requests for the same seat result in at most one successful hold.
4. Concurrent overlapping seat sets cannot create duplicate ownership or unexpected partial holds.
5. Repeating the same command identity and payload returns the established result and creates no additional hold.
6. Reusing the same identity with a different request hash returns a conflict and causes no mutation.
7. A delayed hold after a prior release under the same reservation identity does not recreate the hold.
8. A failed transaction leaves no partial state changes.
9. PostgreSQL Testcontainers proves database constraints, locking and transaction behavior; H2 is not used as a substitute.
10. Module boundary tests pass; no other module's persistence package is imported.
11. Migration tests pass from an empty database and the previous schema version.
12. Documentation and contract tests are updated where applicable.

## 7. File ownership

The Tech Lead must inspect the repository and replace these path families with exact paths before dispatch.

| Path family | Owner |
|---|---|
| Inventory public API/application DTOs | Backend Engineer, after contract freeze |
| Inventory domain logic | Backend Engineer, guided by approved design |
| Inventory persistence/migrations | Database Engineer |
| Inventory tests | QA owns test design; exact file ownership agreed before edits |
| ADR proposal | Architect authors; project owner approves; Documentation Agent records accepted decision |

No two agents may edit the same file concurrently.

## 8. Validation plan

- [ ] Domain unit tests for allowed/forbidden transitions.
- [ ] PostgreSQL Testcontainers tests for atomicity, constraints and idempotency.
- [ ] Concurrency tests for same-seat and overlapping-seat requests.
- [ ] Release-before-delayed-hold test.
- [ ] Migration tests from empty and previous schema.
- [ ] Application contract and module boundary tests.
- [ ] ArchUnit/dependency checks.
- [ ] k6 only after correctness gates pass and if performance targets are in scope.
- [ ] Documentation update.

## 9. Required handoffs

- Architect → Tech Lead: approved design/contract and open decisions.
- Database → Backend/Tech Lead: migration/persistence handoff and verification.
- Backend → QA: implementation handoff using `templates/handoff.md`.
- QA → Tech Lead: independent test conclusion with evidence and reproducible findings.
- Reviewer → Tech Lead: review status and file/line-specific findings.
- Tech Lead → Project Owner: acceptance report and any required approval.

## 10. Definition of Done

All acceptance criteria are verified; required migrations and contracts are tested; QA has a recorded conclusion; Code Review (when assigned) has no blocking findings; documentation is updated; unrun checks and limitations are disclosed; required project-owner approvals are recorded.
