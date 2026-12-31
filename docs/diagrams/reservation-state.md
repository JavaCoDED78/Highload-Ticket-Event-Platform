# Reservation State Diagram

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-06**). The diagram below is derived from the
> narrative of Technical Specification v2.14 §3.4.3 (states,
> main chain, and the release-before-hold rule) and §3.4.4
> (hold/TTL guards), with the no-retry rule from §3.5.1 step 6
> and the storage definition from §6.2. No Inventory state
> machine has been implemented yet; this file is not evidence
> of implementation. The per-seat and counter views of the
> underlying inventory resource are tasks 1.4-04
> ([`inventory-reserved-seating.md`](inventory-reserved-seating.md))
> and 1.4-05
> ([`inventory-general-admission.md`](inventory-general-admission.md)) —
> those diagrams model the resource, this one models the
> reservation record.

## Purpose

Show the lifecycle of one `inventory_reservations` record —
keyed by the unique `reservation_id` (§6.2) — from a
successful `hold` (or from an early `release`) to its
terminal outcome, so that every allowed transition, its
guard, and the terminality of `CANCELLED` are unambiguous
for implementation. In particular, a `release` that wins
before any `hold` puts the record in `CANCELLED`, and a
later `hold` with the same `reservation_id` is forbidden.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on block
  1.2), task 1.4-06: state diagram of the reservation,
  including `CANCELLED` from an early release; done
  criterion: re-hold from `CANCELLED` is forbidden.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.4.2 (an
  Inventory reservation stores `quantity`, `reservationId`,
  `bookingId`, term, offer version and state; a repeated
  command with the same `reservationId` and payload returns
  the previously recorded result), §3.4.3 (the main chain
  `AVAILABLE → HELD → ALLOCATED → SOLD`, the compensating
  transitions, conditional update/CAS checks of current
  status, version and `reservationId`, and the
  release-before-hold rule: `release` for an unknown
  `reservationId` creates a reservation in status
  `CANCELLED` with no seat/counter changes, a subsequent
  `hold` with that ID is rejected with domain result
  `RESERVATION_CANCELLED`, and competing `hold`/`release`
  serialize on the unique `reservation_id` constraint),
  §3.4.4 (`hold_expires_at` is authoritative; release is
  conditional — still `HELD`, matching `reservationId`,
  `hold_expires_at <= database_now()`; `HELD → ALLOCATED`
  is conditional — matching `reservationId`, hold still
  valid, sales open; the expiry/allocate race is won by
  exactly one transition; a successful authorize after
  release must be `VOID`ed, never re-held), §3.5.1 step 6
  (on `RESERVATION_CANCELLED` the workflow must NOT retry
  `hold`; Booking goes to `CANCELLED`), §6.2
  (`inventory_reservations` header record: `booking_id`,
  `reservation_id`, status, `hold_expires_at`, offer
  version; uniqueness of `reservation_id` is mandatory).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL
  is the inventory authority, no overselling, hold expiry
  does not itself release inventory, unknown capture
  outcome → stay `ALLOCATED`, no release on assumption, a
  release that wins before a late hold prevents that same
  reservation ID from creating a new hold), §4 (conditional
  / atomic updates for critical inventory transitions).

## Diagram

