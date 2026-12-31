# Inventory State Diagram — General Admission (Counter Terms)

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-05**). The diagram below expresses the five
> inventory states of Technical Specification v2.14 §3.4.3 as
> counters on one `(eventId, ticketTypeId)` quota pair (§3.4.2),
> with every transition annotated by the counter deltas it
> applies. No Inventory state machine has been implemented yet;
> this file is not evidence of implementation. The Reserved
> Seating per-seat view is task 1.4-04
> ([`inventory-reserved-seating.md`](inventory-reserved-seating.md))
> and the reservation lifecycle, including `CANCELLED` from an
> early release, is task 1.4-06 — neither is drawn here beyond
> the boundary notes below.

## Purpose

Show the five inventory states for General Admission as
per-`(eventId, ticketTypeId)` counters and every transition
between them, so that the quota lifecycle is unambiguous for
implementation and every transition states which counters
change and by how much. `N` is the quantity of one
reserve/allocate/release operation; `q` is the quantity of one
admin block/unblock command. `TOTAL_CAPACITY` is unchanged by
all nine state-to-state transitions — it changes only through
the separate capacity adjustments described under
[Capacity adjustments](#capacity-adjustments), which are not
diagram edges.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on block
  1.2, all of whose tasks are complete), task 1.4-05: state
  diagram of GA inventory in counter terms; done criterion:
  for every transition, which counters change.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.4.2 (GA quota is
  the authoritative Inventory counter per `(eventId,
  ticketTypeId)`; reserve is an atomic conditional update
  guarded by `available_quantity >= requested_quantity`;
  transactional counter on MVP; `booking_item_units` are not a
  capacity counter), §3.4.3 (the five states, the main chain
  `AVAILABLE → HELD → ALLOCATED → SOLD`, the compensation and
  administrative transitions, conditional update/CAS checks,
  and the release-before-hold rule with no counter change),
  §3.4.4 (expired-but-unreleased reservations stay in `HELD`;
  TTL alone changes nothing; late successful authorize →
  `VOID`, never re-held), §3.4.4.1 and §3.4.6 (quota increase
  adds to `AVAILABLE`; quota decrease touches only `AVAILABLE`
  and is rejected when the new quota is below `HELD +
  ALLOCATED + SOLD + BLOCKED`; publication initialisation),
  §4.3 and §5.5 (invariant `AVAILABLE + HELD + ALLOCATED +
  SOLD + BLOCKED = TOTAL_CAPACITY` per pair, all counters
  ≥ 0, `SOLD + ALLOCATED + HELD ≤ TOTAL_CAPACITY`).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the inventory authority, no overselling, hold expiry does
  not itself release inventory, unknown capture outcome → stay
  `ALLOCATED`, no release on assumption).
- `docs/architecture/risks.md` — OQ-14 (admin
  `AVAILABLE ↔ BLOCKED` business rules, OPEN).

## Diagram

