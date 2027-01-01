# Event Cancellation with Resumption — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-14**). The diagram below is derived primarily from
> Technical Specification v2.14 §4.8 (event cancellation) and
> §4.5 (cancellation paragraph: mass Workflow with
> checkpoint/progress), with supporting rules from §3.3, §3.4.4.1,
> §3.5.4, §4.5 and §11.2, and `docs/architecture/coding-rules.md`
> §1–§2 and §4. No implementation code exists; this file is
> not evidence of implementation. Two blocks are drawn: Block A
> is an uninterrupted cancellation run and Block B is an
> interruption after a checkpoint followed by resumption.
> Done criterion: checkpoints are marked. Cancellation from
> `DRAFT` / `PUBLISHING` has no inventory or orders to
> compensate, and cancellation from `SALES_CLOSED` follows the
> same close-sales step first; the drawn precondition is
> `ON_SALE` only.

## Purpose

Show, from the precondition — event `ON_SALE` with confirmed
orders — how event cancellation closes sales, compensates each
confirmed order as one independent compensation unit, and
resumes after interruption without repeating a refund. Block A
draws one representative `CONFIRMED` order end-to-end:
Catalog records `CANCELLED`, Inventory closes sales,
`CancellationWorkflow` starts a refund per order,
`RefundWorkflow` annuls tickets before refunding, and a
durable checkpoint is recorded for the unit only after the
refund succeeds. Block B shows the same idempotency key
returning the original result, checkpoints being read first,
and only the unfinished unit being compensated. The commit
boundaries are unambiguous: one local transaction per
boundary in the owning module (Catalog, Inventory, Booking,
Ticketing, Payment). No transaction spans any message, and
no checkpoint is a transaction spanning a call.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on
  blocks 1.3 and 1.4), task 1.5-14: event cancellation with
  resumption; done criterion: checkpoints are marked.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.8 (primary:
  event cancellation — (1) Catalog records the cancellation,
  Inventory atomically closes sales and forbids new
  hold/allocate, current `HELD` go to safe release; (2)
  unfinished authorize/capture are driven to a trustworthy
  state, unknown capture keeps the resource `ALLOCATED` /
  unavailable until reconciliation; (3) per-order
  compensation units, unused tickets annulled before refund,
  mass refunds under a PSP parallelism limit; (4) buyer
  notifications; (5) the process resumes after failure
  without repeated refunds, progress and errors visible to
  the operator), §4.5 (mass cancellation Workflow with
  checkpoint/progress, PSP parallelism limit, restart of
  unfinished elements only; one order = one independent
  compensation unit; `CONFIRMED → CANCEL_REQUESTED →
  CANCELLED`, `CANCELLED` only after a successful refund;
  full-order refunds only in MVP; ticket annulment before
  refund), §3.3 (event sales states; `CANCELLED` reachable
  from `DRAFT`, `PUBLISHING`, `ON_SALE`, `SALES_CLOSED`),
  §3.4.4.1 (close sales: atomic `event_sales_state` change
  first, then new hold/allocate rejected; active `HELD`
  released by separate idempotent commands; `ALLOCATED` not
  auto-released on an unknown payment result), §3.5.4
  (`RefundWorkflow` with `WorkflowId = refund-{bookingId}`,
  started via command `START_REFUND`, `REJECT_DUPLICATE`,
  not a Signal; ticket annulment before refund; a used
  ticket is never auto-refunded), §11.2 scenarios 17
  (interrupted cancellation resumes, each payment
  compensated once) and 29 (repeat cancel-event launch
  creates no duplicate refunds).
- `docs/plan/sprints_v2_14.md` — block 8.2 (future
  implementation, supporting only): 8.2-01 idempotent cancel
  command with owner check, 8.2-04 progress/checkpoint
  table — one row per compensation unit, 8.2-05 paged fetch
  of affected bookings via the booking API, 8.2-06
  batching/continue-as-new, 8.2-07 `CONFIRMED →
  START_REFUND` per order, 8.2-11 resume only unfinished
  units, 8.2-12 repeat launch with no new refunds, 8.2-13
  operator-visible progress/errors, 8.2-16 audit.
