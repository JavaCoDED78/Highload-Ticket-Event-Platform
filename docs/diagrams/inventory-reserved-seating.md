# Inventory State Diagram — Reserved Seating

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-04**). The diagram below is derived from the narrative
> of Technical Specification v2.14 §3.4.3 (states and transitions),
> with supporting guards from §3.4.1, §3.4.4, and §3.4.6. No
> Inventory state machine has been implemented yet; this file is
> not evidence of implementation. The General Admission counter
> view is task 1.4-05 and the reservation lifecycle, including
> `CANCELLED` from an early release, is task 1.4-06 — neither is
> drawn here (see [Boundary: `CANCELLED` is not an inventory state](#boundary-cancelled-is-not-an-inventory-state)).

## Purpose

Show the five inventory states for a Reserved Seating seat from
specification §3.4.3 and every transition between them, so that
the seat lifecycle is unambiguous for implementation and every
state is reachable from the initial state. This diagram covers
one seat row keyed by `(event_id, seat_id)` (§3.4.1); the
multi-seat all-or-nothing hold rule is a guard on the
`AVAILABLE → HELD` edge, not an extra state.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on block
  1.2), task 1.4-04: state diagram of Reserved Seating
  inventory; done criterion: all transitions of §3.4.3.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.4.1 (seat entity:
  `event_id`, `seat_id`, `status`, `reservation_id`,
  `hold_expires_at`, `version`; atomic `AVAILABLE → HELD`),
  §3.4.3 (the five states, the main chain
  `AVAILABLE → HELD → ALLOCATED → SOLD`, the compensation and
  administrative transitions, conditional update/CAS checks of
  current status, version, and `reservationId`, and the
  release-before-hold rule), §3.4.4 (expiry/allocate race,
  release only while still `HELD` with matching `reservationId`
  and `hold_expires_at <= database_now()`, late successful
  authorize after release → `VOID`, never re-held), §3.4.6
  (sales closure: new hold/allocate rejected, active `HELD`
  released, `ALLOCATED` not released on unknown capture).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the inventory authority, no overselling, hold expiry does not
  itself release inventory, unknown capture outcome → stay
  `ALLOCATED`, no release on assumption), §4 (conditional /
  atomic updates for critical inventory transitions).

## Diagram