One `stateDiagram-v2` with exactly the five §3.4.3 states,
viewed as counters, and exactly nine state-to-state
transitions. The initial edge `[*] --> AVAILABLE` is the entry
trigger (publication initialisation), not a transition. No
state is terminal: every state has at least one outgoing edge,
and no state is labelled terminal. Every edge label states
its trigger/guard and the counter deltas for the moved
quantity (`N`, or `q` for admin commands); `TOTAL_CAPACITY`
is unchanged by all nine edges. Guards are expanded in the
[Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "AVAILABLE" as AVAILABLE
    state "HELD" as HELD
    state "ALLOCATED" as ALLOCATED
    state "SOLD" as SOLD
    state "BLOCKED" as BLOCKED

    [*] --> AVAILABLE : publish / initialisation — AVAILABLE = TOTAL_CAPACITY, other counters 0

    AVAILABLE --> HELD : hold/reserve, guard AVAILABLE >= N, atomic conditional update — AVAILABLE -N, HELD +N; TOTAL_CAPACITY unchanged
    HELD --> ALLOCATED : allocate on confirmed authorization, reservationId match and hold still valid — HELD -N, ALLOCATED +N; TOTAL_CAPACITY unchanged
    ALLOCATED --> SOLD : confirmed capture — ALLOCATED -N, SOLD +N; TOTAL_CAPACITY unchanged
    HELD --> AVAILABLE : expiry or cancel via committed Inventory release only, TTL alone no change — HELD -N, AVAILABLE +N; TOTAL_CAPACITY unchanged
    ALLOCATED --> AVAILABLE : reliably established capture failure or successful VOID, UNKNOWN no change and stay ALLOCATED — ALLOCATED -N, AVAILABLE +N; TOTAL_CAPACITY unchanged
    SOLD --> AVAILABLE : successful refund, all active tickets annulled, sales open — SOLD -N, AVAILABLE +N; TOTAL_CAPACITY unchanged
    SOLD --> BLOCKED : successful compensation and ticket annulment, sales closed — SOLD -N, BLOCKED +N; TOTAL_CAPACITY unchanged
    AVAILABLE --> BLOCKED : admin command only — AVAILABLE -q, BLOCKED +q; TOTAL_CAPACITY unchanged
    BLOCKED --> AVAILABLE : admin command only — BLOCKED -q, AVAILABLE +q; TOTAL_CAPACITY unchanged
```

## State definitions

Each state is a counter of units on the `(eventId,
ticketTypeId)` pair; the counters always satisfy
`AVAILABLE + HELD + ALLOCATED + SOLD + BLOCKED =
TOTAL_CAPACITY` (§3.4.6, §4.3, §5.5).

| State | Counter meaning (§3.4.3) | Terminal? |
|---|---|---|
| `AVAILABLE` | Units available for purchase. | No — outgoing: hold/reserve, admin block. |
| `HELD` | Units temporarily held while checkout/authorization is in progress, including expired-but-unreleased reservations (§3.4.4). | No — outgoing: allocate, release on expiry/cancel. |
| `ALLOCATED` | Units allocated under a confirmed payment authorization; cannot expire automatically. | No — outgoing: `SOLD` on confirmed capture, release only on reliably established capture failure or successful `VOID`. |
| `SOLD` | Units with confirmed payment; sale fixed. | No — outgoing: refund to `AVAILABLE` or compensation to `BLOCKED`. |
| `BLOCKED` | Units excluded from sale. | No — outgoing: admin unblock. |

## Transition table

One row per state-to-state edge of the diagram above — 9 rows,
no omissions and no invented edges. The initial edge
`[*] --> AVAILABLE` (publish/initialisation: `AVAILABLE =
TOTAL_CAPACITY`, all other counters 0, §3.4.6) is the entry
trigger, not a state-to-state transition. `TOTAL_CAPACITY` is
unchanged in every row below.

| From | Trigger / command | Guard | To | Counter changes |
|---|---|---|---|---|
| `AVAILABLE` | `hold` / reserve, quantity `N` | `AVAILABLE >= N`, applied as one atomic conditional update (`available_quantity >= requested_quantity`, §3.4.2); `reservationId` and idempotency key supplied (§3.4.3). | `HELD` | `AVAILABLE -N`, `HELD +N`; `TOTAL_CAPACITY` unchanged. |
| `HELD` | `allocate` on confirmed authorization, quantity `N` | Confirmed authorization; conditional update checks `reservationId` match, hold still valid, and sales state (§3.4.4). The expiry/allocate race is won by exactly one transition (§3.4.4). | `ALLOCATED` | `HELD -N`, `ALLOCATED +N`; `TOTAL_CAPACITY` unchanged. |
| `ALLOCATED` | Confirmed capture, quantity `N` | Capture result is trustworthy (confirmed, not `UNKNOWN`) (§3.4.3). | `SOLD` | `ALLOCATED -N`, `SOLD +N`; `TOTAL_CAPACITY` unchanged. |
| `HELD` | Expiry or cancel, quantity `N` | Only via a committed Inventory release: resource still `HELD`, `reservationId` matches, `hold_expires_at <= database_now()` (§3.4.4). Passage of `hold_expires_at` alone changes no counter (§3.4.4, §3.4.6). | `AVAILABLE` | `HELD -N`, `AVAILABLE +N`; `TOTAL_CAPACITY` unchanged. |
| `ALLOCATED` | Reliably established capture failure, or successful `VOID` of authorize, quantity `N` | Capture failure is reliably established, or the authorize `VOID` succeeded (§3.4.3). **Unknown capture outcome is not a release:** while capture is `UNKNOWN` the quantity stays in `ALLOCATED` (no counter change) and is never released on assumption (§3.4.4, §3.4.6, coding-rules §1–§2). | `AVAILABLE` | `ALLOCATED -N`, `AVAILABLE +N`; `TOTAL_CAPACITY` unchanged. |
| `SOLD` | Successful refund, quantity `N` | Successful refund **and** annulment of all active tickets **and** sales open (§3.4.3). | `AVAILABLE` | `SOLD -N`, `AVAILABLE +N`; `TOTAL_CAPACITY` unchanged. |
| `SOLD` | Successful compensation, quantity `N` | Successful compensation and ticket annulment, and sales closed (§3.4.3). | `BLOCKED` | `SOLD -N`, `BLOCKED +N`; `TOTAL_CAPACITY` unchanged. |
| `AVAILABLE` | Admin command, quantity `q` | Administrative command only, business rules met (§3.4.3) — business rules OPEN, OQ-14. | `BLOCKED` | `AVAILABLE -q`, `BLOCKED +q`; `TOTAL_CAPACITY` unchanged. |
| `BLOCKED` | Admin command, quantity `q` | Administrative command only, business rules met (§3.4.3) — business rules OPEN, OQ-14. | `AVAILABLE` | `BLOCKED -q`, `AVAILABLE +q`; `TOTAL_CAPACITY` unchanged. |

All nine transitions are conditional CAS-style updates
checking the current status, version, and `reservationId`
(§3.4.3). A transition that does not match its guard does not
fire; in particular the release, allocate, and
capture-failure edges never fire on a timeout, lost response,
or assumption (§3.4.4, coding-rules §1–§2).

### Capacity adjustments

Quota changes are **not** diagram edges; they change
`TOTAL_CAPACITY` itself, addressed to one `(eventId,
ticketTypeId)` pair (§3.4.4.1, §3.4.6):

- **Quota increase by Δ:** `TOTAL_CAPACITY +Δ`,
  `AVAILABLE +Δ`; all other counters unchanged (§3.4.4.1,
  §3.4.6).
- **Quota decrease by Δ:** only from `AVAILABLE` —
  `TOTAL_CAPACITY -Δ`, `AVAILABLE -Δ`; all other counters
  unchanged. Rejected if the new quota is below
  `HELD + ALLOCATED + SOLD + BLOCKED` (§3.4.4.1, §3.4.6).
- **Initialisation (publish):** `AVAILABLE = TOTAL_CAPACITY`,
  `HELD = ALLOCATED = SOLD = BLOCKED = 0` (§3.4.6).

## Boundary: release-before-hold changes no counters

A `release` for an unknown `reservationId` arriving before
any `hold` creates a reservation in status `CANCELLED`
without changing any inventory counter (§3.4.3); a later
`hold` with that ID is rejected with
`RESERVATION_CANCELLED`. `CANCELLED` is a reservation
status, not one of the five inventory counters, so it does
not appear in the diagram. The reservation lifecycle,
including the no-retry rule for `CANCELLED`, is task 1.4-06.
Workflow-internal steps (authorize, capture, issuance) are
likewise not counters; they only appear as edge triggers.

## Boundary: `booking_item_units` are not a counter

For each accepted Booking item with `quantity = N`, Booking
creates `N` independent `booking_item_units` (state
`PENDING`) in the same transaction as the Booking
(§3.4.2, §4.3). They provide unique ticket issuance and
validation, but availability is accounted only by the
`(eventId, ticketTypeId)` quota counters above:
`booking_item_units` are not an additional capacity counter
and no transition in this diagram reads or writes them
(§3.4.2, §4.3, §5.5).

## Invariants preserved

- `AVAILABLE + HELD + ALLOCATED + SOLD + BLOCKED =
  TOTAL_CAPACITY` per `(eventId, ticketTypeId)`; all
  counters ≥ 0; `SOLD + ALLOCATED + HELD ≤ TOTAL_CAPACITY`
  (§3.4.6, §4.3, §5.5).
- No overselling: reserve fires only under the atomic
  `AVAILABLE >= N` guard (§3.4.2, coding-rules §1–§2).
- Main chain `AVAILABLE → HELD → ALLOCATED → SOLD`; `SOLD`
  only after confirmed capture (§3.4.3, §3.4.4).
- TTL passage alone never changes a counter; an
  expired-but-unreleased reservation stays in `HELD` until a
  committed Inventory release (§3.4.4, §3.4.6, §5.5).
- Unknown capture outcome → stay in `ALLOCATED`; no release
  on assumption (§3.4.4, §3.4.6, coding-rules §1–§2).
- Late successful authorize after release/expiry → `VOID`;
  the hold is not recreated (§3.4.4).
- `SOLD → AVAILABLE` requires successful refund, annulment
  of all active tickets, and open sales; `SOLD → BLOCKED`
  when sales are closed (§3.4.3).
- PostgreSQL remains the authoritative source for inventory;
  no counter in this diagram is derived from a cache,
  workflow history, or message projection (coding-rules
  §1–§2).

## Unresolved / deferred

- The exact business rules gating the two admin transitions
  (`AVAILABLE ↔ BLOCKED`) beyond "business rules met"
  (§3.4.3) — who may block/unblock, when (sales state,
  hold/allocated/sold presence), and any side effects —
  are **OPEN — OQ-14** in `docs/architecture/risks.md`.
  They are not decided here.
- No other deferrals: apart from OQ-14, none deferred.

## Verification

Verification was run in the `wt/1.4-05` worktree; the exact
commands and observed results are recorded below.

1. Structural check (scratch script, not committed): parse
   the `stateDiagram-v2` block, assert the state set is
   exactly the five states, the edge set is exactly the nine
   state-to-state edges above, BFS from the `[*]` initial
   edge reaches all five states, every state has an outgoing
   edge (no terminal state), every edge label contains a
   counter delta, and the transition table has exactly 9
   rows matching the diagram edges:

   ```bash
   python3 <scratch>/verify_inventory_ga.py docs/diagrams/inventory-general-admission.md
   ```

   Observed: `declared: ['ALLOCATED', 'AVAILABLE', 'BLOCKED',
   'HELD', 'SOLD']`, `edges (10)` (initial `[*] --> AVAILABLE`
   plus 9 state-to-state edges), `reachable: ['ALLOCATED',
   'AVAILABLE', 'BLOCKED', 'HELD', 'SOLD']`, `no terminal
   states: every state has an outgoing edge OK`, `all edges
   labeled with counter deltas OK`, `transition table rows: 9`,
   `transition table: exactly 9 rows matching diagram edges,
   each with counter deltas OK`, `RESULT: PASS - exactly 5
   states, all reachable, exactly 9 edges, no terminal state,
   every transition states counter changes`, exit `0`.

2. Kroki render of every mermaid block (scratch script, not
   committed; POST with a browser `User-Agent` to
   `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/inventory-general-admission.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=25487, has <svg: True`, `RESULT: PASS - all mermaid
   blocks rendered via Kroki`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All three checks were re-run after recording these results
in this section and passed again with the same output.

No other tests were run: there is no Inventory state-machine
code in this task (diagram only, block 1.4), so
unit/integration/ArchUnit suites are not applicable and none
is claimed as passed.