- [docs/diagrams/event-state.md](event-state.md) — the
  Event state machine (1.4-10): `CANCELLED` is the only
  terminal event state; from-states are `DRAFT`,
  `PUBLISHING`, `ON_SALE`, `SALES_CLOSED`.
- `docs/architecture/coding-rules.md` — §1–§2
  (PostgreSQL is the authoritative source; idempotent
  processing — same key + same payload returns the
  original result; unknown outcome is not failure), §4
  (local transactions only; no transaction across a call).
- `docs/architecture/risks.md` — no register entry is
  mapped for 1.5-14 in `tools/risks_task_map.json`
  (unmapped). `OPEN — OQ-06` and `OPEN — OQ-12` are cited,
  not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks. Block A declares exactly
8 participants, in order: `Organizer`, `Catalog`,
`Inventory`, `CancellationWorkflow`, `Booking`,
`RefundWorkflow`, `Ticketing`, `Payment`. Block B declares
exactly 7 participants, in order: `Organizer`, `Catalog`,
`CancellationWorkflow`, `Booking`, `RefundWorkflow`,
`Ticketing`, `Payment` — `Inventory` is deliberately
absent from Block B because Checkpoint 2 already closed
sales, so on resume Inventory is not touched. In both
blocks the used-participant set equals the declared set.
No other participant is declared or auto-created in
either block (no PSP, no notification participant, no
generic `Workflow`): the PSP parallelism limit is a
`Note` over `Payment` only, and buyer notifications
(§4.8 step 4) are a `Note` only (non-critical,
outbox-driven). Both blocks
use an enlarged 18px font via the top-level `fontSize` in
the `%%{init}%%` directive, as the first line, followed by
`sequenceDiagram`. `Note` texts carry only the key fact
and stay at or under 140 characters (full line, indent
included); exhaustive detail stays in the Message order,
Commit boundaries and Checkpoint tables below. There is
no `alt` / `else` and no `activate` / `deactivate` in
either block. No transaction spans any message.

### Block A — uninterrupted cancellation run

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Organizer
    participant Catalog
    participant Inventory
    participant CancellationWorkflow
    participant Booking
    participant RefundWorkflow
    participant Ticketing
    participant Payment

    Note over Catalog: Precondition - event ON_SALE with confirmed orders, one representative order drawn
    Organizer->>Catalog: cancel event (eventId, cancel idempotency key)
    Note over Catalog: Owner check passed, idempotent repeat returns the original result
    Note over Catalog: Commit boundary - ONE local Catalog transaction, CANCELLED recorded
    Note over Catalog: Checkpoint 1 - CANCELLED durable after the Catalog commit
    Catalog->>Inventory: close sales (eventId)
    Note over Inventory: Commit boundary - ONE local Inventory transaction, sales closed atomically
    Note over Inventory: New hold/allocate rejected, active HELD released by separate idempotent commands
    Note over Inventory: ALLOCATED untouched, no release on unknown payment result
    Note over Inventory: Checkpoint 2 - sales closure durable after the Inventory commit
    Catalog->>CancellationWorkflow: start cancellation (eventId)
    CancellationWorkflow->>Booking: list affected bookings (eventId, page)
    Note over Booking: Unfinished authorize/capture driven to a trustworthy state for other orders
    Note over Booking: Unknown capture keeps the resource ALLOCATED, no release on assumption
    CancellationWorkflow->>Booking: START_REFUND (bookingId)
    Note over Booking: Commit boundary - ONE local Booking transaction, refund start recorded
    Note over Booking: RefundWorkflow refund-{bookingId}, REJECT_DUPLICATE, START_REFUND not a Signal
    RefundWorkflow->>Ticketing: cancel issued tickets (bookingId)
    Note over Ticketing: Commit boundary - ONE local Ticketing transaction, ISSUED to CANCELLED
    Note over Ticketing: Verified no ticket USED first, then all ISSUED to CANCELLED
    Note over Ticketing: A USED ticket blocks automatic refund - OPEN — OQ-06, no policy invented
    RefundWorkflow->>Payment: refund (refundOperationId, linked to captureOperationId)
    Note over Payment: Refund strictly after ticket annulment, full order only
    Note over Payment: PSP parallelism limit applies at Payment to PSP boundary, no PSP drawn
    Payment-->>RefundWorkflow: refund SUCCEEDED (refundOperationId)
    Note over Payment: Commit boundary - ONE local Payment transaction, refund succeeded
    Note over Ticketing: Tickets become REFUNDED only after refund success
    Note over Booking: Terminal Booking state after compensation is OPEN — OQ-12, not drawn
    Note over CancellationWorkflow: Checkpoint 3 - durable checkpoint for bookingId only after refund success
    Note over CancellationWorkflow: Checkpoint 4 - all compensation units checkpointed, completion recorded
    Note over CancellationWorkflow: Buyer notifications queued via outbox, non-critical, progress and errors visible