One `stateDiagram-v2` with exactly the five §3.4.3 states and
exactly nine state-to-state transitions. The initial edge
`[*] --> AVAILABLE` is the entry trigger, not a transition.
No state is terminal: every state has at least one outgoing
edge, and no state is labelled terminal. Each edge is labelled
with its trigger and guard; the guards are expanded in the
[Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "AVAILABLE" as AVAILABLE
    state "HELD" as HELD
    state "ALLOCATED" as ALLOCATED
    state "SOLD" as SOLD
    state "BLOCKED" as BLOCKED

    [*] --> AVAILABLE : seat created available

    AVAILABLE --> HELD : hold with reservationId and idempotency key
    HELD --> ALLOCATED : allocate on confirmed authorization, reservationId match and hold still valid
    ALLOCATED --> SOLD : confirmed capture
    HELD --> AVAILABLE : expiry or cancel, only via committed Inventory release
    ALLOCATED --> AVAILABLE : reliably established capture failure or successful VOID of authorize
    SOLD --> AVAILABLE : successful refund, all active tickets annulled, sales open
    SOLD --> BLOCKED : successful compensation and ticket annulment, sales closed
    AVAILABLE --> BLOCKED : admin command only, business rules met
    BLOCKED --> AVAILABLE : admin command only, business rules met
```

## State definitions

| State | Meaning (§3.4.3) | Terminal? |
|---|---|---|
| `AVAILABLE` | Available for purchase. | No — outgoing: hold, admin block. |
| `HELD` | Temporarily held while checkout/authorization is in progress. | No — outgoing: allocate, release on expiry/cancel. |
| `ALLOCATED` | Resource allocated under a confirmed payment authorization; cannot expire automatically. | No — outgoing: `SOLD` on confirmed capture, release only on reliably established capture failure or successful `VOID`. |
| `SOLD` | Payment confirmed, sale fixed. | No — outgoing: refund to `AVAILABLE` or compensation to `BLOCKED`. |
| `BLOCKED` | Seat excluded from sale. | No — outgoing: admin unblock. |

## Transition table

One row per state-to-state edge of the diagram above — 9 rows,
no omissions and no invented edges. The initial edge
`[*] --> AVAILABLE` (seat creation) is the entry trigger, not a
state-to-state transition.

| From | Trigger / command | Guard | To | Side effects / notes |
|---|---|---|---|---|
| `AVAILABLE` | `hold` | Seat is `AVAILABLE`; `reservationId` and idempotency key supplied (§3.4.1, §3.4.3). Multi-seat holds update rows in stable order in one local transaction and roll back all-or-nothing if any seat is unavailable (§3.4.1). | `HELD` | `hold_expires_at` set (default TTL 10 minutes, no extension in MVP, §3.4.4). |
| `HELD` | `allocate` on confirmed authorization | Confirmed authorization; conditional update checks `reservationId` match, hold still valid, and sales state (§3.4.4). The expiry/allocate race is won by exactly one transition (§3.4.4). | `ALLOCATED` | Resource can no longer expire automatically (§3.4.3). |
| `ALLOCATED` | Confirmed capture | Capture result is trustworthy (confirmed, not `UNKNOWN`) (§3.4.3). | `SOLD` | Sale is fixed. A successful capture never goes `ALLOCATED → AVAILABLE` directly; refund happens via `SOLD` (§3.4.3). |
| `HELD` | Expiry or cancel | Only via a committed Inventory release: resource still `HELD`, `reservationId` matches, `hold_expires_at <= database_now()` (§3.4.4). Passage of `hold_expires_at` alone changes nothing (§3.4.4, §3.4.6). | `AVAILABLE` | A later successful authorize after release is voided (`VOID`); the hold is not recreated (§3.4.4). |
| `ALLOCATED` | Reliably established capture failure, or successful `VOID` of authorize | Capture failure is reliably established, or the authorize `VOID` succeeded (§3.4.3). **Unknown capture outcome is not a release:** while capture is unknown the seat stays `ALLOCATED` and is never released on assumption (§3.4.4, §3.4.6, coding-rules §1–§2). | `AVAILABLE` | Release only after a trustworthy result; reconciliation resolves unknown outcomes (§3.4.4). |
| `SOLD` | Successful refund | Successful refund **and** annulment of all active tickets **and** sales open (§3.4.3). | `AVAILABLE` | Seat becomes purchasable again. |
| `SOLD` | Successful compensation | Successful compensation and ticket annulment, and sales closed (§3.4.3). | `BLOCKED` | Seat is excluded from sale until an admin unblock. |
| `AVAILABLE` | Admin command | Administrative command only, business rules met (§3.4.3). | `BLOCKED` | No automatic or payment-driven path into `BLOCKED` from `AVAILABLE`. |
| `BLOCKED` | Admin command | Administrative command only, business rules met (§3.4.3). | `AVAILABLE` | Seat becomes purchasable again. |

All nine transitions are conditional CAS-style updates checking
the current status, `version`, and `reservationId` (§3.4.3).
A transition that does not match its guard does not fire; in
particular the release, allocate, and capture-failure edges
never fire on a timeout, lost response, or assumption (§3.4.4,
coding-rules §1–§2).

## Boundary: `CANCELLED` is not an inventory state

`CANCELLED` appears in §3.4.3 only as the status of a
*reservation* record created when a `release` arrives for an
unknown `reservationId` before any `hold` (release-before-hold
rule); the seat itself is unchanged and a later `hold` with
that ID is rejected with `RESERVATION_CANCELLED`. It is not
one of the five seat states, so it does not appear in the
diagram above. The reservation lifecycle, including the
no-retry rule for `CANCELLED`, is task 1.4-06. Workflow-internal
steps (authorize, capture, issuance) are likewise not
inventory states; they only appear as edge triggers.

## Invariants preserved

- Main chain `AVAILABLE → HELD → ALLOCATED → SOLD`; `SOLD`
  only after confirmed capture (§3.4.3, §3.4.4).
- TTL passage alone never releases a hold; release is a
  committed Inventory transaction (§3.4.4).
- Unknown capture outcome → stay `ALLOCATED`; no release on
  assumption (§3.4.4, §3.4.6, coding-rules §1–§2).
- Late successful authorize after release/expiry → `VOID`;
  the hold is not recreated (§3.4.4).
- `SOLD → AVAILABLE` requires successful refund, annulment of
  all active tickets, and open sales; `SOLD → BLOCKED` when
  sales are closed (§3.4.3).
- PostgreSQL remains the authoritative source for inventory;
  no state in this diagram is derived from a cache, workflow
  history, or message projection (coding-rules §1–§2).

## Unresolved / deferred

No guard in this diagram is left open: all nine edges are
stated directly in §3.4.3, with guards from §3.4.4 / §3.4.6.
Deferred, and not decided here:

- The exact business rules gating the two admin transitions
  (`AVAILABLE ↔ BLOCKED`) beyond "business rules met"
  (§3.4.3) — to be fixed by the admin-command design.
- The General Admission counter representation of the same
  five states (task 1.4-05) and the reservation lifecycle
  including `CANCELLED` (task 1.4-06).

## Verification

Verification was run in the `wt/1.4-04` worktree; the exact
commands and observed results are recorded below.

1. Graph parse + BFS reachability + exact edge-set equality
   (scratch script, not committed):

   ```bash
   python3 <scratch>/verify_inventory_reserved_seating.py docs/diagrams/inventory-reserved-seating.md
   ```

   Observed: `declared: ['ALLOCATED', 'AVAILABLE', 'BLOCKED',
   'HELD', 'SOLD']`, `edges (10)` (initial `[*] --> AVAILABLE`
   plus 9 state-to-state edges), `reachable: ['ALLOCATED',
   'AVAILABLE', 'BLOCKED', 'HELD', 'SOLD']`, `no terminal
   states: every state has an outgoing edge OK`, `all edges
   labeled OK`, `RESULT: PASS - exactly 5 states, all
   reachable, exactly 9 edges, no terminal state`, exit `0`.

2. Kroki render (scratch script, not committed; POST with a
   browser `User-Agent` to `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/inventory-reserved-seating.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=23583, has <svg: True`, `RESULT: PASS - all mermaid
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
