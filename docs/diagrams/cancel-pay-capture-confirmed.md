# Cancel / Pay / Capture / CONFIRMED Race — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-11**). The diagram below is derived primarily from
> Technical Specification v2.14 §3.5.4 (cancel arbitration) and
> §4.5 (cancellation and refund), with supporting rules from
> §3.5.3, §3.5.5 and §5.5, and `docs/architecture/coding-rules.md`
> §1–§2 and §4. No implementation code exists; this file is not
> evidence of implementation. Two blocks are drawn, one per
> arbitration winner. The winner is decided by commit order only —
> there is no fixed priority; the losing transition's conditional
> guard fails and it changes no state.

## Purpose

Show, in order, how the `cancel` / `pay` / `capture` / `CONFIRMED`
race is arbitrated from the same precondition — `pay` accepted
first (`PAY_REQUESTED` recorded with an idempotency key and
aggregate version), authorize confirmed, capture sent (or
`CAPTURE_UNKNOWN`), resource `ALLOCATED`, and no cancel intent
recorded yet. Block A: the cancel intent commits first, so the
conditional `CONFIRMED` guard fails, `CONFIRMED` is never entered,
and the flow fixes `ALLOCATED -> SOLD` before refunding. Block B:
`CONFIRMED` commits first, so the later `cancel` is rerouted to
`START_REFUND` and a `RefundWorkflow`, and `CANCELLED` is entered
only after a successful refund. In both blocks ticket cancellation
precedes the refund, and the resource returns to sale only after
a successful refund and ticket annulment. The diagram makes the
commit boundaries unambiguous: one local transaction per boundary
in the owning module. No transaction spans any message.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4, both closed), task 1.5-11: cancel / pay / capture /
  `CONFIRMED` race; done criterion: arbitration shown.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.5.4 (primary:
  `pay` / `cancel` recorded in Booking with idempotency key and
  aggregate version, serialized by optimistic locking / conditional
  transitions; `CONFIRMED` is conditional on no cancel intent
  recorded; after capture is sent or at `CAPTURE_UNKNOWN` cancel
  becomes `CANCEL_REQUESTED` and the resource stays `ALLOCATED`;
  on trustworthy capture success `ALLOCATED -> SOLD` is fixed
  first, then refund; during issuance cancel creates no second
  parallel flow — resolve issuance first; post-`CONFIRMED` cancel
  creates `START_REFUND` (`RefundWorkflow`,
  `WorkflowId = refund-{bookingId}`, `REJECT_DUPLICATE`), not a
  Signal to the finished Booking Workflow, chain
  `CONFIRMED -> CANCEL_REQUESTED -> CANCELLED`, `CANCELLED` only
  after a successful refund; a `USED` ticket forbids automatic
  refund without a separate business policy), §4.5 (client gets
  `202` + current status, no assumption that compensation is
  complete; tickets `ISSUED -> CANCELLED` atomically, none
  `USED`, BEFORE refund; resource returns to sale only after
  successful refund + annulment, if sales open), §3.5.3 / §5.5
  (`CONFIRMED` only after confirmed capture + `SOLD` + issuance
  for every order unit), §3.5.5 (stable operation IDs; separate
  `paymentOperationId` for authorize / capture / void / refund).
- [docs/diagrams/booking-state.md](booking-state.md) —
  Concurrent-transition table (1.4-03): `cancel` vs `confirm`
  row — a recorded cancel intent beats `confirm`, a committed
  `CONFIRMED` reroutes `cancel` to `START_REFUND`; `pay` vs
  `cancel` row — first durable intent committed wins.
- [docs/diagrams/unknown-capture.md](unknown-capture.md) —
  status inquiry (`getOperationStatus`) reusing the same
  `captureOperationId` (supporting only).
