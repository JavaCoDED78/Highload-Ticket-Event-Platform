# Refund vs Validation — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-12**). The diagram below is derived primarily from
> Technical Specification v2.14 §4.5 (cancellation and refund) and
> §4.6 (ticket validation), with supporting rules from §3.7, §5.4
> and §5.5, and `docs/architecture/coding-rules.md` §1–§2 and §4.
> No implementation code exists; this file is not evidence of
> implementation. Two blocks are drawn, one per race winner. The
> winner is decided by commit order only — there is no fixed
> priority; the losing transition's conditional guard fails and it
> changes no state. Done criterion: exactly one transition out of
> `ISSUED`.

## Purpose

Show, from the same precondition — ticket `ISSUED`, Booking
`CONFIRMED`, capture succeeded, a post-`CONFIRMED` cancel has
started a `RefundWorkflow`, and a validation attempt is concurrent
— how the two competing exits from `ISSUED` are arbitrated by the
Ticketing conditional atomic transition. Block A: validation
commits first (`ISSUED -> USED`), so refund annulment is refused
and no refund is sent. Block B: refund annulment commits first
(`ISSUED -> CANCELLED`, before the refund), so the later
validation is rejected and `REFUNDED` follows only after a
successful refund. The diagram makes the commit boundaries
unambiguous: one local transaction per boundary in the owning
module (Ticketing for both ticket transitions). No transaction
spans any message.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4), task 1.5-12: refund vs validation; done
  criterion: one transition out of `ISSUED`.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.5 (primary for
  refund annulment: after `CONFIRMED` a cancel goes through
  `RefundWorkflow`; Ticketing atomically checks no ticket of
  the order is `USED`, then moves all `ISSUED -> CANCELLED`
  *before* sending the refund; after a successful refund
  tickets become `REFUNDED`; on a failed/unknown refund the
  ticket stays `CANCELLED` and the resource stays unavailable
  until the case resolves; a used ticket is never returned
  automatically — exceptions only via a separate
  organizer/event policy and a manual audited operation; MVP
  supports full-order refunds only, partial refunds are a
  later extension; each refund operation has its own
  idempotency key and link to the original capture), §4.6
  (validation: scanner sends the ticket token with
  `gateId`/`deviceId`, conditional atomic `ISSUED -> USED`,
  `ACCEPTED` only to the winner, `ALREADY_USED` / a domain
  refusal to others, audit), §5.4 (the only Ticket status
  list: `ISSUED`, `USED`, `CANCELLED`, `REFUNDED`;
  `ISSUED -> USED` is a one-time operation;
  `ISSUED -> CANCELLED -> REFUNDED` only in that order),
  §3.7 (issuance and validation: unique `ticketId`, stable
  `ticketIssuanceId`; atomic `ISSUED -> USED`; at most one
  active ticket per `(eventId, seatId)` /
  `booking_item_unit_id`), §5.5 (Ticket invariant: one active
  ticket per unit/seat).
- [docs/diagrams/ticket-state.md](ticket-state.md) — the
  Ticket state machine (1.4-09): `USED` is terminal and never
  moves to `CANCELLED` automatically; `CANCELLED`'s only exit
  is `CANCELLED -> REFUNDED` after a successful refund.
