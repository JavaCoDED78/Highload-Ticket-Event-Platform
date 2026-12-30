# Booking Module Instructions

- Booking owns order/checkout state, booking items/units, price snapshot, idempotency at the Booking boundary, status history, durable Temporal command outbox, and MVP Fraud rules.
- Persist `bookingId` and stable `reservationId` before the first Inventory call.
- The Booking Workflow is the orchestration authority for the purchase saga; Temporal history does not replace Booking's business state.
- Use durable command outbox entries for Workflow start and signals. Dispatch commands in per-booking order and deduplicate by `command_id`.
- Pay/cancel races must be serialized by aggregate version and workflow arbitration rules.
- Booking becomes `CONFIRMED` only after confirmed capture, Inventory `SOLD`, and issuance of all units.
- Do not free `ALLOCATED` when capture is unknown. Do not regard a client redirect or return page as proof of payment.
- Refund after `CONFIRMED` uses the separate `RefundWorkflow` as specified.
- MVP Fraud is a bounded-time rule engine with `ALLOW`, `REVIEW`, and `DENY`; behavior on timeout/unavailability must follow an explicit policy.
- Do not access Inventory, Payment, Catalog, or Ticketing persistence directly.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