```

### Block B — interruption after a checkpoint, then resumption

Block B declares exactly 7 participants, in order:
`Organizer`, `Catalog`, `CancellationWorkflow`, `Booking`,
`RefundWorkflow`, `Ticketing`, `Payment`. `Inventory` is
deliberately absent: Checkpoint 2 already closed sales,
so on resume Inventory is not touched. The
used-participant set equals the declared set.

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Organizer
    participant Catalog
    participant CancellationWorkflow
    participant Booking
    participant RefundWorkflow
    participant Ticketing
    participant Payment

    Note over CancellationWorkflow: Precondition - interrupted after Checkpoint 2, bookingId-1 checkpointed
    Note over CancellationWorkflow: bookingId-2 unfinished, same cancel idempotency key as Block A
    Organizer->>Catalog: cancel event (eventId, cancel idempotency key)
    Note over Catalog: Returns the original result, no second CANCELLED transition
    Catalog->>CancellationWorkflow: resume cancellation (eventId)
    Note over CancellationWorkflow: Checkpoints read first, completed units skipped, bookingId-1 not redrawn
    Note over CancellationWorkflow: Inventory deliberately absent - Checkpoint 2 already closed sales
    CancellationWorkflow->>Booking: list affected bookings (eventId, page)
    CancellationWorkflow->>Booking: START_REFUND (bookingId-2)
    Note over Booking: Only unfinished unit started, same stable refundOperationId reused on retry
    Note over Booking: RefundWorkflow refund-{bookingId-2}, REJECT_DUPLICATE, one START_REFUND only
    RefundWorkflow->>Ticketing: cancel issued tickets (bookingId-2)
    Note over Ticketing: Verified no ticket USED first, then ISSUED to CANCELLED for bookingId-2
    RefundWorkflow->>Payment: refund (refundOperationId-2, linked to captureOperationId)
    Note over Payment: Refund strictly after ticket annulment, full order only, no refund for bookingId-1
    Payment-->>RefundWorkflow: refund SUCCEEDED (refundOperationId-2)
    Note over Payment: Commit boundary - ONE local Payment transaction, refund succeeded
    Note over CancellationWorkflow: Checkpoint - durable checkpoint for bookingId-2 only after refund success
    Note over CancellationWorkflow: Checkpoint 4 - all units checkpointed, buyer notifications queued via outbox
```

## Message order

One row per numbered step of each block, in execution
order. `Note` rows are marked as `Note`. Operation IDs
shown in a step are the IDs labelled on that message or
`Note`.

