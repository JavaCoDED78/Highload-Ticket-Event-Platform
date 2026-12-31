# Reserved Seating Purchase — Happy Path Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-01**). The diagram below is derived from the narrative
> of Technical Specification v2.14 §4.2 (the 12-step Reserved Seating
> purchase), with supporting rules from §3.5.1–§3.5.3, §3.5.5, §2.5,
> §3.4.3–§3.4.4, §3.7, §3.8 and §5.1. No purchase code has been
> implemented yet; this file is not evidence of implementation. Only
> the happy path is drawn. Failure, race and recovery paths belong
> to later block 1.5 tasks and to task 1.5-16 (see
> [Unresolved / deferred](#unresolved--deferred)).

## Purpose

Show, in order, every message of a Reserved Seating purchase from
`POST /bookings` to `CONFIRMED`, with every operation ID labelled
on the message that carries it, and with each local commit boundary
marked. This makes the durable Booking creation, the
`workflow_command_outbox` / Dispatcher / Signal path, the
`payment.outbox_events` → Relay → Booking inbox → `PAYMENT_RESULT`
return path (§2.5), and the inventory chain
`AVAILABLE → HELD → ALLOCATED → SOLD` unambiguous for
implementation and architecture review.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks 1.3
  and 1.4, both closed), task 1.5-01: Reserved Seating purchase,
  happy path; done criterion: all operation IDs signed.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.2 (12-step Reserved
  Seating purchase, the spine of this diagram), §3.5.1 (durable
  Booking creation: one transaction with `HOLD_PENDING`, stable
  `reservationId` created before any Inventory call, `START` in
  `workflow_command_outbox`; Dispatcher marks dispatched only after
  Temporal confirms; Fraud Check; hold; `HELD` + price snapshot),
  §3.5.2 (API table: `POST /bookings` → 202, `GET /bookings/{id}`,
  `POST /bookings/{id}/pay` → 202), §3.5.3 (pay requires `HELD`
  with remaining TTL; one transaction for intent +
  `PAY_REQUESTED`; authorize → `HELD → ALLOCATED` → capture →
  `ALLOCATED → SOLD` → issuance; `CONFIRMED` only after `SOLD` and
  issuance of all units), §3.5.5 (stable operation IDs:
  `bookingId`, `reservationId`, `paymentId`, `paymentOperationId`
  separately for authorize/capture, `ticketIssuanceId`), §2.5
  (Payment result returns via `payment.outbox_events` → Worker
  polling Relay → Booking inbox by `eventId` → `PAYMENT_RESULT`
  command → Dispatcher Signal; no `Payment → Booking` dependency;
  Fraud Rule Engine is a Booking-module component with
  `ALLOW/REVIEW/DENY` decisions), §3.4.3/§3.4.4 (inventory chain
  and guards: `reservationId` match, hold still valid,
  `hold_expires_at`), §3.7 (issuance only after confirmed
  conditions; one active ticket per `(eventId, seatId)`; idempotent
  by `ticketIssuanceId`), §3.8 (Fraud `ALLOW` on the happy path),
  §5.1 (Booking statuses).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is the
  inventory authority; `reservationId` durably saved before the
  first Inventory call; `CONFIRMED` only after confirmed capture,
  `SOLD` and issuance; at-least-once + idempotent processing with
  stable operation IDs; critical-path isolation of notifications
  and analytics), §4 (local transaction boundaries; business change
  and Outbox event in the same local transaction), §5 (Temporal
  determinism; side effects in Activities).
- `docs/architecture/risks.md` — no register entry is mapped for
  1.5-01 in `tools/risks_task_map.json` (unmapped). Related entries
  are cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, split by phase for readability;
