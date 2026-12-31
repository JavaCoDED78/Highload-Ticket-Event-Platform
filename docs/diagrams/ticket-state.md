# Ticket State Diagram

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-09**). The diagram below is derived from the
> Ticket status list of Technical Specification v2.14 §5.4,
> the issuance and validation rules of §3.7 and §4.6, and
> the cancel-after-`CONFIRMED` rules of §4.5. No Ticketing
> state machine has been implemented yet; this file is not
> evidence of implementation.

## Purpose

Show the lifecycle of one ticket record — keyed by the
unique `ticketId` with the stable `ticketIssuanceId` (§3.7)
— from issuance to its terminal outcome, so that every
allowed transition, its guard, and the terminality of each
state are unambiguous for implementation. In particular,
a `USED` ticket **never transitions to `CANCELLED`
automatically**: cancellation is possible only from
`ISSUED`, and only when Ticketing atomically verifies
that no ticket of the order is `USED` (§4.5).

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on
  block 1.2), task 1.4-09: state diagram of the ticket,
  `ISSUED`/`USED`/`CANCELLED`/`REFUNDED`; done criterion:
  `USED` does not move to `CANCELLED` automatically.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §5.4 (the only
  Ticket status list: `ISSUED`, `USED`, `CANCELLED`,
  `REFUNDED`; `ISSUED → USED` is a one-time operation;
  `ISSUED → CANCELLED → REFUNDED` only in that order;
  resale of a seat/GA position requires the old active
  ticket record to be annulled), §3.7 (issuance only
  after confirmed Booking/Payment/Inventory conditions;
  unique `ticketId`, stable `ticketIssuanceId`; atomic
  `ISSUED → USED`; at most one active ticket per
  `(eventId, seatId)` / `booking_item_unit_id`; idempotent
  issuance), §4.6 (validation: scanner sends the ticket
  token with `gateId`/`deviceId`, conditional atomic
  `ISSUED → USED`, `ACCEPTED` only to the winner,
  `ALREADY_USED` / domain refusal to others, audit),
  §4.5 (cancel after `CONFIRMED`: Ticketing atomically
  checks no ticket of the order is `USED`, then moves all
  `ISSUED → CANCELLED` *before* sending the refund; after
  a successful refund tickets become `REFUNDED`; on a
  failed/unknown refund the ticket stays `CANCELLED` and
  the resource stays unavailable until the case resolves;
  a used ticket is never returned automatically —
  exceptions only via a separate organizer/event policy
  and a manual audited operation), §5.5 (Ticket
  invariant: one active ticket per unit/seat).
- [docs/architecture/glossary.md](../architecture/glossary.md)
  — "Ticket": statuses `ISSUED`, `USED`, `CANCELLED`,
  `REFUNDED`; `ISSUED → USED` at most once per ticket
  even under concurrent scans; idempotent issuance per
  unit/seat.
- [docs/architecture/coding-rules.md](../architecture/coding-rules.md)
  — §1–§2 (unknown outcome is not failure; at-least-once
  + idempotent processing; `ISSUED → USED` at most once
  including under concurrent scans; a used ticket is not
  automatically refundable unless a separately approved
  policy explicitly permits it).
