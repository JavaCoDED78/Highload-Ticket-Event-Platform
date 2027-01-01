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

Three `sequenceDiagram` blocks, split by phase for readability;
together they contain every message of the single diagram they
replace, in the same order, with the same operation IDs, guards,
state transitions, `Note`/`activate` commit boundaries and
boundaries (a)–(f). Phase 1 — "Creation, fraud and hold" —
declares exactly 7 participants, in order: `Client`, `API`,
`Booking`, `Dispatcher`, `Workflow`, `FraudCheck`, `Inventory`,
and covers steps 1–7. Phase 2a — "Authorize and allocate" —
declares exactly 7 participants, in order: `Workflow`,
`Dispatcher`, `Booking`, `Payment`, `PSP`, `Relay`, `Inventory`,
and covers steps 8–12, ending after `allocated`. Phase 2b —
"Capture, sale and issuance" — declares exactly 8 participants,
in order: `Workflow`, `Dispatcher`, `Booking`, `Payment`, `PSP`,
`Relay`, `Inventory`, `Ticketing`, and covers steps 13–16. The
union of the three declared participant sets is the original 11
participants. Neither Phase 2a nor Phase 2b contains a `Client`
or `API` message, so no lifeline is auto-created for them: the
pay entry (step 8) and final poll (step 16) are preserved as
`Note` text over `Booking` instead, and the first Phase 2a arrow
after the entry note is the `PAY_REQUESTED` Signal. `FraudCheck`
is the Booking-module Fraud Rule Engine (§3.8, §2.5), not an
external service. Every message that carries an operation ID
carries that ID in its text. Each local transaction is marked
with a `Note` and an `activate`/`deactivate` pair; the
boundaries are expanded in the
[Commit boundaries](#commit-boundaries) table. No message goes
directly from `Payment` to `Booking` or from `Payment` to
`Workflow` — Payment results return only through `Relay` →
Booking inbox → `PAYMENT_RESULT` → `Dispatcher` (§2.5), and no
Signal is sent directly from REST. Booking statuses shown:
`HOLD_PENDING`, `HELD`, `PAYMENT_PENDING`, `CONFIRMED`.
Inventory states shown: `AVAILABLE`, `HELD`, `ALLOCATED`,
`SOLD`. All three blocks use an enlarged 18px font via the top-level
`fontSize` in the `%%{init}%%` directive.

### Phase 1 — Creation, fraud and hold (steps 1–7)

```mermaid
%%{init: {"fontSize": 18}}%%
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

Phase 1 ends with the poll showing `HELD`. Phase 2a continues from `POST /bookings/{id}/pay`.

### Phase 2a — Authorize and allocate (steps 8–12)

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Dispatcher
    participant Booking
    participant Payment
    participant PSP
    participant Relay
    participant Inventory

    activate Booking
    Note over Booking: Commit boundary (b) - ONE local transaction - POST /bookings/{id}/pay: pay intent + PAY_REQUESTED (command_id), PAYMENT_PENDING (paymentId, reservationId)
    deactivate Booking

    Note over Dispatcher: Reads PAY_REQUESTED (command_id, bookingId) from workflow_command_outbox
    Dispatcher->>Workflow: Signal PAY_REQUESTED (command_id, bookingId)
    Note over Workflow: Creates paymentId and paymentOperationId=authorize-1

    Workflow->>Payment: authorize (paymentOperationId=authorize-1)
    Payment->>PSP: authorize call (paymentOperationId=authorize-1)
    PSP-->>Payment: authorize success via signed webhook / status-inquiry (paymentOperationId=authorize-1)
    activate Payment
    Note over Payment: Commit boundary (c) - ONE local transaction - authorize result + payment.outbox_events (eventId=authorize-result-1)
    deactivate Payment

    Relay->>Payment: poll payment.outbox_events (eventId=authorize-result-1)
    Relay->>Booking: deliver payment result to Booking inbox (eventId=authorize-result-1)
    activate Booking
    Note over Booking: Commit boundary (d) - ONE local transaction - inbox dedupe by eventId + PAYMENT_RESULT (command_id=payment-result-auth-1)
    deactivate Booking
    Note over Dispatcher: Reads PAYMENT_RESULT (command_id=payment-result-auth-1) from workflow_command_outbox
    Dispatcher->>Workflow: Signal PAYMENT_RESULT (command_id=payment-result-auth-1, eventId=authorize-result-1)

    Workflow->>Inventory: allocate (reservationId) - guard: authorize success, hold still valid
    activate Inventory
    Note over Inventory: Commit boundary (e) - ONE local transaction - HELD to ALLOCATED on reservationId match
    Inventory-->>Workflow: allocated (reservationId)
    deactivate Inventory
```

Phase 2a ends after `allocated`. Phase 2b continues with capture.

### Phase 2b — Capture, sale and issuance (steps 13–16)

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Dispatcher
    participant Booking
    participant Payment
    participant PSP
    participant Relay
    participant Inventory
    participant Ticketing

    Note over Workflow: Creates paymentOperationId=capture-1, distinct from authorize-1 (paymentId, bookingId)
    Workflow->>Payment: capture (paymentOperationId=capture-1)
    Payment->>PSP: capture call (paymentOperationId=capture-1)
    PSP-->>Payment: capture success via signed webhook / status-inquiry (paymentOperationId=capture-1)
    activate Payment
    Note over Payment: Commit boundary (c) - ONE local transaction - capture result + payment.outbox_events (eventId=capture-result-1)
    deactivate Payment

    Relay->>Payment: poll payment.outbox_events (eventId=capture-result-1)
    Relay->>Booking: deliver payment result to Booking inbox (eventId=capture-result-1)
    activate Booking
    Note over Booking: Commit boundary (d) - ONE local transaction - inbox dedupe by eventId + PAYMENT_RESULT (command_id=payment-result-cap-1)
    deactivate Booking
    Note over Dispatcher: Reads PAYMENT_RESULT (command_id=payment-result-cap-1) from workflow_command_outbox
    Dispatcher->>Workflow: Signal PAYMENT_RESULT (command_id=payment-result-cap-1, eventId=capture-result-1)

    Workflow->>Inventory: confirmSold (reservationId) - only on capture success
    activate Inventory
    Note over Inventory: Commit boundary (e) - ONE local transaction - ALLOCATED to SOLD
    Inventory-->>Workflow: sold (reservationId)
    deactivate Inventory

    Workflow->>Ticketing: issueTickets (ticketIssuanceId)
    activate Ticketing
    Note over Ticketing: Commit boundary (f) - ONE local transaction - one active ticket per (eventId, seatId), idempotent by ticketIssuanceId
    Ticketing-->>Workflow: issued (ticketIssuanceId)
    deactivate Ticketing

    Workflow->>Booking: CONFIRMED (bookingId, ticketIssuanceId) - only after SOLD and issuance
    Note over Booking: Non-critical Outbox notifications/analytics: fire-and-forget
    Note over Booking: Final poll GET /bookings/{id} returns 200 CONFIRMED (bookingId) - boundary (f) / terminal, after SOLD and issuance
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
| 8 | 2a | Client → API → Booking → Client | `POST /bookings/{id}/pay`, then `202` | Commit boundary (b): intent + `PAY_REQUESTED` with `command_id`; status `PAYMENT_PENDING`. No Signal is sent directly from REST. |
| 9 | 2a | Dispatcher → Workflow | Signal `PAY_REQUESTED` | `command_id`; Workflow creates `paymentId` and `paymentOperationId=authorize-1`. |
| 10 | 2a | Workflow → Payment → PSP → Payment | `authorize`, then signed webhook / status-inquiry result | `paymentOperationId=authorize-1`, `paymentId`, `bookingId`. |
| 11 | 2a | Relay → Booking → Dispatcher → Workflow | Poll `payment.outbox_events`, Booking inbox, Signal `PAYMENT_RESULT` | `eventId=authorize-result-1`, `command_id=payment-result-auth-1`. Only this §2.5 path returns the result. |
| 12 | 2a | Workflow → Inventory → Workflow | `allocate`, then allocated | `reservationId`, `bookingId`; guard: authorize success and hold still valid; `HELD → ALLOCATED`. |
| 13 | 2b | Workflow → Payment → PSP → Payment → Relay → Booking → Dispatcher → Workflow | `capture` with a new operation ID, then the same §2.5 return path | `paymentOperationId=capture-1` (distinct from `authorize-1`), `paymentId`, `eventId=capture-result-1`, `command_id=payment-result-cap-1`. |
| 14 | 2b | Workflow → Inventory → Workflow | `confirmSold`, then sold | `reservationId`, `bookingId`, `paymentId`, `paymentOperationId=capture-1`; `ALLOCATED → SOLD` only on capture success. |
| 15 | 2b | Workflow → Ticketing → Workflow | `issueTickets`, then issued | `ticketIssuanceId`, `bookingId`, seat identity `(eventId, seatId)`; one active ticket per seat, idempotent by `ticketIssuanceId`. |
| 16 | 2b | Workflow → Booking; Client → API | `CONFIRMED`, then poll shows `CONFIRMED` | `bookingId`, `reservationId`, `paymentId`, `ticketIssuanceId`; only after `SOLD` and issuance of all units. Non-critical Outbox notifications/analytics are fire-and-forget. |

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

Recovery paths are documented in [Recovery paths](#recovery-paths) below; no recovery path is drawn in the diagram.

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.5.1, §3.5.5, §2.5, §3.4.4.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Booking create | After the Booking commit, before the Dispatcher starts the Workflow (step 4). | Command Dispatcher re-reads `workflow_command_outbox` under lease/conditional update; an expired `lease_until` is taken over after restart; the record is marked processed only after Temporal confirms, or after `AlreadyStarted` verification for `WorkflowId = bookingId`. | `reservationId` is durable before any Inventory call; no second `START` and no second business process (`REJECT_DUPLICATE`). |
| (b) Pay intent | After the Booking commit, before the Dispatcher signals `PAY_REQUESTED` (step 9). | Command Dispatcher lease/conditional update with expired-`lease_until` takeover after restart; the Workflow drops a repeated Signal by `command_id`. | `PAYMENT_PENDING` and the pay intent are durable; no duplicate pay effect and no Signal sent directly from REST. |
| (c) Payment result + outbox (authorize) | After the Payment commit, before the Relay polls and delivers the event (step 11). | Relay re-polls `payment.outbox_events` for `eventId=authorize-result-1`; Booking inbox dedupes by `eventId` before creating the `PAYMENT_RESULT` command. | The Payment record is the source of truth; duplicate delivery creates no repeated effect and no second command. |
| (c) Payment result + outbox (capture) | After the Payment commit, before the Relay polls and delivers the event (step 13). | Relay re-polls `payment.outbox_events` for `eventId=capture-result-1`; Booking inbox dedupes by `eventId` before creating the `PAYMENT_RESULT` command. | `capture-1` stays distinct from `authorize-1`; no duplicate capture effect. |
| (d) Booking inbox + command (authorize) | After the Booking commit, before the Dispatcher signals `PAYMENT_RESULT` (step 11). | Command Dispatcher lease/conditional update with expired-`lease_until` takeover; the Workflow drops a repeated Signal by `command_id=payment-result-auth-1`. | One inbox record and one command per `eventId`; no second `PAYMENT_RESULT` effect. |
| (d) Booking inbox + command (capture) | After the Booking commit, before the Dispatcher signals `PAYMENT_RESULT` (step 13). | Command Dispatcher lease/conditional update with expired-`lease_until` takeover; the Workflow drops a repeated Signal by `command_id=payment-result-cap-1`. | One inbox record and one command per `eventId`; no second `PAYMENT_RESULT` effect. |
| (e) Inventory hold | After the Inventory commit, before the Workflow records `HELD` (step 7). | Temporal deterministic replay from history; a repeated `hold` is idempotent by `reservationId` and returns the same held result. The Inventory sweeper releases only on TTL, by conditional update. | Exactly one `HELD` for the `reservationId`; a deadline alone changes nothing. |
| (e) Inventory allocate | After the Inventory commit, before the Workflow receives `allocated` (step 12). | Temporal deterministic replay from history; a repeated `allocate` is guarded by `reservationId` match and hold validity, so an already-`ALLOCATED` resource is not transitioned again. | Exactly one `HELD → ALLOCATED` transition; no oversell. |
| (e) Inventory confirmSold | After the Inventory commit, before the Workflow issues tickets (step 15). | Temporal deterministic replay from history; `confirmSold` is only issued on confirmed capture and is guarded by `reservationId` match, so a repeat against an already-`SOLD` resource changes nothing. | Exactly one `ALLOCATED → SOLD` transition, only after confirmed capture. |
| (f) Issuance | After the Ticketing commit, before the Workflow confirms the Booking (step 16). | Temporal deterministic replay from history; a repeated `issueTickets` is idempotent by `ticketIssuanceId`. | At most one active ticket per seat; `CONFIRMED` only after `SOLD` and issuance. |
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
- Recovery after a crash at each commit boundary: see [Recovery paths](#recovery-paths).
- Failure, race and challenge paths: later block 1.5 tasks
  (1.5-05, 1.5-06, 1.5-07, 1.5-08, 1.5-09, 1.5-10, 1.5-11).

## Verification

Verification was run in the `wt/1.5-01-font-size` worktree on top
of commit `8d3fa08` (which itself sits on cherry-pick `7f8f71b`,
the Phase 2 → 2a/2b split, applied as `2aaebfa`). This follow-up
replaces the inert `sequence.*` font keys in each block's
`%%{init}%%` directive with the top-level `fontSize` form, which
Kroki's current mermaid build honours, plus the one `## Diagram`
intro sentence. The exact commands and observed results are
recorded below.

1. Kroki render of every fenced `mermaid` block (3), POST to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/purchase-reserved-seating.md
   ```

   Observed: `mermaid blocks: 3`; every block's first line is the
   exact init directive `%%{init: {"fontSize": 18}}%%` and its
   second line is `sequenceDiagram`. `block 1: HTTP 200,
   bytes=35345, has <svg: True`, `block 2: HTTP 200, bytes=35625,
   has <svg: True`, `block 3: HTTP 200, bytes=38067, has <svg:
   True`, exit `0`. Font-size declarations in the returned SVGs
   (`font-size: Npx` in `style` attributes; no `font-size="..."`
   attributes are emitted): block 1 `{'16': 2, '18': 30}`,
   block 2 `{'16': 2, '18': 30}`, block 3 `{'16': 2, '18': 35}` —
   an `18px` majority in every block, with only 2 internal
   elements staying at `16px`. No message, participant, label or
   structure was changed.

2. Structural check (scratch script, not committed):

   ```bash
   python3 <scratch>/verify_font_size.py docs/diagrams/purchase-reserved-seating.md
   ```

   Observed: `blocks: 3`, `init verbatim as first line
   in all 3 blocks: True` (the top-level `%%{init: {"fontSize": 18}}%%`
   form, second line `sequenceDiagram`), `block 1: declared (7): ['Client',
   'API', 'Booking', 'Dispatcher', 'Workflow', 'FraudCheck',
   'Inventory'], edges: 12, used==declared set: True`, `block 2:
   declared (7): ['Workflow', 'Dispatcher', 'Booking', 'Payment',
   'PSP', 'Relay', 'Inventory'], edges: 9, used==declared set:
   True`, `block 3: declared (8): ['Workflow', 'Dispatcher',
   'Booking', 'Payment', 'PSP', 'Relay', 'Inventory',
   'Ticketing'], edges: 11, used==declared set: True`, `total
   edges: 32`, `forbidden edges: []` (no `Payment → Booking` /
   `Payment → Workflow` / `API → Workflow`), Phase 2b
   `CONFIRMED idx: [39, 41], sold idx: [30], issued idx: [36]`
   (CONFIRMED after both `sold` and `issued`), `all operation
   IDs present: True`, `authorize-1 vs capture-1 distinct:
   True`, `RESULT: PASS`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit `0`.

No other tests were run: there is no purchase-path code in this
task (diagram only, block 1.5), so unit/integration/ArchUnit
suites are not applicable and none is claimed as passed.
