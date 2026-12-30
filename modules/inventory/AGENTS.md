# Inventory Module Instructions

- Inventory is the sole owner of seat state, GA capacity, reservation records, hold expiry/release, allocation, sale confirmation, and inventory-specific idempotency. PostgreSQL is authoritative.
- Preserve distinct states `AVAILABLE`, `HELD`, `ALLOCATED`, `SOLD`, and `BLOCKED`.
- Reserved Seating: enforce at most one active owner per `(eventId, seatId)`.
- General Admission: maintain capacity invariants per `(eventId, ticketTypeId)` and never oversell.
- Implement state changes as atomic conditional updates or correctly ordered locks; do not use a read-then-save race.
- Use stable `reservationId` and `bookingId`; repeated compatible calls return the original result and mismatched payloads conflict.
- Expiry timestamp alone does not release capacity. Release requires a committed Inventory transaction. Use database time for expiry comparisons.
- If capture is unknown, preserve `ALLOCATED`; never free the resource by timeout assumption.
- Do not read Booking or Payment tables directly.
- Test hot-seat contention, GA capacity contention, hold/allocate/expiry races, late hold after release, duplicate commands, and delayed sweeper behavior with PostgreSQL Testcontainers.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