### Block A — uninterrupted cancellation run

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Catalog) | Precondition: event `ON_SALE` with confirmed orders; one representative `CONFIRMED` order drawn end-to-end (§4.8) | `eventId`, `bookingId`. |
| 2 | Organizer → Catalog | `cancel event` — owner check; idempotent repeat returns the original result (§4.8 step 1, plan 8.2-01) | `eventId`, cancel idempotency key. |
| 3 | — (`Note` over Catalog) | Owner check passed; idempotent repeat returns the original result | cancel idempotency key. |
| 4 | — (`Note` over Catalog) | Commit boundary (a): ONE local Catalog transaction, `CANCELLED` recorded (§4.8 step 1) | `eventId`. |
| 5 | — (`Note` over Catalog) | **Checkpoint 1** — `CANCELLED` durable after the Catalog commit | `eventId`. |
| 6 | Catalog → Inventory | `close sales` — atomic sales-state change; new hold/allocate rejected thereafter (§4.8 step 1, §3.4.4.1) | `eventId`. |
| 7 | — (`Note` over Inventory) | Commit boundary (b): ONE local Inventory transaction, sales closed atomically | `eventId`. |
| 8 | — (`Note` over Inventory) | Active `HELD` released by separate idempotent commands (Inventory-internal); new hold/allocate rejected (§3.4.4.1) | `eventId`. |
| 9 | — (`Note` over Inventory) | `ALLOCATED` untouched; no release on an unknown payment result (§3.4.4.1) | `eventId`. |
| 10 | — (`Note` over Inventory) | **Checkpoint 2** — sales closure durable after the Inventory commit | `eventId`. |
| 11 | Catalog → CancellationWorkflow | `start cancellation` (§4.8 steps 2–5) | `eventId`. |
| 12 | CancellationWorkflow → Booking | `list affected bookings` — paged, via the booking API only (plan 8.2-05) | `eventId`, `page`. |
| 13 | — (`Note` over Booking) | Unfinished authorize/capture for other orders are driven to a trustworthy state (§4.8 step 2) | `eventId`. |
| 14 | — (`Note` over Booking) | Unknown capture keeps the resource `ALLOCATED`; no release on assumption (§4.8 step 2) | `eventId`. |
| 15 | CancellationWorkflow → Booking | `START_REFUND` — `RefundWorkflow` with `WorkflowId = refund-{bookingId}`, `REJECT_DUPLICATE`, not a Signal (§3.5.4) | `bookingId`. |
| 16 | — (`Note` over Booking) | Commit boundary (c): ONE local Booking transaction recording the refund start | `bookingId`. |
| 17 | — (`Note` over Booking) | `RefundWorkflow` `refund-{bookingId}`, `REJECT_DUPLICATE`; `START_REFUND` is not a Signal (§3.5.4) | `bookingId`. |
| 18 | RefundWorkflow → Ticketing | `cancel issued tickets` — check no ticket of the order is `USED` first, then all `ISSUED → CANCELLED` (§3.5.4, §4.5) | `bookingId`. |
| 19 | — (`Note` over Ticketing) | Commit boundary (d): ONE local Ticketing transaction, `ISSUED → CANCELLED` | `bookingId`. |
| 20 | — (`Note` over Ticketing) | Verified no ticket `USED` first, then all `ISSUED → CANCELLED` | `bookingId`. |
| 21 | — (`Note` over Ticketing) | A `USED` ticket blocks automatic refund — `OPEN — OQ-06`; no policy invented (§4.5, §3.5.4) | `bookingId`. |
| 22 | RefundWorkflow → Payment | `refund` — exactly one refund message, strictly after ticket annulment; full order only (§4.5, §4.8 step 3) | `refundOperationId`, `captureOperationId`. |
| 23 | — (`Note` over Payment) | Refund strictly after ticket annulment; full order only | `refundOperationId`. |
| 24 | — (`Note` over Payment) | PSP parallelism limit applies at the Payment → PSP boundary; no PSP message is drawn (§4.5, §4.8 step 3) | `refundOperationId`. |
| 25 | Payment → RefundWorkflow | `refund SUCCEEDED` (§4.5) | `refundOperationId`. |
| 26 | — (`Note` over Payment) | Commit boundary (e): ONE local Payment transaction, refund succeeded | `refundOperationId`. |
| 27 | — (`Note` over Ticketing) | Tickets become `REFUNDED` only after this success (§4.5) | `bookingId`. |
| 28 | — (`Note` over Booking) | Terminal Booking state after compensation is `OPEN — OQ-12`, not drawn (§4.5, §3.5.4) | `bookingId`. |
| 29 | — (`Note` over CancellationWorkflow) | **Checkpoint 3** — durable checkpoint recorded for this compensation unit (`bookingId`) only AFTER the refund success | `bookingId`. |
| 30 | — (`Note` over CancellationWorkflow) | **Checkpoint 4** (completion) — all compensation units checkpointed after the last unit | `eventId`. |
| 31 | — (`Note` over CancellationWorkflow) | Buyer notifications queued via outbox (non-critical, §4.8 step 4); progress/errors visible to the operator (§4.8 step 5) | `eventId`. |