- [docs/architecture/risks.md](../architecture/risks.md) —
  R-04 (duplicate active ticket / ticket used more than
  once under concurrent scans) and OQ-09 (Ticket
  Validation profile) are open; see
  [Unresolved / deferred](#unresolved--deferred). No
  risk-register entries are mapped to task 1.4-09 in
  `tools/risks_task_map.json`.

## Diagram

One `stateDiagram-v2` with exactly four ticket states:
`ISSUED`, `USED`, `CANCELLED`, and `REFUNDED`. There is
one entry edge (`[*] → ISSUED`) plus three
state-to-state edges. `USED` and `REFUNDED` are
**terminal**: they have no outgoing edges. `CANCELLED`
is **not terminal** — its only exit is
`CANCELLED → REFUNDED`. `ISSUED` is the only
non-terminal source state. Each edge is labelled with
its trigger and guard; the guards are expanded in the
[Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "ISSUED" as ISSUED
    state "USED" as USED
    state "CANCELLED" as CANCELLED
    state "REFUNDED" as REFUNDED

    [*] --> ISSUED : issuance after confirmed capture, Inventory SOLD, idempotent issuance
    ISSUED --> USED : validation, conditional atomic transition, ACCEPTED only to the winner
    ISSUED --> CANCELLED : cancellation before refund, no ticket of the order is USED
    CANCELLED --> REFUNDED : successful refund only
```

## State definitions

Every state below is a status of one ticket record (§5.4,
§3.7), keyed by the unique `ticketId` and linked to the
Booking, the Event, and either a seat or a
`booking_item_unit`. The states name the ticket, not the
Booking, Payment, or Inventory record: the effects of
each edge on those records are stated in the transition
table.

| State | Meaning | Terminal? |
|---|---|---|
| `ISSUED` | Ticket issued after confirmed capture and Inventory `SOLD`; unique `ticketId`, stable `ticketIssuanceId` (§3.7). The ticket is active and can still be validated or cancelled. | No — outgoing: `USED` (validation), `CANCELLED` (cancellation before refund). |
| `USED` | Ticket validated exactly once via the conditional atomic `ISSUED → USED` transition (§4.6). | **Yes** — no outgoing edges; never moves to `CANCELLED` automatically. |
| `CANCELLED` | Ticket annulled before the refund was sent; no ticket of the order was `USED` (§4.5). The ticket is no longer active, but the refund has not yet succeeded. | **No** — outgoing: `REFUNDED` only, after a successful refund. |
| `REFUNDED` | Refund succeeded; the annulled ticket is finally closed (§4.5). | Yes — no outgoing edges. |

## Transition table

One row per diagram edge — 4 rows, no omissions and no
invented edges. The `[*]` row is an entry trigger, not a
state-to-state transition. All transitions are
conditional atomic updates; a transition that does not
match its guard does not fire.

| From | Trigger / command | Guard | To | Notes |
|---|---|---|---|---|
| `[*]` | Issuance | Confirmed Booking/Payment/Inventory conditions: confirmed capture and Inventory `SOLD` (§3.7). Unique `ticketId`, stable `ticketIssuanceId`; issuance is idempotent per unit/seat — a repeat with the same identifiers produces no second ticket (§3.7). | `ISSUED` | Entry state; the only `[*]` edge. At most one active ticket per `(eventId, seatId)` / `booking_item_unit_id` (§3.7, §5.5). |
| `ISSUED` | Ticket validation | Scanner sends the ticket token with `gateId`/`deviceId`; Ticketing verifies authenticity and state, then performs the conditional atomic `ISSUED → USED` transition (§4.6). Only the winning request gets `ACCEPTED`; concurrent or repeated requests get `ALREADY_USED` / a domain refusal (§4.6). The result is audited (§3.7). | `USED` | Terminal. Exactly one successful transition per ticket, even under concurrent scans (§3.7, §4.6). |
| `ISSUED` | Cancellation before refund | Ticketing atomically verifies that **no ticket of the order is `USED`**, then moves all `ISSUED` tickets to `CANCELLED` **before** the refund is sent (§4.5). | `CANCELLED` | The only way to leave `ISSUED` without validation. A `USED` ticket in the order blocks this edge for the whole order. |
| `CANCELLED` | Successful refund | The refund succeeded (§4.5). A failed or unknown refund leaves the ticket in `CANCELLED` and the resource unavailable until the case resolves (§4.5); an unknown refund outcome is not a failure and is never assumed (§4.5, coding-rules §1–§2). | `REFUNDED` | Terminal. `ISSUED → REFUNDED` directly is forbidden: the ticket must pass through `CANCELLED` first (§5.4). |

## Forbidden transitions

- **`USED → CANCELLED` is forbidden, and in particular
  never automatic.** Cancellation is possible only from
  `ISSUED`, and only when Ticketing atomically verifies
  that no ticket of the order is `USED` (§4.5). A used
  ticket is never returned automatically; exceptions
  require a separate organizer/event policy and a manual
  audited operation (§4.5, coding-rules §1–§2). `USED`
  is terminal: it has no outgoing edges.
- **`USED → REFUNDED` and `USED → ISSUED` are
  forbidden.** `USED` is terminal (§5.4).
- **`ISSUED → REFUNDED` is forbidden.** The ticket must
  pass through `CANCELLED` first (§5.4); `REFUNDED` is
  reachable only after a successful refund from
  `CANCELLED` (§4.5).
- **`CANCELLED → USED` and `CANCELLED → ISSUED` are
  forbidden.** An annulled ticket can never be validated
  or re-issued; `CANCELLED`'s only exit is
  `CANCELLED → REFUNDED` (§4.5, §5.4).
- **`REFUNDED → *` is forbidden (all).** `REFUNDED` is
  terminal (§5.4).
- **Resale is not a re-entry edge.** Resale of a seat/GA
  position after annulment is a **new ticket record**
  with a new `ticketId` / `ticketIssuanceId`, issued
  through the normal `[*] → ISSUED` entry (§5.4, §3.7);
  the old ticket stays in its terminal state. No edge
  from `CANCELLED` or `REFUNDED` back into `ISSUED`
  exists or is drawn.

## Boundary: other machines are not ticket states

This diagram is the Ticket-level machine of §5.4
(task 1.4-09). Payment refund and Booking
`CONFIRMED → CANCEL_REQUESTED → CANCELLED` are other
machines (§4.5) — they appear here only as edge guards
and effects, not as ticket states. Likewise, no
`PENDING` (that is a `booking_item_unit` state, §3.7),
`EXPIRED`, `VOIDED`, `RESERVED`, or Payment/Booking
statuses exist in this machine; they are not invented
here.

## Invariants preserved

- Exactly four states: `ISSUED`, `USED`, `CANCELLED`,
  `REFUNDED` (§5.4, §3.7). `ISSUED → USED` is a one-time
  operation, at most once per ticket even under
  concurrent scans (§4.6, §5.5, coding-rules §1–§2).
- `ISSUED → CANCELLED → REFUNDED` only in that order;
  `CANCELLED → REFUNDED` only after a successful refund
  (§5.4, §4.5).
- `USED` is terminal and never transitions to
  `CANCELLED` automatically (§4.5, coding-rules §1–§2).
- At most one active ticket per `(eventId, seatId)` /
  `booking_item_unit_id`; issuance is idempotent by
  stable `ticketId` / `ticketIssuanceId` (§3.7, §5.5).
- Unknown refund outcome is not failure: the ticket
  stays `CANCELLED` and the resource stays unavailable
  until the case resolves (§4.5, coding-rules §1–§2).
- PostgreSQL remains the authoritative source for
  ticket state; no state in this diagram is derived
  from a cache, workflow history, or message projection
  (coding-rules §1–§2).

## Unresolved / deferred

The diagram-internal decisions (the four-state set, the
three state-to-state edges, and the terminality of
`USED` and `REFUNDED`) are fixed by §5.4, §3.7, §4.5,
and §4.6; no diagram-internal deferral remains. The
following open items in `docs/architecture/risks.md`
are **not decided by this file** and remain OPEN:

- **R-04** — duplicate active ticket for one unit/seat,
  or a ticket used more than once under concurrent
  scans. This diagram states the invariant (at most one
  active ticket per unit/seat; `ISSUED → USED` at most
  once); the enforcement evidence is deferred to
  Ticketing implementation.
- **OQ-09** — Target Ticket Validation profile:
  scanners at gates, number of gates, offline
  requirements. This diagram assumes the §4.6 validation
  shape (scanner token + `gateId`/`deviceId`, atomic
  `ISSUED → USED`); the profile itself is not decided
  here.

No other decisions are deferred by this file.

## Verification

Verification was run in the `wt/1.4-09` worktree; the
exact commands and observed results are recorded below.

1. Structural check (scratch script, not committed):
   parse the `stateDiagram-v2` block; assert the
   declared states are exactly `ISSUED`, `USED`,
   `CANCELLED`, `REFUNDED`, the state-to-state edge set
   is exactly the 3 edges above, BFS from `[*]` reaches
   all 4 states, the terminal set is exactly
   `{USED, REFUNDED}`, `USED` has no outgoing edges,
   the State definitions section lists exactly 4 states,
   and the transition table has exactly 4 rows matching
   the diagram edges.

   ```bash
   python3 <scratch>/verify_ticket_state.py docs/diagrams/ticket-state.md
   ```

   Observed: `declared: ['CANCELLED', 'ISSUED', 'REFUNDED',
   'USED']`, `edges (4)`, `entry: [('[*]', 'ISSUED')]`,
   `state-to-state: [('CANCELLED', 'REFUNDED'),
   ('ISSUED', 'CANCELLED'), ('ISSUED', 'USED')]`,
   `reachable: ['CANCELLED', 'ISSUED', 'REFUNDED',
   'USED']`, `terminal set: ['REFUNDED', 'USED']`,
   `USED outgoing: []`, `state definitions: ['ISSUED',
   'USED', 'CANCELLED', 'REFUNDED']`, `transition table
   rows: 4`, `table edges == diagram edges: True`,
   `RESULT: PASS - 4 states, 3 state-to-state edges + 1
   entry, USED terminal (no outgoing), terminals {USED,
   REFUNDED}, definitions and table match diagram`,
   exit `0`.

2. Kroki render of every mermaid block (scratch script,
   not committed; POST with a browser `User-Agent` to
   `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/ticket-state.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=12888, has <svg: True, states present:
   {'ISSUED': True, 'USED': True, 'CANCELLED': True,
   'REFUNDED': True}`, `RESULT: PASS - all mermaid
   blocks rendered via Kroki`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All three checks were re-run after recording these
results in this section and passed again with the same
output.

No other tests were run: there is no Ticketing
state-machine code in this task (diagram only,
block 1.4), so unit/integration/ArchUnit suites are
not applicable and none is claimed as passed.