- [docs/diagrams/expiry-vs-allocate.md](expiry-vs-allocate.md) —
  two-block race format, `%%{init}` font, `Note` length limit and
  commit-boundary tables (supporting only).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is the
  authoritative source for inventory; `CONFIRMED` only after
  confirmed capture + `SOLD` + issuance; unknown outcome is not
  failure; no release on assumption), §4 (local transactions
  only; no transaction across a call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-11 in `tools/risks_task_map.json` (unmapped). Related
  entries `OPEN — OQ-12` and `OPEN — OQ-13` are cited, not
  decided, in [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per arbitration winner. Block A
declares exactly 6 participants, in order: `Client`, `Booking`,
`Workflow`, `Payment`, `Inventory`, `Ticketing`. Block B declares
exactly 7 participants, in order: `Client`, `Booking`,
`Workflow`, `Payment`, `Inventory`, `Ticketing`,
`RefundWorkflow`. No other participant is declared or
auto-created in either block. Both blocks use an enlarged 18px
font via the top-level `fontSize` in the `%%{init}%%` directive,
as the first line, followed by `sequenceDiagram`. `Note` texts
carry only the key fact and stay at or under 140 characters
(full line, indent included); exhaustive guard detail stays in
the Message order and Commit boundaries tables below. There is
no `alt` / `else` in either block. No transaction spans any
message.

### Block A — cancel intent commits first (cancel wins)

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Client
    participant Booking
    participant Workflow
    participant Payment
    participant Inventory
    participant Ticketing

    Note over Booking: Precondition - pay accepted first, PAY_REQUESTED recorded, authorize confirmed, capture sent, ALLOCATED
    Client->>Booking: cancel (bookingId, cancel idempotency key)
    Note over Booking: Commit boundary (a) - ONE local Booking transaction, cancel intent recorded to CANCEL_REQUESTED
    Booking-->>Client: CANCEL_REQUESTED accepted (bookingId)
    Workflow->>Payment: getOperationStatus (captureOperationId)
    Payment-->>Workflow: capture SUCCEEDED (captureOperationId)
    Workflow->>Inventory: confirmSold (reservationId, bookingId)
    Note over Inventory: Commit boundary (b) - ONE local Inventory transaction, ALLOCATED to SOLD
    Inventory-->>Workflow: SOLD confirmed (reservationId)
    Workflow->>Ticketing: resolve issuance result (ticketIssuanceId)
    Ticketing-->>Workflow: issuance result (ticketIssuanceId)
    Workflow->>Ticketing: cancel issued tickets (bookingId)
    Ticketing-->>Workflow: tickets cancelled (bookingId)
    Workflow->>Payment: refund (refundOperationId, linked to captureOperationId)
    Payment-->>Workflow: refund SUCCEEDED (refundOperationId)
    Note over Inventory: Resource returns to sale only after refund and ticket annulment, if sales open
    Note over Booking: Terminal state after compensation - OPEN - OQ-12 (CANCELLED vs FAILED), not drawn
```

### Block B — CONFIRMED commits first (confirm wins)

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Client
    participant Booking
    participant Workflow
    participant Payment
    participant Inventory
    participant Ticketing
    participant RefundWorkflow

    Note over Booking: Precondition - pay accepted first, PAY_REQUESTED recorded, authorize confirmed, capture sent, ALLOCATED
    Workflow->>Payment: getOperationStatus (captureOperationId)
    Payment-->>Workflow: capture SUCCEEDED (captureOperationId)
    Workflow->>Inventory: confirmSold (reservationId, bookingId)
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, ALLOCATED to SOLD
    Inventory-->>Workflow: SOLD confirmed (reservationId)
    Workflow->>Ticketing: issue tickets (ticketIssuanceId)
    Note over Ticketing: Commit boundary (b) - ONE local Ticketing transaction, issuance for every order unit
    Ticketing-->>Workflow: issuance complete (ticketIssuanceId)
    Note over Booking: Commit boundary (c) - ONE local Booking transaction, conditional CONFIRMED, no cancel intent recorded
    activate Booking
    Workflow->>Booking: confirm (bookingId)
    Booking-->>Workflow: CONFIRMED (bookingId)
    deactivate Booking
    Client->>Booking: cancel (bookingId, cancel idempotency key)
    Note over Booking: Commit boundary (d) - START_REFUND (refund-{bookingId}, REJECT_DUPLICATE), to CANCEL_REQUESTED
    Booking-->>Client: CANCEL_REQUESTED accepted (bookingId)
    RefundWorkflow->>Ticketing: check and cancel issued tickets (bookingId)
    Ticketing-->>RefundWorkflow: tickets cancelled (bookingId)
    RefundWorkflow->>Payment: refund (refundOperationId, linked to captureOperationId)
    Payment-->>RefundWorkflow: refund SUCCEEDED (refundOperationId)
    Note over Booking: Commit boundary (e) - ONE local Booking transaction, CANCELLED only after successful refund
    RefundWorkflow->>Booking: mark CANCELLED (bookingId)
    Booking-->>RefundWorkflow: CANCELLED (bookingId)
    Note over Inventory: Resource returns to sale only after refund and ticket annulment, if sales open
```

## Message order

One row per numbered step of each block, in execution order.
`Note` rows are marked as `Note`. Operation IDs shown in a step
are the IDs labelled on that message or `Note`.

### Block A — cancel intent commits first (cancel wins)

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Booking) | Precondition: `pay` accepted FIRST — `PAY_REQUESTED` recorded with idempotency key and aggregate version (§3.5.4, §4.5); authorize confirmed; capture sent (or `CAPTURE_UNKNOWN`); resource `ALLOCATED`; no cancel intent recorded yet | `bookingId`, `reservationId`, `captureOperationId`. |
| 2 | Client → Booking | `cancel` — cancel idempotency key; first durable intent wins by commit order | `bookingId`. |
| 3 | — (`Note` over Booking) | Commit boundary (a): ONE local Booking transaction, conditional transition on aggregate version — cancel intent recorded → `CANCEL_REQUESTED`. The `CONFIRMED` guard (no cancel intent) now fails | `bookingId`. |
| 4 | Booking → Client | `CANCEL_REQUESTED accepted` — `202` + current status; no assumption that compensation is complete | `bookingId`. |
| 5 | Workflow → Payment | `getOperationStatus` — inquiry reusing the SAME `captureOperationId`; no new capture is created | `captureOperationId`. |
| 6 | Payment → Workflow | `capture SUCCEEDED` — trustworthy result only | `captureOperationId`. |
| 7 | Workflow → Inventory | `confirmSold` | `reservationId`, `bookingId`. |
| 8 | — (`Note` over Inventory) | Commit boundary (b): ONE local Inventory transaction, `ALLOCATED -> SOLD`, fixed BEFORE any refund | `reservationId`. |
| 9 | Inventory → Workflow | `SOLD confirmed` | `reservationId`. |
| 10 | Workflow → Ticketing | `resolve issuance result` — resolve the in-flight issuance first; NO second parallel flow, NO new issuance effect | `ticketIssuanceId`. |
| 11 | Ticketing → Workflow | `issuance result` — issuance completed for all units | `ticketIssuanceId`. |
| 12 | Workflow → Ticketing | `cancel issued tickets` — Ticketing atomically checks none `USED`, then `ISSUED -> CANCELLED` | `bookingId`. |
| 13 | Ticketing → Workflow | `tickets cancelled` | `bookingId`. |
| 14 | Workflow → Payment | `refund` — `refundOperationId` is DISTINCT from `captureOperationId`, linked to it | `refundOperationId`, `captureOperationId`. |
| 15 | Payment → Workflow | `refund SUCCEEDED` | `refundOperationId`. |
| 16 | — (`Note` over Inventory) | Resource returns to sale only after successful refund + ticket annulment, if sales open (post-refund housekeeping — no message, no caller named) | `reservationId`. |
| 17 | — (`Note` over Booking) | Terminal state after completed compensation — `OPEN — OQ-12` (`CANCELLED` vs `FAILED`), NOT drawn as a transition | `bookingId`. |

Block A draws exactly 12 messages and 5 `Note`s: exactly one
`cancel` command, exactly one `confirmSold`, exactly one
`refund`. No message carries `CONFIRMED` — the state is never
entered. `SOLD` (step 9) precedes `refund` (step 14); ticket
cancellation (step 13) precedes `refund`. There is no
`RefundWorkflow`, `PSP`, `Relay`, `Dispatcher` or `Sweeper`
participant.

### Block B — CONFIRMED commits first (confirm wins)

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Booking) | Precondition: same as Block A step 1 — `pay` accepted FIRST, `PAY_REQUESTED` recorded with idempotency key and aggregate version; authorize confirmed; capture sent (or `CAPTURE_UNKNOWN`); resource `ALLOCATED`; no cancel intent recorded yet | `bookingId`, `reservationId`, `captureOperationId`. |
| 2 | Workflow → Payment | `getOperationStatus` — inquiry reusing the SAME `captureOperationId` | `captureOperationId`. |
| 3 | Payment → Workflow | `capture SUCCEEDED` — trustworthy result only | `captureOperationId`. |
| 4 | Workflow → Inventory | `confirmSold` | `reservationId`, `bookingId`. |
| 5 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, `ALLOCATED -> SOLD` | `reservationId`. |
| 6 | Inventory → Workflow | `SOLD confirmed` | `reservationId`. |
| 7 | Workflow → Ticketing | `issue tickets` — idempotent issuance | `ticketIssuanceId`. |
| 8 | — (`Note` over Ticketing) | Commit boundary (b): ONE local Ticketing transaction, issuance for every order unit | `ticketIssuanceId`. |
| 9 | Ticketing → Workflow | `issuance complete` | `ticketIssuanceId`. |
| 10 | — (`Note` over Booking) | Commit boundary (c): ONE local Booking transaction, conditional `CONFIRMED` — confirmed capture + `SOLD` + issuance, NO cancel intent recorded | `bookingId`. |
| 11 | Workflow → Booking | `confirm` — `activate` / `deactivate Booking` around ONLY this exchange (steps 11–12) | `bookingId`. |
| 12 | Booking → Workflow | `CONFIRMED` | `bookingId`. |
| 13 | Client → Booking | `cancel` — arrives AFTER `CONFIRMED` committed | `bookingId`. |
| 14 | — (`Note` over Booking) | Commit boundary (d): ONE local Booking transaction — post-`CONFIRMED` cancel → `START_REFUND` (`WorkflowId = refund-{bookingId}`, `REJECT_DUPLICATE`), NOT a Signal to the finished Booking Workflow → `CANCEL_REQUESTED` | `bookingId`. |
| 15 | Booking → Client | `CANCEL_REQUESTED accepted` — `202` + current status | `bookingId`. |
| 16 | RefundWorkflow → Ticketing | `check and cancel issued tickets` — atomically verify none `USED` (a `USED` ticket forbids automatic refund — separate business policy, §4.5, Note only), then `ISSUED -> CANCELLED` BEFORE refund | `bookingId`. |
| 17 | Ticketing → RefundWorkflow | `tickets cancelled` | `bookingId`. |
| 18 | RefundWorkflow → Payment | `refund` — `refundOperationId` distinct from `captureOperationId`, linked to it | `refundOperationId`, `captureOperationId`. |
| 19 | Payment → RefundWorkflow | `refund SUCCEEDED` | `refundOperationId`. |
| 20 | — (`Note` over Booking) | Commit boundary (e): ONE local Booking transaction — `CANCELLED` only after successful refund | `bookingId`. |
| 21 | RefundWorkflow → Booking | `mark CANCELLED` | `bookingId`. |
| 22 | Booking → RefundWorkflow | `CANCELLED` | `bookingId`. |
| 23 | — (`Note` over Inventory) | Resource returns to sale only after successful refund + ticket annulment, if sales open (no message) | `reservationId`. |