- [docs/diagrams/cancel-pay-capture-confirmed.md](cancel-pay-capture-confirmed.md)
  — two-block race format (1.5-11): `RefundWorkflow` calls
  `check and cancel issued tickets` before `refund`, with
  `refundOperationId` distinct from `captureOperationId`.
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the authoritative source; `ISSUED -> USED` at most once
  including under concurrent scans; unknown outcome is not
  failure; a used ticket is not automatically refundable
  unless a separately approved policy explicitly permits
  it), §4 (local transactions only; no transaction across a
  call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-12 in `tools/risks_task_map.json` (unmapped).
  Related entries `OPEN — OQ-06`, `OPEN — OQ-09` and `R-04`
  are cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per winner. Block A declares
exactly 3 participants, in order: `Scanner`, `Ticketing`,
`RefundWorkflow`. Block B declares exactly 4 participants, in
order: `RefundWorkflow`, `Ticketing`, `Payment`, `Scanner`. No
other participant is declared or auto-created in either block.
Both blocks use an enlarged 18px font via the top-level
`fontSize` in the `%%{init}%%` directive, as the first line,
followed by `sequenceDiagram`. `Note` texts carry only the key
fact and stay at or under 140 characters (full line, indent
included); exhaustive guard detail stays in the Message order
and Commit boundaries tables below. There is no `alt` / `else`
and no `activate` / `deactivate` in either block. No
transaction spans any message.

### Block A — validation wins

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Scanner
    participant Ticketing
    participant RefundWorkflow

    Note over Ticketing: Precondition - ticket ISSUED, Booking CONFIRMED, capture succeeded, validation concurrent
    Scanner->>Ticketing: validate (ticket token, gateId, deviceId, ticketId)
    Note over Ticketing: Commit boundary - ONE local Ticketing transaction, conditional atomic ISSUED to USED
    Ticketing-->>Scanner: ACCEPTED (ticketId)
    RefundWorkflow->>Ticketing: check and cancel issued tickets (bookingId)
    Ticketing-->>RefundWorkflow: refused - ticket is USED, no annulment (ticketId)
    Note over Ticketing: USED is terminal - no automatic refund, exceptions only via policy and manual audited operation
```

### Block B — refund annulment wins

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant RefundWorkflow
    participant Ticketing
    participant Payment
    participant Scanner

    Note over Ticketing: Precondition - ticket ISSUED, Booking CONFIRMED, capture succeeded, validation concurrent
    RefundWorkflow->>Ticketing: check and cancel issued tickets (bookingId)
    Note over Ticketing: Commit boundary - ONE local Ticketing transaction, verify no ticket USED, then ISSUED to CANCELLED
    Ticketing-->>RefundWorkflow: tickets cancelled (bookingId)
    RefundWorkflow->>Payment: refund (refundOperationId, linked to captureOperationId)
    Payment-->>RefundWorkflow: refund SUCCEEDED (refundOperationId)
    Note over Ticketing: Commit boundary - ONE local Ticketing transaction, CANCELLED to REFUNDED after refund SUCCEEDED only
    Scanner->>Ticketing: validate (ticket token, gateId, deviceId, ticketId)
    Ticketing-->>Scanner: validate rejected (domain refusal, ticketId)
    Note over Ticketing: Resource returns to sale only after successful refund and annulment, if sales open
```

## Message order

One row per numbered step of each block, in execution order.
`Note` rows are marked as `Note`. Operation IDs shown in a step
are the IDs labelled on that message or `Note`.

### Block A — validation wins

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Ticketing) | Precondition: ticket `ISSUED`, Booking `CONFIRMED`, capture succeeded, a post-`CONFIRMED` cancel has started a `RefundWorkflow`, and a validation attempt is concurrent. Winner = commit order only | `ticketId`, `bookingId`. |
| 2 | Scanner → Ticketing | `validate` — ticket token with `gateId`/`deviceId` (§4.6) | `ticketId`, `gateId`, `deviceId`. |
| 3 | — (`Note` over Ticketing) | Commit boundary (a): ONE local Ticketing transaction, conditional atomic `ISSUED -> USED`. The annulment guard (no ticket of the order `USED`) now fails | `ticketId`. |
| 4 | Ticketing → Scanner | `ACCEPTED` — only the winner (§4.6) | `ticketId`. |
| 5 | RefundWorkflow → Ticketing | `check and cancel issued tickets` — atomically verify no ticket of the order is `USED`, then `ISSUED -> CANCELLED` before the refund (§4.5); here the check fails | `bookingId`. |
| 6 | Ticketing → RefundWorkflow | `refused - ticket is USED, no annulment` — the loser changes no state; no refund is sent | `ticketId`. |
| 7 | — (`Note` over Ticketing) | `USED` is terminal (§5.4); no automatic refund of a used ticket. Exceptions only via a separate organizer/event policy and a manual audited operation (`OPEN — OQ-06`) | `ticketId`. |

Block A draws exactly 4 messages and 3 `Note`s. Exactly one
transition out of `ISSUED` (`-> USED`); `ACCEPTED` appears
once, only here. There is no `refund` message in Block A and
no `Payment`, `Booking` or `Inventory` participant.