Block A draws exactly 8 messages and 23 `Note`s, over
exactly 8 declared participants; the
used-participant set equals the declared set. Exactly
one `START_REFUND`, one ticket-annulment message and one
refund request for the representative order; the refund
request (step 22) comes strictly after the ticket
annulment (step 18). The `list affected bookings` call
(step 12) is not repeated. No message releases
`ALLOCATED`, and no `returnToSale` message exists.

### Block B — interruption after a checkpoint, then resumption

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over CancellationWorkflow) | Precondition: cancellation interrupted after Checkpoint 2 and after compensation unit `bookingId-1` was checkpointed (refund succeeded); `bookingId-2` is unfinished (§11.2 scenario 17) | `eventId`. |
| 2 | — (`Note` over CancellationWorkflow) | Same cancel idempotency key as Block A | cancel idempotency key. |
| 3 | Organizer → Catalog | `cancel event` — SAME idempotency key as Block A; returns the original result (§11.2 scenario 29) | `eventId`, cancel idempotency key. |
| 4 | — (`Note` over Catalog) | Returns the original result; no second `CANCELLED` transition | `eventId`. |
| 5 | Catalog → CancellationWorkflow | `resume cancellation` (§4.8 step 5) | `eventId`. |
| 6 | — (`Note` over CancellationWorkflow) | Checkpoints are read first; completed units are skipped — `bookingId-1` appears only in `Note`s in this block, never in a message label | `eventId`. |
| 7 | — (`Note` over CancellationWorkflow) | `Inventory` deliberately absent — Checkpoint 2 already closed sales, so on resume Inventory is not touched; no new hold/allocate; `ALLOCATED` untouched | `eventId`. |
| 8 | CancellationWorkflow → Booking | `list affected bookings` — paged, via the booking API only (plan 8.2-05) | `eventId`, `page`. |
| 9 | CancellationWorkflow → Booking | `START_REFUND` — only for the unfinished unit; exactly ONE `START_REFUND` message in this block (§3.5.4, plan 8.2-11) | `bookingId-2`. |
| 10 | — (`Note` over Booking) | Only unfinished unit started; a retry reuses the SAME stable `refundOperationId` for the same unit | `refundOperationId-2`. |
| 11 | — (`Note` over Booking) | `RefundWorkflow` `refund-{bookingId-2}`, `REJECT_DUPLICATE`; one `START_REFUND` only | `bookingId-2`. |
| 12 | RefundWorkflow → Ticketing | `cancel issued tickets` — check no ticket is `USED` first, then `ISSUED → CANCELLED` (§3.5.4, §4.5) | `bookingId-2`. |
| 13 | — (`Note` over Ticketing) | Verified no ticket `USED` first, then `ISSUED → CANCELLED` | `bookingId-2`. |
| 14 | RefundWorkflow → Payment | `refund` — exactly ONE refund message in this block, strictly after ticket annulment; no refund for the already-checkpointed unit (§11.2 scenarios 17, 29) | `refundOperationId-2`, `captureOperationId`. |
| 15 | — (`Note` over Payment) | Refund strictly after ticket annulment; full order only | `refundOperationId-2`. |
| 16 | Payment → RefundWorkflow | `refund SUCCEEDED` (§4.5) | `refundOperationId-2`. |
| 17 | — (`Note` over Payment) | Commit boundary: ONE local Payment transaction, refund succeeded | `refundOperationId-2`. |
| 18 | — (`Note` over CancellationWorkflow) | **Checkpoint** — durable checkpoint recorded for `bookingId-2` only after the refund success | `bookingId-2`. |
| 19 | — (`Note` over CancellationWorkflow) | **Checkpoint 4** — all units checkpointed; buyer notifications queued via outbox | `eventId`. |