Block B draws exactly 16 messages and 7 `Note`s. `CONFIRMED`
(step 12) is strictly before the `cancel` message (step 13).
`START_REFUND` appears exactly once, as a `Note` fact at step
14 — there is no message to `Workflow` for it and no `Signal`
message anywhere. There are no messages FROM `Workflow` after
step 12: the Booking Workflow has finished. Exactly one
`confirmSold`, exactly one `refund`; ticket cancellation
(step 17) precedes `refund` (step 18); `CANCELLED` (step 22)
comes only after `refund SUCCEEDED` (step 19).

## Commit boundaries

Each boundary is a local transaction in the owning module. No
transaction spans any message. Block A draws exactly 2
boundaries; Block B draws exactly 5.

| Boundary | Block | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Booking cancel-intent transaction | A | Booking | ONE local transaction, conditional transition on aggregate version: cancel intent recorded → `CANCEL_REQUESTED`; the `CONFIRMED` guard (no cancel intent) now fails | `Note` over `Booking` at Block A step 3. |
| (b) Inventory `confirmSold` transaction | A | Inventory | ONE local transaction: `ALLOCATED -> SOLD`, fixed BEFORE any refund | `Note` over `Inventory` at Block A step 8. |
| (a) Inventory `confirmSold` transaction | B | Inventory | ONE local transaction: `ALLOCATED -> SOLD` | `Note` over `Inventory` at Block B step 5. |
| (b) Ticketing issuance transaction | B | Ticketing | ONE local transaction: issuance for every order unit, idempotent by `ticketIssuanceId` | `Note` over `Ticketing` at Block B step 8. |
| (c) Booking `CONFIRMED` transaction | B | Booking | ONE local transaction, conditional `CONFIRMED`: confirmed capture + `SOLD` + issuance, NO cancel intent recorded | `Note` over `Booking` at Block B step 10, with `activate` / `deactivate` around steps 11–12. |
| (d) Booking `START_REFUND` transaction | B | Booking | ONE local transaction: post-`CONFIRMED` cancel → `START_REFUND` (`WorkflowId = refund-{bookingId}`, `REJECT_DUPLICATE`) → `CANCEL_REQUESTED` | `Note` over `Booking` at Block B step 14. |
| (e) Booking `CANCELLED` transaction | B | Booking | ONE local transaction: `CANCELLED` only after successful refund | `Note` over `Booking` at Block B step 20. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.5.4, §4.5, §3.12, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Booking cancel-intent transaction (Block A) | After the Booking commit, before the `CANCEL_REQUESTED accepted` reply (Block A step 4). | Booking keeps the durable cancel intent; a repeat `cancel` with the same idempotency key returns the original result. The Workflow re-inquires by the same `captureOperationId` and creates no new capture. | First durable intent wins by commit order; the `CONFIRMED` guard (no cancel intent) now fails, so `CONFIRMED` is never entered on this path. |
| (b) Inventory `confirmSold` transaction (Block A) | After the Inventory commit, before the `SOLD confirmed` reply (Block A step 9). | Temporal deterministic replay from history; a repeated `confirmSold` is guarded by `reservationId` match against an already-`SOLD` resource and changes nothing. | Exactly one `ALLOCATED → SOLD` transition, fixed before any refund. |
| (a) Inventory `confirmSold` transaction (Block B) | After the Inventory commit, before the `SOLD confirmed` reply (Block B step 6). | Temporal deterministic replay from history; a repeated `confirmSold` is guarded by `reservationId` match against an already-`SOLD` resource and changes nothing. | Exactly one `ALLOCATED → SOLD` transition, only on a trustworthy capture success. |
| (b) Ticketing issuance transaction (Block B) | After the Ticketing commit, before the `issuance complete` reply (Block B step 9). | Temporal deterministic replay from history; repeated issuance is idempotent by `ticketIssuanceId`. | Issuance for every order unit happens once; no duplicate active ticket. |
| (c) Booking `CONFIRMED` transaction (Block B) | After the Booking commit, before the `confirm` exchange (Block B steps 11–12). | Temporal deterministic replay from history; the conditional `CONFIRMED` guard (confirmed capture + `SOLD` + issuance, no cancel intent) was evaluated at the commit, and a repeat confirm against the durable `CONFIRMED` state changes nothing. | `CONFIRMED` is written once; a later `cancel` takes the `START_REFUND` path, not a second confirmation. |
| (d) Booking `START_REFUND` transaction (Block B) | After the Booking commit, before the `CANCEL_REQUESTED accepted` reply (Block B step 15). | `RefundWorkflow` with `WorkflowId = refund-{bookingId}` and `REJECT_DUPLICATE`; a repeat `cancel` with the same idempotency key returns the original result and starts no second refund workflow. | Exactly one refund workflow; no Signal is sent to the finished Booking Workflow. |
| (e) Booking `CANCELLED` transaction (Block B) | After the Booking commit, before the `CANCELLED` reply (Block B steps 21–22). | The RefundWorkflow re-checks the durable Booking state by `bookingId`; a repeat mark against an already-`CANCELLED` booking changes nothing. | `CANCELLED` is written only after a successful refund, never on assumption. |
## Invariants preserved