### Block B — refund annulment wins

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Ticketing) | Precondition: same as Block A step 1 — ticket `ISSUED`, Booking `CONFIRMED`, capture succeeded, `RefundWorkflow` started, validation concurrent. Winner = commit order only | `ticketId`, `bookingId`. |
| 2 | RefundWorkflow → Ticketing | `check and cancel issued tickets` — atomically verify no ticket of the order is `USED`, then `ISSUED -> CANCELLED` BEFORE the refund (§4.5) | `bookingId`. |
| 3 | — (`Note` over Ticketing) | Commit boundary (a): ONE local Ticketing transaction, `ISSUED -> CANCELLED` before the refund. The validation guard (`ISSUED`) now fails | `bookingId`. |
| 4 | Ticketing → RefundWorkflow | `tickets cancelled` | `bookingId`. |
| 5 | RefundWorkflow → Payment | `refund` — `refundOperationId` is DISTINCT from `captureOperationId`, linked to it (§4.5) | `refundOperationId`, `captureOperationId`. |
| 6 | Payment → RefundWorkflow | `refund SUCCEEDED` — trustworthy result only | `refundOperationId`. |
| 7 | — (`Note` over Ticketing) | Commit boundary (b): ONE local Ticketing transaction, `CANCELLED -> REFUNDED` after successful refund only (§4.5, §5.4) | `ticketId`. |
| 8 | Scanner → Ticketing | `validate` — ticket token with `gateId`/`deviceId` (§4.6) | `ticketId`, `gateId`, `deviceId`. |
| 9 | Ticketing → Scanner | `validate rejected (domain refusal)` — never `ACCEPTED`; no response token is invented for a `CANCELLED` ticket (§4.6) | `ticketId`. |
| 10 | — (`Note` over Ticketing) | Resource returns to sale only after successful refund + annulment, if sales open (no message, no caller named) | `ticketId`. |

Block B draws exactly 6 messages and 4 `Note`s. Exactly one
transition out of `ISSUED` (`-> CANCELLED`); `CANCELLED`
(step 3) precedes `refund` (step 5); `REFUNDED` (step 7)
comes only after `refund SUCCEEDED` (step 6). There is no
`ACCEPTED` in Block B and no `Booking`, `Workflow` or
`Inventory` participant.

## Commit boundaries

Each boundary is a local transaction in the owning module
(Ticketing for both ticket transitions). No transaction spans
any message. Block A draws exactly 1 boundary; Block B draws
exactly 2.

| Boundary | Block | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Ticketing validation transaction | A | Ticketing | ONE local transaction, conditional atomic `ISSUED -> USED`; only the winner gets `ACCEPTED` (§4.6) | `Note` over `Ticketing` at Block A step 3. |
| (a) Ticketing annulment transaction | B | Ticketing | ONE local transaction: atomically verify no ticket of the order is `USED`, then `ISSUED -> CANCELLED` BEFORE the refund (§4.5) | `Note` over `Ticketing` at Block B step 3. |
| (b) Ticketing refunded transaction | B | Ticketing | ONE local transaction: `CANCELLED -> REFUNDED` after successful refund only (§4.5, §5.4) | `Note` over `Ticketing` at Block B step 7. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §4.5, §4.6, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Ticketing validation transaction (Block A) | After the Ticketing commit, before the `ACCEPTED` reply (Block A step 4). | Ticketing serves the durable `USED` state; a repeated `validate` for the same `ticketId` is refused (`ALREADY_USED` / domain refusal) and the annulment guard (no ticket of the order `USED`) fails. | Exactly one `ISSUED → USED` transition; `ACCEPTED` only to the winner and no automatic refund of a used ticket. |
| (a) Ticketing annulment transaction (Block B) | After the Ticketing commit, before the `tickets cancelled` reply (Block B step 4). | Ticketing serves the durable `CANCELLED` state; a repeated check-and-cancel finds the tickets already `CANCELLED` and changes nothing, and the validation guard (`ISSUED`) fails. | Exactly one `ISSUED → CANCELLED` transition, before the refund; no second annulment effect. |
| (b) Ticketing refunded transaction (Block B) | After the Ticketing commit, before the late `validate` (Block B step 8). | Ticketing serves the durable `REFUNDED` state; a repeated `validate` is refused and never returns `ACCEPTED`. | `CANCELLED → REFUNDED` is written only after a successful refund; no ticket is validated after annulment. |
## Invariants preserved

- Exactly one transition out of `ISSUED` per race: whichever
  of `ISSUED -> USED` (validation, §4.6) or
  `ISSUED -> CANCELLED` (refund annulment, §4.5) commits
  first wins; the loser changes no state. No fixed priority
  (§3.7, §5.4).
- `ISSUED -> USED` is a one-time conditional atomic
  operation, at most once per ticket; `ACCEPTED` goes only to
  the winner (§4.6, §5.5, coding-rules §1–§2).
- Ticket cancellation (`ISSUED -> CANCELLED`, atomically,
  none `USED`) happens BEFORE the refund (§4.5); `REFUNDED`
  only after a successful refund, in the order
  `ISSUED -> CANCELLED -> REFUNDED` (§5.4).
- `USED` is terminal and never transitions to `CANCELLED`
  automatically; a used ticket is never returned
  automatically — exceptions only via a separate
  organizer/event policy and a manual audited operation
  (§4.5, coding-rules §1–§2).
