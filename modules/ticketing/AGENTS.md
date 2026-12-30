# Ticketing Module Instructions

- Ticketing owns ticket issuance, ticket records, QR/token verification, ticket lifecycle, validation logs, and Ticketing idempotency.
- Issue only after the owning workflow confirms required Payment capture and Inventory `SOLD` state. Do not infer success from a timeout.
- Use stable `ticketIssuanceId` and `bookingItemUnitId`; retries must not produce a second ticket.
- Enforce one active ticket per reserved seat and one ticket per GA booking item unit through database uniqueness constraints.
- Keep QR/token data unpredictable; never embed personal or payment data. Store a token hash or approved signed-token reference, with key rotation/revocation if signatures are used.
- Validation is an atomic `ISSUED -> USED` transition; at most one concurrent scanner may receive `ACCEPTED`.
- Refund/cancel operations must respect ticket state. A `USED` ticket is not automatically refundable under MVP rules.
- Do not access Booking, Payment, or Inventory persistence directly.

## Kanban assignment rule

This directory-level instruction does not grant task-selection authority. Only `00-tech-lead-orchestrator` selects the next item from `docs1/plan/sprints_v2_14.md` and assigns work. Agents may edit this area only when their direct assignment names the relevant paths. Never self-assign from the Kanban board or change sprint-plan order/scope/completion markers. Follow the root `SPRINT_PLAN_EXECUTION_POLICY.md` and `KANBAN_BOARD_POLICY.md`.