- `pay` / `cancel` are recorded in Booking with an idempotency
  key and aggregate version, serialized by optimistic locking /
  conditional transitions; the race winner is decided by commit
  order only, with no fixed priority (§3.5.4, §4.5; 1.4-03
  Concurrent-transition table).
- `CONFIRMED` is conditional on no cancel intent being recorded,
  and only after confirmed capture + Inventory `SOLD` + issuance
  for every order unit (§3.5.3, §3.5.4, §5.5).
- After capture is sent or at `CAPTURE_UNKNOWN`, cancel becomes
  `CANCEL_REQUESTED` and the resource stays `ALLOCATED` until a
  trustworthy capture result; the resource is never released on
  assumption (§3.5.4, §4.5, §5.5).
- On trustworthy capture success, `ALLOCATED -> SOLD` is fixed
  first, then refund; the resource stays unavailable until the
  refund and ticket annulment are confirmed (§3.5.4, §4.5).
- During issuance, cancel creates no second parallel flow — the
  issuance result is resolved first (§3.5.4).
- Ticket cancellation (`ISSUED -> CANCELLED`, atomically, none
  `USED`) happens BEFORE the refund (§4.5); a `USED` ticket is
  never auto-refunded without a separate business policy
  (§3.5.4, §4.5).
- Post-`CONFIRMED` cancel goes through `START_REFUND` /
  `RefundWorkflow` (`WorkflowId = refund-{bookingId}`,
  `REJECT_DUPLICATE`) — never a Signal to the finished Booking
  Workflow — and `CANCELLED` is entered only after a successful
  refund (§3.5.4, §4.5).