Block B draws exactly 7 messages and 12 `Note`s, over
exactly 7 declared participants (`Inventory` absent —
Checkpoint 2 already closed sales); the
used-participant set equals the declared set. Exactly
one `START_REFUND` (step 9) and exactly one refund
request (step 14) — both for the unfinished unit only.
The refund request (step 14) comes strictly after the
ticket annulment (step 12). No message names the
already-checkpointed unit; it appears only in `Note`s.

## Commit boundaries

Each boundary is a local transaction in the owning
module. No transaction spans any message. A checkpoint
is a durable local record written AFTER the remote
confirmation it marks; it is never a transaction
spanning a call.

| Boundary | Block | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Catalog records `CANCELLED` | A | Catalog | ONE local transaction: cancellation recorded, owner checked, idempotent by cancel key (§4.8 step 1, plan 8.2-01) | `Note` over `Catalog` at Block A step 4. |
| (b) Inventory closes sales | A | Inventory | ONE local transaction: atomic sales-state change; new hold/allocate rejected thereafter (§4.8 step 1, §3.4.4.1) | `Note` over `Inventory` at Block A step 7. |
| (c) Booking records refund start | A | Booking | ONE local transaction: refund start recorded for `START_REFUND` (`refund-{bookingId}`, `REJECT_DUPLICATE`) (§3.5.4) | `Note` over `Booking` at Block A step 16. |
| (d) Ticketing annuls tickets | A | Ticketing | ONE local transaction: verify no ticket `USED`, then all `ISSUED → CANCELLED` before the refund (§4.5, §3.5.4) | `Note` over `Ticketing` at Block A step 19. |
| (e) Payment records refund success | A, B | Payment | ONE local transaction: refund succeeded (§4.5) | `Note` over `Payment` at Block A step 26 and Block B step 17. |

Active `HELD` release is Inventory-internal via separate
idempotent commands, not a message in either block
(§3.4.4.1). Block B draws no new Catalog or Inventory
commit: the repeat cancel returns the original result
and sales are already closed. Block B declares 7
participants (no `Inventory` — Checkpoint 2 already
closed sales); in both blocks the used-participant
set equals the declared set.

## Checkpoint table

Checkpoints are explicitly marked by `Note` lines
beginning `Checkpoint` in the diagrams. A checkpoint is
a durable local record written AFTER the remote
confirmation it marks; resume never redoes a checkpointed
unit. No checkpoint store schema is invented beyond
"one row per compensation unit" (plan 8.2-04).