- `refundOperationId` is distinct from `captureOperationId`
  and linked to it (§4.5).
- Validation results are returned only by Ticketing and
  refund results only by Payment; no `Scanner -> Payment`,
  `Scanner -> RefundWorkflow`, `Payment -> Ticketing` or
  `Payment -> Scanner` edge exists.
- Each boundary is a local transaction in the owning module;
  no transaction spans a message (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The following
are cited only; their owners and closing gates are in
`docs/architecture/risks.md`. No register entry is mapped
for 1.5-12 in `tools/risks_task_map.json`.

- `OPEN — OQ-06` — refund policy after event start/end and
  handling of already-used tickets. Cited, not decided:
  Block A ends with a `Note` marking `USED` as terminal with
  no automatic refund (step 7) and draws no exception path.
- `OPEN — OQ-09` — target Ticket Validation profile:
  scanners at gates, number of gates, offline requirements.
  Cited, not decided: the diagram assumes the §4.6 validation
  shape (scanner token + `gateId`/`deviceId`, atomic
  `ISSUED -> USED`); the profile itself is not decided here.
- `R-04` — duplicate active ticket for one unit/seat, or a
  ticket used more than once under concurrent scans. Cited,
  not decided: the diagram states the invariant (at most one
  transition out of `ISSUED`; `ACCEPTED` only to the
  winner); the enforcement evidence is deferred to Ticketing
  implementation.
- Fenced to sibling tasks, not drawn here: two scanners
  validating the same ticket (1.5-15); event cancellation
  (1.5-14); partial refunds — not MVP (§4.5). Crash recovery at
  each commit boundary: see [Recovery paths](#recovery-paths); unknown/failed refund
  outcome — the ticket stays `CANCELLED` and the resource
  stays unavailable until the case resolves (§4.5). No
  messages are invented for these fences.

## Verification

Verification was run in the `wt/1.5-12` worktree for this
task (1.5-12, new file only). The exact commands and observed
results are recorded below.

1. Structural check plus Kroki render (scratch script, not
   committed), POSTing both fenced `mermaid` blocks to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/verify_1512.py docs/diagrams/refund-vs-validation.md
   ```

   Observed: `mermaid blocks: 2`. Block 1
   `declared=['Scanner', 'Ticketing', 'RefundWorkflow']`,
   `used=['RefundWorkflow', 'Scanner', 'Ticketing']`,
   `messages=4 notes=3 note_lengths=[114, 109, 120]`,
   `ISSUED_transition=Note over Ticketing: Commit boundary -
   ONE local Ticketing transaction, conditional atomic ISSUED
   to USED`; `Block A: ACCEPTED only here, zero refund
   messages, ISSUED->USED`. Block 2
   `declared=['RefundWorkflow', 'Ticketing', 'Payment',
   'Scanner']`, `used=['Payment', 'RefundWorkflow', 'Scanner',
   'Ticketing']`, `messages=6 notes=4 note_lengths=[114, 123,
   125, 107]`, `ISSUED_transition=Note over Ticketing: Commit
   boundary - ONE local Ticketing transaction, verify no
   ticket USED, then ISSUED to CANCELLED`; `Block B:
   CANCELLED note @9 < refund @11 < refund SUCCEEDED @12 <
   REFUNDED note @13; no ACCEPTED`. `Message order rows Block
   A: 7; Block B: 10; Commit boundaries rows: 3`;
   `RESULT: PASS`. Kroki: `Kroki block 1: HTTP 200,
   bytes=26596, has <svg: True, present: {'Scanner': True,
   'Ticketing': True, 'RefundWorkflow': True, 'validate':
   True, 'ACCEPTED': True, 'refused': True, 'USED': True}`;
   `Kroki block 2: HTTP 200, bytes=29087, has <svg: True,
   present: {'RefundWorkflow': True, 'Ticketing': True,
   'Payment': True, 'Scanner': True, 'refund': True,
   'SUCCEEDED': True, 'validate rejected': True}`; `KROKI:
   PASS`; exit `0`. (An earlier run failed only on the Kroki
   render of Block 1: a `;` in the final `Note` text caused
   a Mermaid parse error; the `;` was replaced with `,`, and
   the full run then passed as recorded above.)

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit
   `0`.

All checks were re-run after recording these results in this
section and passed again with the same output.

No other tests were run: there is no Ticketing / Payment code
in this task (diagram only, block 1.5), so unit / integration
/ ArchUnit suites are not applicable and none is claimed as
passed.