together they contain every message of the single diagram they
replace, in the same order, with the same operation IDs, guards,
state transitions, `Note`/`activate` commit boundaries and
boundaries (a)–(f). Phase 1 — "Creation, fraud and hold" —
declares exactly 7 participants, in order: `Client`, `API`,
`Booking`, `Dispatcher`, `Workflow`, `FraudCheck`, `Inventory`,
and covers steps 1–7. Phase 2 — "Payment, allocation, sale and
issuance" — declares exactly 8 internal participants, in order:
`Workflow`, `Dispatcher`, `Booking`, `Payment`, `PSP`, `Relay`,
`Inventory`, `Ticketing`, and renders exactly 8 lifelines: no
`Client` or `API` message appears in Phase 2, so no lifeline is
auto-created for them. Its pay entry (step 8) and final poll
(step 16) are preserved as `Note` text over `Booking` instead;
the first Phase 2 arrow after the entry note is the
`PAY_REQUESTED` Signal. The union of the two declared
participant sets is the original 11 participants. `FraudCheck` is
the Booking-module
Fraud Rule Engine (§3.8, §2.5), not an external service. Every
message that carries an operation ID carries that ID in its text.
Each local transaction is marked with a `Note` and an
`activate`/`deactivate` pair; the boundaries are expanded in the
[Commit boundaries](#commit-boundaries) table. No message goes
directly from `Payment` to `Booking` or from `Payment` to
`Workflow` — Payment results return only through `Relay` →
Booking inbox → `PAYMENT_RESULT` → `Dispatcher` (§2.5), and no
Signal is sent directly from REST. Booking statuses shown:
`HOLD_PENDING`, `HELD`, `PAYMENT_PENDING`, `CONFIRMED`.
Inventory states shown: `AVAILABLE`, `HELD`, `ALLOCATED`,
`SOLD`.

### Phase 1 — Creation, fraud and hold (steps 1–7)

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Booking
    participant Dispatcher
    participant Workflow
    participant FraudCheck
    participant Inventory


    Client->>API: POST /bookings (event and seat selection, Idempotency-Key)
    API->>Booking: create booking (event and seat selection, Idempotency-Key)
    activate Booking
    Note over Booking: Commit boundary (a) - ONE local transaction - HOLD_PENDING, bookingId, reservationId BEFORE any Inventory call, request hash, START in workflow_command_outbox (command_id)
    Booking-->>API: 202 (bookingId, reservationId, command_id for START, statusUrl)
    deactivate Booking
    API-->>Client: 202 (bookingId, statusUrl)

    Note over Dispatcher: Reads START (command_id, bookingId) from workflow_command_outbox
    Dispatcher->>Workflow: start WorkflowId=bookingId with REJECT_DUPLICATE (command_id, bookingId)
    Note over Dispatcher: Marks dispatched only after Temporal confirms

    Workflow->>FraudCheck: fraud check (bookingId)
    FraudCheck-->>Workflow: ALLOW (bookingId)

    Workflow->>Inventory: hold (reservationId, bookingId, idempotency key)
    activate Inventory
    Note over Inventory: Commit boundary (e) - ONE local transaction - AVAILABLE to HELD, hold_expires_at set, offer snapshot
    Inventory-->>Workflow: held (reservationId, bookingId)
    deactivate Inventory

    Workflow->>Booking: record HELD and immutable price snapshot (bookingId, reservationId)
    Client->>API: GET /bookings/{id} (bookingId)
    API-->>Client: 200 HELD (bookingId)

```

Phase 1 ends with the poll showing `HELD`. Phase 2 continues from `POST /bookings/{id}/pay`.

### Phase 2 — Payment, allocation, sale and issuance (steps 8–16)

```mermaid
sequenceDiagram
    participant Workflow
    participant Dispatcher
    participant Booking
    participant Payment
    participant PSP
    participant Relay
    participant Inventory
    participant Ticketing

    activate Booking
    Note over Booking: Commit boundary (b) - ONE local transaction - Client calls POST /bookings/{id}/pay (bookingId, Idempotency-Key), Booking commits pay intent + PAY_REQUESTED in workflow_command_outbox (command_id), status PAYMENT_PENDING (paymentId, reservationId)
    deactivate Booking

    Note over Dispatcher: Reads PAY_REQUESTED (command_id, bookingId) from workflow_command_outbox
    Dispatcher->>Workflow: Signal PAY_REQUESTED (command_id, bookingId)
    Note over Workflow: Creates paymentId and paymentOperationId=authorize-1 (bookingId, paymentId, paymentOperationId=authorize-1)

    Workflow->>Payment: authorize (paymentOperationId=authorize-1, paymentId, bookingId, reservationId)
    Payment->>PSP: authorize call (paymentOperationId=authorize-1, paymentId, bookingId)
    PSP-->>Payment: signed webhook / status-inquiry result - authorize success (paymentOperationId=authorize-1, paymentId, bookingId)
    activate Payment
    Note over Payment: Commit boundary (c) - ONE local transaction - authorize result + payment.outbox_events entry (eventId=authorize-result-1)
    deactivate Payment

    Relay->>Payment: poll payment.outbox_events (eventId=authorize-result-1, paymentOperationId=authorize-1)
    Relay->>Booking: deliver payment result to Booking inbox (eventId=authorize-result-1, paymentOperationId=authorize-1, paymentId, bookingId)
    activate Booking
    Note over Booking: Commit boundary (d) - ONE local transaction - inbox dedupe by eventId + PAYMENT_RESULT in workflow_command_outbox (command_id=payment-result-auth-1)
    deactivate Booking
    Note over Dispatcher: Reads PAYMENT_RESULT (command_id=payment-result-auth-1, eventId=authorize-result-1, bookingId)
    Dispatcher->>Workflow: Signal PAYMENT_RESULT (command_id=payment-result-auth-1, eventId=authorize-result-1, paymentOperationId=authorize-1, bookingId)

    Workflow->>Inventory: allocate (reservationId, bookingId, paymentOperationId=authorize-1) - guard authorize success and hold still valid
    activate Inventory
    Note over Inventory: Commit boundary (e) - ONE local transaction - HELD to ALLOCATED on reservationId match
    Inventory-->>Workflow: allocated (reservationId, bookingId)
    deactivate Inventory

    Note over Workflow: Creates paymentOperationId=capture-1, distinct from authorize-1 (bookingId, paymentId, paymentOperationId=capture-1)
    Workflow->>Payment: capture (paymentOperationId=capture-1, paymentId, bookingId, reservationId)
    Payment->>PSP: capture call (paymentOperationId=capture-1, paymentId, bookingId)
    PSP-->>Payment: signed webhook / status-inquiry result - capture success (paymentOperationId=capture-1, paymentId, bookingId)
    activate Payment
    Note over Payment: Commit boundary (c) - ONE local transaction - capture result + payment.outbox_events entry (eventId=capture-result-1)
    deactivate Payment

    Relay->>Payment: poll payment.outbox_events (eventId=capture-result-1, paymentOperationId=capture-1)
    Relay->>Booking: deliver payment result to Booking inbox (eventId=capture-result-1, paymentOperationId=capture-1, paymentId, bookingId)
    activate Booking
    Note over Booking: Commit boundary (d) - ONE local transaction - inbox dedupe by eventId + PAYMENT_RESULT in workflow_command_outbox (command_id=payment-result-cap-1)
    deactivate Booking
    Note over Dispatcher: Reads PAYMENT_RESULT (command_id=payment-result-cap-1, eventId=capture-result-1, bookingId)
    Dispatcher->>Workflow: Signal PAYMENT_RESULT (command_id=payment-result-cap-1, eventId=capture-result-1, paymentOperationId=capture-1, bookingId)

    Workflow->>Inventory: confirmSold (reservationId, bookingId, paymentId, paymentOperationId=capture-1) - only on capture success
    activate Inventory
    Note over Inventory: Commit boundary (e) - ONE local transaction - ALLOCATED to SOLD
    Inventory-->>Workflow: sold (reservationId, bookingId)
    deactivate Inventory

    Workflow->>Ticketing: issueTickets (ticketIssuanceId, bookingId, reservationId, seat eventId and seatId)
    activate Ticketing
    Note over Ticketing: Commit boundary (f) - ONE local transaction - one active ticket per (eventId, seatId), idempotent by ticketIssuanceId
    Ticketing-->>Workflow: issued (ticketIssuanceId, bookingId)
    deactivate Ticketing

    Workflow->>Booking: CONFIRMED (bookingId, reservationId, paymentId, ticketIssuanceId) - only after SOLD and issuance of all units
    Note over Booking: Non-critical Outbox notifications and analytics are fire-and-forget, their failure does not roll back the purchase
    Note over Booking: Final poll GET /bookings/{id} returns 200 CONFIRMED (bookingId) - boundary (f) / terminal state, after SOLD and issuance of all units
```

## Message order

One row per step of the diagram above, in order. Operation IDs
shown in the step are the IDs labelled on that message.

| # | Phase | From → To | Message | Operation IDs / state |
|---|---|---|---|---|
| 1 | 1 | Client → API | `POST /bookings` with event/seat selection and `Idempotency-Key` | No operation ID yet. |
| 2 | 1 | API → Booking | Create booking | Commit boundary (a): `HOLD_PENDING`, `bookingId`, `reservationId` (before any Inventory call), request hash, `START` with `command_id`. |
| 3 | 1 | Booking → API → Client | `202` with `bookingId` and `statusUrl` | Async; the client polls `GET /bookings/{id}`. |
| 4 | 1 | Dispatcher → Workflow | Start with `WorkflowId = bookingId`, `REJECT_DUPLICATE` | `command_id` for `START`; dispatched is marked only after Temporal confirms. |
| 5 | 1 | Workflow → FraudCheck → Workflow | Fraud check, then `ALLOW` | `bookingId`; happy path only. |
| 6 | 1 | Workflow → Inventory → Workflow | `hold`, then held result | `reservationId`, `bookingId`, idempotency key; `AVAILABLE → HELD`, `hold_expires_at` set, offer snapshot. |
| 7 | 1 | Workflow → Booking; Client → API | Record `HELD` + immutable price snapshot; poll shows `HELD` | `bookingId`, `reservationId`. |
| 8 | 2 | Client → API → Booking → Client | `POST /bookings/{id}/pay`, then `202` | Commit boundary (b): intent + `PAY_REQUESTED` with `command_id`; status `PAYMENT_PENDING`. No Signal is sent directly from REST. |
| 9 | 2 | Dispatcher → Workflow | Signal `PAY_REQUESTED` | `command_id`; Workflow creates `paymentId` and `paymentOperationId=authorize-1`. |
| 10 | 2 | Workflow → Payment → PSP → Payment | `authorize`, then signed webhook / status-inquiry result | `paymentOperationId=authorize-1`, `paymentId`, `bookingId`. |
| 11 | 2 | Relay → Booking → Dispatcher → Workflow | Poll `payment.outbox_events`, Booking inbox, Signal `PAYMENT_RESULT` | `eventId=authorize-result-1`, `command_id=payment-result-auth-1`. Only this §2.5 path returns the result. |
| 12 | 2 | Workflow → Inventory → Workflow | `allocate`, then allocated | `reservationId`, `bookingId`; guard: authorize success and hold still valid; `HELD → ALLOCATED`. |
| 13 | 2 | Workflow → Payment → PSP → Payment → Relay → Booking → Dispatcher → Workflow | `capture` with a new operation ID, then the same §2.5 return path | `paymentOperationId=capture-1` (distinct from `authorize-1`), `paymentId`, `eventId=capture-result-1`, `command_id=payment-result-cap-1`. |
| 14 | 2 | Workflow → Inventory → Workflow | `confirmSold`, then sold | `reservationId`, `bookingId`, `paymentId`, `paymentOperationId=capture-1`; `ALLOCATED → SOLD` only on capture success. |
| 15 | 2 | Workflow → Ticketing → Workflow | `issueTickets`, then issued | `ticketIssuanceId`, `bookingId`, seat identity `(eventId, seatId)`; one active ticket per seat, idempotent by `ticketIssuanceId`. |
| 16 | 2 | Workflow → Booking; Client → API | `CONFIRMED`, then poll shows `CONFIRMED` | `bookingId`, `reservationId`, `paymentId`, `ticketIssuanceId`; only after `SOLD` and issuance of all units. Non-critical Outbox notifications/analytics are fire-and-forget. |

## Commit boundaries

Each boundary is one local transaction in the owning module. No
transaction spans a PSP, network or cross-module call.

| Boundary | Owner | Committed atomically | Diagram mark |
|---|---|---|---|
| (a) Booking create | Booking | `HOLD_PENDING`, `bookingId`, `reservationId`, request hash, `START` in `workflow_command_outbox` | `Note` + `activate Booking` at step 2. |
| (b) Pay intent | Booking | Pay intent and `PAY_REQUESTED` in `workflow_command_outbox`; status `PAYMENT_PENDING` | `Note` + `activate Booking` at step 8. |
| (c) Payment result + outbox | Payment | Authorize result + `payment.outbox_events` entry (`eventId=authorize-result-1`) | `Note` + `activate Payment` at step 10. |
| (c) Payment result + outbox | Payment | Capture result + `payment.outbox_events` entry (`eventId=capture-result-1`) | `Note` + `activate Payment` at step 13. |
| (d) Booking inbox + command | Booking | Inbox record deduped by `eventId` + `PAYMENT_RESULT` in `workflow_command_outbox` (`command_id=payment-result-auth-1`) | `Note` + `activate Booking` at step 11. |
| (d) Booking inbox + command | Booking | Inbox record deduped by `eventId` + `PAYMENT_RESULT` in `workflow_command_outbox` (`command_id=payment-result-cap-1`) | `Note` + `activate Booking` at step 13. |
| (e) Inventory hold | Inventory | `AVAILABLE → HELD`, `hold_expires_at`, offer snapshot | `Note` + `activate Inventory` at step 6. |
| (e) Inventory allocate | Inventory | `HELD → ALLOCATED` on `reservationId` match | `Note` + `activate Inventory` at step 12. |
| (e) Inventory confirmSold | Inventory | `ALLOCATED → SOLD` | `Note` + `activate Inventory` at step 14. |
| (f) Issuance | Ticketing | Ticket issuance, idempotent by `ticketIssuanceId` | `Note` + `activate Ticketing` at step 15. |

Recovery after a crash at each boundary is task 1.5-16 and is
**not** drawn here; no recovery path is invented in this diagram.

## Invariants preserved

- `reservationId` is durably saved in boundary (a) before the
  first Inventory call and is unchanged on every retry (§3.5.1,
  §3.5.5, coding-rules §1–§2).
- Inventory chain `AVAILABLE → HELD → ALLOCATED → SOLD`; `SOLD`
  only on capture success (§3.4.3, §3.5.3, §4.2).
- `Booking.CONFIRMED` only after `SOLD` and issuance of all
  units (§3.5.3, §4.2, coding-rules §2).
- Payment results return only via `payment.outbox_events` →
  Relay → Booking inbox (`eventId` dedupe) → `PAYMENT_RESULT` →
  Dispatcher Signal; there is no `Payment → Booking` or
  `Payment → Workflow` dependency (§2.5).
- Authorize and capture use distinct `paymentOperationId`
  values; a repeated command, Activity or Outbox event does not
  repeat its business effect (§3.5.5, coding-rules §2).
- Issuance is idempotent by `ticketIssuanceId` with at most one
  active ticket per `(eventId, seatId)` (§3.7).
- Notifications and analytics are non-critical and fire-and-forget;
  their failure does not roll back the purchase (§2.5, §4.2 step 12).
- `FraudCheck` is the Booking-module Rule Engine (§3.8, §2.5);
  the happy path shows `ALLOW` only.

## Unresolved / deferred

This diagram decides nothing that is still open. The following
are cited only, marked `OPEN — OQ-<nn>`; their owners and closing
gates are in `docs/architecture/risks.md`. No register entry is
mapped for 1.5-01 in `tools/risks_task_map.json`.

- `OPEN — OQ-11` — guard for `HOLD_PENDING → FAILED`: which
  definitive hold/fraud refusals terminate the booking versus
  retry/reconcile by `reservationId`. The happy path assumes no
  such refusal.
- `OPEN — OQ-12` — terminal state after completed compensation.
  Not reached on the happy path.
- `OPEN — OQ-13` — race precedence for pay / cancel / expiry /
  confirmation. The happy path assumes no competing command.
- Related risks, unmitigated and without code evidence yet:
  R-01 (no overselling), R-03 (duplicate capture), R-04
  (duplicate ticket), R-06 (relay/dispatcher stall). The
  diagram shows the idempotency and relay structure that the
  mitigations will rely on; it does not claim them implemented.
- Recovery after a crash at each commit boundary: task 1.5-16,
  deferred and not drawn here.
- Failure, race and challenge paths: later block 1.5 tasks
  (1.5-05, 1.5-06, 1.5-07, 1.5-08, 1.5-09, 1.5-10, 1.5-11).

## Verification

Verification was run in the `wt/1.5-01-readability` worktree on
the split (two-phase) version; the exact commands and observed
results are recorded below.

1. Kroki render of every fenced `mermaid` block (now 2), POST to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/purchase-reserved-seating.md
   ```

   Observed: `mermaid blocks: 2`, `block 1: HTTP 200,
   bytes=35367, has <svg: True, missing_participants=[]`,
   `block 2: HTTP 200, bytes=47003, has <svg: True,
   missing_participants=[]`, `missing_ids=[]`, `RESULT: PASS -
   all mermaid blocks rendered via Kroki`, exit `0`. Phase 1
   SVG contains its 7 declared participants, Phase 2 SVG its 8
   declared participants; Phase 2 renders exactly 8 lifelines
   (no `Client`/`API` lifeline is auto-created). All operation
   IDs (`bookingId`, `reservationId`, `paymentId`,
   `paymentOperationId`, `authorize-1`, `capture-1`,
   `ticketIssuanceId`, `command_id`, `eventId=authorize-result-1`,
   `eventId=capture-result-1`, `command_id=payment-result-auth-1`,
   `command_id=payment-result-cap-1`) are present across the two
   SVGs.

2. Structural check (scratch script, not committed):

   ```bash
   python3 <scratch>/verify_purchase_split.py docs/diagrams/purchase-reserved-seating.md
   ```

   Observed: `phase1 participants: ['Client', 'API', 'Booking',
   'Dispatcher', 'Workflow', 'FraudCheck', 'Inventory']`,
   `phase2 participants: ['Workflow', 'Dispatcher', 'Booking',
   'Payment', 'PSP', 'Relay', 'Inventory', 'Ticketing']`,
   `phase1 used == declared set: True`, `phase2 used ==
   declared set: True` (no auto-created lifelines),
   `union (11): ['API', 'Booking', 'Client', 'Dispatcher',
   'FraudCheck', 'Inventory', 'PSP', 'Payment', 'Relay',
   'Ticketing', 'Workflow']`, `edges phase1: 12, phase2: 20,
   total: 32`, `phase2 first arrow: ('Dispatcher', 'Workflow',
   'Signal PAY_REQUESTED (command_id, bookingId)')`,
   `phase2 has Client/API endpoints: False`, `forbidden edges:
   []`, `CONFIRMED idx: [19], sold idx: [16], issued idx: [18]`,
   `missing key strings: []`, `RESULT: PASS`, exit `0`. Total
   arrow messages are 32, not 38: the 6 `Client`/`API` Phase 2
   messages (4 pay-entry + 2 final-poll) were removed from the
   diagram and are accounted for by the two `Note` texts over
   `Booking` (boundary (b) pay-intent entry and boundary (f) /
   terminal-state exit); steps 8 and 16 remain in the
   [Message order](#message-order) table.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit `0`.

No other tests were run: there is no purchase-path code in this
task (diagram only, block 1.5), so unit/integration/ArchUnit
suites are not applicable and none is claimed as passed.