One `stateDiagram-v2` with exactly four reservation-record
states: `HELD`, `ALLOCATED`, `SOLD`, `CANCELLED`. There
are two entry edges — a successful `hold` enters `HELD`,
and a `release` for an unknown `reservationId` enters
`CANCELLED` directly — plus four state-to-state edges.
`CANCELLED` is **terminal**: it has no outgoing edges.
`SOLD` is also terminal in this diagram: the reservation
is consumed by the fixed sale, and refund/compensation
move the underlying resource, not the reservation record
(see [Boundary](#boundary-available-and-blocked-are-not-reservation-states)).
Each edge is labelled with its trigger and guard; the
guards are expanded in the [Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "HELD" as HELD
    state "ALLOCATED" as ALLOCATED
    state "SOLD" as SOLD
    state "CANCELLED" as CANCELLED

    [*] --> HELD : successful hold, reservationId durably saved before the first Inventory call
    [*] --> CANCELLED : early release before hold, unknown reservationId, no seat or counter change

    HELD --> ALLOCATED : allocate on confirmed authorization, reservationId match, hold still valid, sales open
    ALLOCATED --> SOLD : confirmed capture, trustworthy result not UNKNOWN
    HELD --> CANCELLED : committed Inventory release on expiry or cancel, reservation record ends, resource returns to AVAILABLE
    ALLOCATED --> CANCELLED : committed release on reliably established capture failure or successful VOID, resource returns to AVAILABLE, UNKNOWN stays ALLOCATED
```

## State definitions

Every state below is a value of `status` on one row of
`inventory_reservations` (§6.2), keyed by the unique
`reservation_id`. Expiry of `hold_expires_at` alone never
changes the state: the record stays `HELD` (and the
resource stays `HELD`) until a committed Inventory release
transaction moves it (§3.4.4). The states name the
reservation record, not the underlying seat/quota: the
resource effects of each edge are stated in the transition
table.

| State | Meaning | Terminal? |
|---|---|---|
| `HELD` | Successful `hold` recorded; the resource is temporarily held while checkout/authorization is in progress, including expired-but-unreleased holds (§3.4.4). | No — outgoing: allocate, committed release. |
| `ALLOCATED` | Confirmed authorization recorded; the resource is allocated and cannot expire automatically (§3.4.3). | No — outgoing: `SOLD` on confirmed capture, committed release on reliably established capture failure or successful `VOID`. |
| `SOLD` | Confirmed capture recorded; the sale is fixed and the reservation is consumed (§3.4.3). | Yes — no outgoing reservation transitions. |
| `CANCELLED` | The reservation is ended without a sale: either an early `release` arrived before any `hold`, or a committed release ended an existing `HELD`/`ALLOCATED` record. | Yes — no outgoing edges; re-hold is forbidden (see [Forbidden transitions](#forbidden-transitions)). |

## Transition table

One row per diagram edge — 6 rows, no omissions and no
invented edges. The two `[*]` rows are entry triggers, not
state-to-state transitions. The **Resource effect** column
states what happens to the underlying seat/quota in the
inventory diagrams (tasks 1.4-04 / 1.4-05); it never
changes the reservation state except through the row's own
committed transition.

| From | Trigger / command | Guard | To | Resource effect / notes |
|---|---|---|---|---|
| `[*]` | `hold` succeeds | `reservationId` durably saved before the first Inventory call; idempotency key supplied; target resources are `AVAILABLE` and sales are open (§3.4.1, §3.4.3, §3.5.1). A repeat with the same `reservationId` and payload returns the recorded result; a different payload is a conflict (§3.4.2, §3.5.1). `hold_expires_at` is set (default TTL 10 minutes, no extension in MVP, §3.4.4). | `HELD` | Resource `AVAILABLE → HELD` (inventory diagrams). |
| `[*]` | Early `release` before any `hold` | `reservationId` is unknown to Inventory. `release` is not a no-op: both `hold` and `release` first insert or lock the reservation record, serializing on the unique `reservation_id` constraint (§3.4.3). | `CANCELLED` | **No seat or counter change** (§3.4.3). The record is created directly in `CANCELLED`; no resource was ever held. |
| `HELD` | `allocate` on confirmed authorization | Confirmed authorization; conditional update checks `reservationId` match, hold still valid, and sales state (§3.4.4). The expiry/allocate race is won by exactly one transition (§3.4.4). | `ALLOCATED` | Resource `HELD → ALLOCATED` (inventory diagrams). |
| `ALLOCATED` | Confirmed capture | Capture result is trustworthy (confirmed, not `UNKNOWN`) (§3.4.3). | `SOLD` | Resource `ALLOCATED → SOLD` (inventory diagrams). |
| `HELD` | Expiry or cancel via committed Inventory release | Only via a committed Inventory release: resource still `HELD`, `reservationId` matches, `hold_expires_at <= database_now()` for the expiry-driven form (§3.4.4). Passage of `hold_expires_at` alone changes nothing (§3.4.4). A later successful authorize after release is voided (`VOID`); the hold is not recreated (§3.4.4). | `CANCELLED` | **Resource returns to `AVAILABLE`** (`HELD → AVAILABLE` in the inventory diagrams). The reservation record ends in `CANCELLED` — it does not return to any prior state. |
| `ALLOCATED` | Reliably established capture failure, or successful `VOID` of authorize | Capture failure is reliably established, or the authorize `VOID` succeeded (§3.4.3). **Unknown capture outcome is not a release:** while capture is `UNKNOWN` the record stays `ALLOCATED` and is never released on assumption (§3.4.4, coding-rules §1–§2). | `CANCELLED` | **Resource returns to `AVAILABLE`** (`ALLOCATED → AVAILABLE` in the inventory diagrams). The reservation record ends in `CANCELLED`. |

All transitions are conditional CAS-style updates checking
the current status, version, and `reservationId` (§3.4.3).
A transition that does not match its guard does not fire;
in particular the release, allocate, and capture-failure
edges never fire on a timeout, lost response, or
assumption (§3.4.4, coding-rules §1–§2).

## Forbidden transitions

- **`CANCELLED → HELD` (re-hold with the same
  `reservationId`) is forbidden.** A `hold` for a
  `reservationId` whose record is `CANCELLED` is rejected
  with the domain result `RESERVATION_CANCELLED` (§3.4.3).
  This applies both to a record created by an early
  release and to one ended by a committed release of an
  existing hold: the ID is spent, and no new hold may be
  created under it. The workflow must **not retry `hold`**
  on `RESERVATION_CANCELLED`; Booking goes to `CANCELLED`
  (§3.5.1 step 6). `CANCELLED` therefore has no outgoing
  edges in the diagram above.
- No other transitions into `HELD` exist: a reservation
  record is created exactly once per `reservationId`,
  either by a successful `hold` or by an early `release`
  (§3.4.3, §6.2).

## Boundary: `AVAILABLE` and `BLOCKED` are not reservation states

`AVAILABLE` and `BLOCKED` are inventory *resource* states
(§3.4.3, tasks 1.4-04 / 1.4-05), not values of
`inventory_reservations.status`. When a release ends a
reservation, the record goes to `CANCELLED` while the
resource separately returns to `AVAILABLE`; `AVAILABLE`
never appears as a reservation state. Likewise, refund
(`SOLD → AVAILABLE`) and compensation (`SOLD → BLOCKED`)
are resource transitions after the sale is fixed (§3.4.3):
they do not reopen or move the reservation record, which
stays `SOLD`. Workflow-internal steps (authorize, capture,
issuance) are likewise not reservation states; they only
appear as edge triggers.

## Invariants preserved

- One record per `reservationId`; uniqueness of
  `reservation_id` is mandatory (§6.2). `hold` and
  `release` serialize on that constraint, so a release
  that wins before a late hold prevents the same ID from
  creating a new hold (§3.4.3, coding-rules §1–§2).
- Main chain `HELD → ALLOCATED → SOLD`; `SOLD` only
  after confirmed capture (§3.4.3, §3.4.4).
- TTL passage alone never changes a reservation state or
  releases the resource; only a committed Inventory
  release does (§3.4.4).
- Unknown capture outcome → stay `ALLOCATED`; no release
  on assumption (§3.4.4, coding-rules §1–§2).
- Late successful authorize after release/expiry → `VOID`;
  the hold is not recreated (§3.4.4).
- `CANCELLED` is terminal and re-hold from `CANCELLED`
  (same `reservationId`) is forbidden, rejected with
  `RESERVATION_CANCELLED` and never retried (§3.4.3,
  §3.5.1 step 6).
- PostgreSQL remains the authoritative source for
  inventory; no state in this diagram is derived from a
  cache, workflow history, or message projection
  (coding-rules §1–§2).

## Unresolved / deferred

No deferral gates this diagram: every edge above is stated
directly in §3.4.3 / §3.4.4, with the no-retry rule from
§3.5.1 step 6. OQ-11 in `docs/architecture/risks.md`
concerns the Booking `HOLD_PENDING → FAILED` guard, not
reservation-record transitions, so it does not gate any
edge here and is not decided by this file. No other
deferrals: none deferred.

## Verification

Verification was run in the `wt/1.4-06` worktree; the exact
commands and observed results are recorded below.

1. Structural check (scratch script, not committed): parse
   the `stateDiagram-v2` block, assert the declared states
   are exactly `HELD`, `ALLOCATED`, `SOLD`, `CANCELLED`,
   the edge set is exactly the 6 edges above (2 entry edges
   plus 4 state-to-state edges), BFS from `[*]` reaches all
   four states, `CANCELLED` has no outgoing edges, the
   State definitions section lists exactly the diagram
   states, and the transition table has exactly 6 rows
   matching the diagram edges:

   ```bash
   python3 <scratch>/verify_reservation_state.py docs/diagrams/reservation-state.md
   ```

   Observed: `declared: ['ALLOCATED', 'CANCELLED', 'HELD',
   'SOLD']`, `edges (6)`, `reachable: ['ALLOCATED',
   'CANCELLED', 'HELD', 'SOLD']`, `edge set == expected:
   True`, `state definitions: ['ALLOCATED', 'CANCELLED',
   'HELD', 'SOLD']`, `transition table rows: 6`, `RESULT:
   PASS - 4 states, 6 edges (2 entries + 4 state-to-state),
   CANCELLED terminal and reachable, definitions match
   diagram`, exit `0`.

2. Kroki render of every mermaid block (scratch script,
   not committed; POST with a browser `User-Agent` to
   `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/reservation-state.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=17601, has <svg: True`, `RESULT: PASS - all
   mermaid blocks rendered via Kroki`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All three checks were re-run after recording these results
in this section and passed again with the same output.

No other tests were run: there is no reservation
state-machine code in this task (diagram only, block 1.4),
so unit/integration/ArchUnit suites are not applicable and
none is claimed as passed.