| Checkpoint | Where recorded | What is durable after it | What a resume does with it |
|---|---|---|---|
| 1 — Catalog `CANCELLED` commit | Catalog (local record) | `CANCELLED` recorded for the event | Skips the transition: a repeat cancel with the same key returns the original result (Block B step 3). |
| 2 — Inventory sales-close commit | Inventory (local record) | Sales closed; new hold/allocate rejected | Skips the close: sales are already closed on resume (Block B step 7). |
| 3 — compensation unit after refund success | Cancellation progress/checkpoint record (one row per compensation unit) | Refund success for that unit's `bookingId` | Skips the unit entirely: no second `START_REFUND` or refund for that unit (Block B step 6). |
| 4 — completion (all units checkpointed) | Cancellation progress/checkpoint record | Every compensation unit checkpointed | Nothing left to redo; only outbox notifications and operator visibility remain (§4.8 step 5). |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §4.8, §3.5.4, §4.5, §3.4.4.1.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Catalog records `CANCELLED` | After the Catalog commit (Checkpoint 1), before `close sales` reaches Inventory (Block A step 6). | A repeat `cancel event` with the same cancel idempotency key returns the original result; resumption starts from the durable `CANCELLED` record and does not redo the transition. | Exactly one `CANCELLED` transition; a crash before this commit leaves no durable cancellation, so the organizer retries with the same key. |
| (b) Inventory closes sales | After the Inventory commit (Checkpoint 2), before `start cancellation` reaches the CancellationWorkflow (Block A step 11). | Resumption reads the checkpoints first and skips the sales close: sales are already closed, Inventory is not touched, and new hold/allocate stays rejected. | Exactly one sales-close transition; `ALLOCATED` is untouched and no release happens on an unknown payment result. |
| (c) Booking records refund start | After the Booking commit, before the `RefundWorkflow` runs (Block A step 17). | `RefundWorkflow` with `WorkflowId = refund-{bookingId}` and `REJECT_DUPLICATE`; resumption starts only unfinished compensation units and reuses the same stable `refundOperationId` for a unit. | Exactly one `START_REFUND` per unit; no second refund workflow for a started unit. |
| (d) Ticketing annuls tickets | After the Ticketing commit, before `refund` reaches Payment (Block A step 22). | Ticketing serves the durable `CANCELLED` state; a repeated check-and-cancel changes nothing, and the refund proceeds only after annulment. | Exactly one annulment per unit, before the refund; a `USED` ticket blocks automatic refund (OPEN — OQ-06). |
| (e) Payment records refund success | After the Payment commit, before Checkpoint 3 is recorded for the unit (Block A step 29). | The checkpoint is written only after the refund success; resumption reads checkpoints first and skips checkpointed units entirely, so no second `START_REFUND` or refund is issued for them. | Exactly one successful refund per unit; tickets become `REFUNDED` only after this success. |
## Invariants preserved

- `CANCELLED` is the only terminal event state; the
  drawn entry is from `ON_SALE` (event-state 1.4-10).
  Cancellation from `DRAFT` / `PUBLISHING` has no
  inventory or orders to compensate, and cancellation
  from `SALES_CLOSED` follows the same close-sales step
  first; neither entry is drawn.
- Sales close atomically before compensation starts:
  new hold/allocate are rejected after the Inventory
  commit; active `HELD` are released by separate
  idempotent commands; `ALLOCATED` is never released
  while a payment result is unknown (§3.4.4.1, §4.8
  step 2, coding-rules §1–§2).
- One order = one independent compensation unit. For
  the representative `CONFIRMED` order, `START_REFUND`
  (`refund-{bookingId}`, `REJECT_DUPLICATE`) is sent
  once; ticket annulment (`ISSUED → CANCELLED`, none
  `USED`) happens strictly before the single refund
  request; `REFUNDED` tickets and a `CANCELLED` Booking
  follow only after `refund SUCCEEDED` (§3.5.4, §4.5).
- Full-order refunds only in MVP; each refund carries
  its own `refundOperationId` linked to the original
  `captureOperationId` (§4.5).
- A checkpoint is recorded only AFTER the refund
  success it marks. On resume, checkpoints are read
  first and only unfinished units are compensated: a
  repeat launch creates no duplicate refunds and each
  payment is compensated exactly once (§4.8 step 5,
  §11.2 scenarios 17 and 29).
- Each boundary is a local transaction in the owning
  module; no transaction spans a message, and no
  transaction spans the whole event cancellation
  (§4.5, coding-rules §4). PostgreSQL remains the
  authoritative source for inventory state.
- No forbidden edge exists: there is no
  `Payment → Inventory`, `Catalog → Payment`,
  `Catalog → Ticketing` or `Organizer → Inventory` /
  `Organizer → Booking` message in either block.

## Unresolved / deferred