- The client gets `202` + current status; no response assumes
  compensation is complete (§4.5).
- Operation IDs are stable and distinct per operation: the
  inquiry reuses the same `captureOperationId`, and
  `refundOperationId` is distinct from `captureOperationId`
  (§3.5.5, §3.6.1).
- Each boundary is a local transaction in the owning module; no
  transaction spans a message (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The following
are cited only; their owners and closing gates are in
`docs/architecture/risks.md`. No register entry is mapped
for 1.5-11 in `tools/risks_task_map.json`.

- `OPEN — OQ-12` — terminal state after completed compensation
  (`CANCELLED` vs `FAILED`, and under which conditions). Cited,
  not decided: Block A ends with a `Note` marking the terminal
  state undecided (step 17) and draws no terminal transition;
  Block B draws `CANCELLED` only for the post-`CONFIRMED`
  refund chain, which §3.5.4 / §4.5 specify explicitly.
- `OPEN — OQ-13` — race precedence for `pay` / `cancel` /
  expiry / confirmation, winner per pair (closing gate
  ADR-010). Cited, not decided: the conditional-guard rule of
  §3.5.4 is drawn as specified, but this diagram does not close
  OQ-13.
- Fenced to sibling tasks, not drawn here: pre-authorize
  cancel (release hold via Inventory), unknown authorize /
  `REQUIRES_ACTION` deadline (`VOID` intent, release by TTL)
  and authorize → capture `VOID` (§3.5.4 stage rules; 1.5-05,
  1.5-07, 1.5-10); expiry vs allocate (1.5-06); unknown-capture
  reconciliation mechanics (§3.12 / §3.13; 1.5-08). Crash
  recovery at each commit boundary: see [Recovery paths](#recovery-paths); partial refunds —
  not MVP (§4.5); event cancellation (1.5-14). A cancel intent
  committed BEFORE `pay` (pay rejected, no `PAY_REQUESTED`) is
  likewise fenced — covered by the 1.4-03 Concurrent-transition
  table (`pay` vs `cancel` row), not drawn here.
- Beyond those fences and the two `OPEN — OQ-<nn>` citations
  above, **none deferred**: no new deferral is introduced by
  this diagram.

## Verification

Verification was run in the `wt/1.5-11` worktree for this
task (1.5-11, new file only). The exact commands and observed
results are recorded below.

1. Structural check plus Kroki render (scratch script, not
   committed), POSTing both fenced `mermaid` blocks to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/verify_1511.py docs/diagrams/cancel-pay-capture-confirmed.md
   ```

   Observed: `mermaid blocks: 2`; both blocks start with the
   exact init directive `%%{init: {"fontSize": 18}}%%`, second
   line `sequenceDiagram`. Block A `declared: ['Client',
   'Booking', 'Workflow', 'Payment', 'Inventory', 'Ticketing']`,
   `used: ['Booking', 'Client', 'Inventory', 'Payment',
   'Ticketing', 'Workflow']` — declared == used. Block B
   `declared: ['Client', 'Booking', 'Workflow', 'Payment',
   'Inventory', 'Ticketing', 'RefundWorkflow']`, `used:
   ['Booking', 'Client', 'Inventory', 'Payment',
   'RefundWorkflow', 'Ticketing', 'Workflow']` — declared ==
   used. Block A messages in order: `Client->>Booking: cancel
   (bookingId, cancel idempotency key)`,
   `Booking-->>Client: CANCEL_REQUESTED accepted (bookingId)`,
   `Workflow->>Payment: getOperationStatus (captureOperationId)`,
   `Payment-->>Workflow: capture SUCCEEDED (captureOperationId)`,
   `Workflow->>Inventory: confirmSold (reservationId, bookingId)`,
   `Inventory-->>Workflow: SOLD confirmed (reservationId)`,
   `Workflow->>Ticketing: resolve issuance result
   (ticketIssuanceId)`, `Ticketing-->>Workflow: issuance result
   (ticketIssuanceId)`, `Workflow->>Ticketing: cancel issued
   tickets (bookingId)`, `Ticketing-->>Workflow: tickets
   cancelled (bookingId)`, `Workflow->>Payment: refund
   (refundOperationId, linked to captureOperationId)`,
   `Payment-->>Workflow: refund SUCCEEDED (refundOperationId)` —
   12 messages / 5 Notes, exactly one `cancel` command, one
   `confirmSold`, one `refund`, no message carrying `CONFIRMED`,
   `SOLD` and ticket cancellation before `refund`, no
   `activate` / `deactivate`. Block B messages in order:
   `Workflow->>Payment: getOperationStatus (captureOperationId)`,
   `Payment-->>Workflow: capture SUCCEEDED (captureOperationId)`,
   `Workflow->>Inventory: confirmSold (reservationId, bookingId)`,
   `Inventory-->>Workflow: SOLD confirmed (reservationId)`,
   `Workflow->>Ticketing: issue tickets (ticketIssuanceId)`,
   `Ticketing-->>Workflow: issuance complete (ticketIssuanceId)`,
   `Workflow->>Booking: confirm (bookingId)`,
   `Booking-->>Workflow: CONFIRMED (bookingId)`,
   `Client->>Booking: cancel (bookingId, cancel idempotency
   key)`, `Booking-->>Client: CANCEL_REQUESTED accepted
   (bookingId)`, `RefundWorkflow->>Ticketing: check and cancel
   issued tickets (bookingId)`, `Ticketing-->>RefundWorkflow:
   tickets cancelled (bookingId)`, `RefundWorkflow->>Payment:
   refund (refundOperationId, linked to captureOperationId)`,
   `Payment-->>RefundWorkflow: refund SUCCEEDED
   (refundOperationId)`, `RefundWorkflow->>Booking: mark
   CANCELLED (bookingId)`, `Booking-->>RefundWorkflow:
   CANCELLED (bookingId)` — 16 messages / 7 Notes, `CONFIRMED`
   strictly before `cancel`, exactly one `START_REFUND` (as a
   `Note` fact), no messages FROM `Workflow` after `CONFIRMED`,
   `activate` / `deactivate` only around the `confirm`
   exchange. Per block: no forbidden sender → receiver pair,
   no `PSP` / `Relay` / `Dispatcher` / `Sweeper` / `Signal` /
   `VOID` / `release` token, no `alt` / `else`. `note lengths:
   [126, 118, 97, 103, 104]` (Block A) and `[126, 97, 109, 124,
   117, 114, 103]` (Block B), all `<= 140`. `Message order rows
   Block A: 17`; `Message order rows Block B: 23`; `Commit
   boundaries rows: 7`; `RESULT: PASS`. Kroki: `Kroki block 1:
   HTTP 200, bytes=34385, has <svg: True`; `Kroki block 2: HTTP
   200, bytes=38424, has <svg: True`; `KROKI: PASS`; exit `0`.

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit
   `0`.

No other tests were run: there is no Booking / Payment /
Inventory / Ticketing code in this task (diagram only,
block 1.5), so unit / integration / ArchUnit suites are not
applicable and none is claimed as passed.