This diagram decides nothing that is still open. No
register entry is mapped for 1.5-14 in
`tools/risks_task_map.json`. The following are cited
only; their owners and closing gates are in
`docs/architecture/risks.md`.

- `OPEN — OQ-06` — refund policy after event start/end
  and handling of already-used tickets (closing ADR-015).
  Cited, not decided: Block A marks that a `USED` ticket
  blocks automatic refund and draws no exception path;
  Block B applies the same guard for the unfinished unit.
- `OPEN — OQ-12` — terminal Booking state after
  completed compensation (`CANCELLED` vs `FAILED`, and
  under which conditions). Cited, not decided: Block A
  marks the terminal state as not drawn and states only
  that `CANCELLED` (Booking) follows a successful refund
  per §4.5 / §3.5.4.
- Fenced to sibling tasks, not drawn here: per-order
  authorize/capture arbitration detail (1.5-11);
  recovery after a crash at each commit beyond
  checkpoint resume: see [Recovery paths](#recovery-paths); partial refunds (not MVP,
  §4.5); the refund protocol at the PSP boundary (only
  the parallelism limit is noted). No messages are
  invented for these fences.

## Verification

Verification was run in the `wt/1.5-14` worktree for
this task (1.5-14, single file). The exact commands
and observed results are recorded below after the
checks were executed. The Block B participant-set
correction (7 declared, no `Inventory`) is included
in the results below.

1. Structural check plus Kroki render (scratch script,
   not committed), POSTing both fenced `mermaid` blocks
   to `https://kroki.io/mermaid/svg` with a browser
   `User-Agent`:

   ```bash
   python3 <scratch>/verify_1514.py docs/diagrams/event-cancellation-resumption.md
   ```

   Observed: `mermaid blocks: 2`. Block 1
   `declared=['Organizer', 'Catalog', 'Inventory',
   'CancellationWorkflow', 'Booking', 'RefundWorkflow',
   'Ticketing', 'Payment']`, `used` equals the declared
   set, `messages=8`, refund requests
   (RefundWorkflow → Payment) `=1`, annulment index 5 <
   refund index 6, `notes=23 note_lengths=[105, 88, 90,
   80, 99, 105, 82, 88, 98, 93, 93, 101, 95, 84, 97, 78,
   93, 88, 74, 91, 109, 107, 116]` (all ≤ 140); `Kroki
   block 1: HTTP 200, bytes=42362, has <svg: True`,
   `present`: all 8 participants plus `cancel event`,
   `close sales`, `start cancellation`, `START_REFUND`,
   `cancel issued tickets`, `refund`, `SUCCEEDED`: True.
   Block 2 `declared=['Organizer', 'Catalog',
   'CancellationWorkflow', 'Booking', 'RefundWorkflow',
   'Ticketing', 'Payment']` (7 — no `Inventory`, as
   Checkpoint 2 already closed sales), `used` equals
   the declared set, `messages=7`, refund requests `=1`,
   annulment index 4 < refund index 5,
   `START_REFUND in Block B: 1`, `notes=12
   note_lengths=[107, 98, 82, 108, 101, 98, 99, 96, 105,
   88, 109, 112]` (all ≤ 140); `Kroki block 2: HTTP 200,
   bytes=36170, has <svg: True`, `present`: all 7
   participants plus `cancel event`, `resume
   cancellation`, `START_REFUND`, `cancel issued
   tickets`, `refund`, `SUCCEEDED`: True. `Checkpoint
   notes across file: 6` (Checkpoint 1, 2, 3, 4 in
   Block A; Checkpoint and Checkpoint 4 in Block B);
   `RESULT: PASS`; exit `0`. Message-order rows: 31
   (Block A) + 19 (Block B) = 50; commit-boundary rows:
   5; checkpoint-table rows: 4.

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All checks were re-run after recording these results in
this section and passed again with the same output.

No other tests were run: there is no Catalog, Inventory,
Booking, Payment or Ticketing code in this task
(diagram only, block 1.5), so unit / integration /
ArchUnit suites are not applicable and none is claimed
as passed.
