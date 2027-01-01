# Release Before Hold — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-05**). The diagram below is derived primarily from
> Technical Specification v2.14 §3.4.3 (release before hold) and
> §3.5.1 step 6, with supporting rules from §3.5.1 steps 2–5 and
> `docs/architecture/coding-rules.md` §1–§2. No implementation
> code exists; this file is not evidence of implementation. Only
> the release-before-hold path to `RESERVATION_CANCELLED` without
> retry is drawn. The release caller is not named in §3.4.3, so
> the release arrival is shown by a `Note` over `Inventory` only;
> no caller participant and no message into `Inventory` for the
> release is invented.

## Purpose

Show, in order, how a `release` for a `reservationId` that is
still unknown to Inventory wins over the Workflow's late `hold`
Activity, and how that single domain refusal leads Booking
directly to `CANCELLED` with **no retry** of `hold`. The central
done criterion is the contrast in §3.5.1 step 6: on
`RESERVATION_CANCELLED` the Workflow does not retry `hold` and
Booking goes directly to `CANCELLED` with `booking_item_units`
marked cancelled, while other refusals or unknown results retry
or reconcile by `reservationId`. The diagram makes the two
commit boundaries unambiguous: one local Inventory transaction
creates the reservation directly in `CANCELLED` with no seat or
counter change, and one local Booking transaction moves the
booking to `CANCELLED`. No transaction spans the
`Workflow → Inventory` or `Workflow → Booking` calls.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4, both closed), task 1.5-05: release before hold;
  done criterion: `RESERVATION_CANCELLED` without retry.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.4.3 (primary:
  `release` for an unknown `reservationId` is not a no-op —
  Inventory creates the reservation in status `CANCELLED` with
  no change to seats or counters; a subsequent `hold` with that
  ID is rejected with the domain result
  `RESERVATION_CANCELLED`; competing `hold` and `release`
  serialize on the unique `reservation_id` constraint, both
  commands first inserting or locking the reservation record),
  §3.5.1 step 6 (on domain refusal `RESERVATION_CANCELLED`,
  `release` executed before `hold`, the Workflow does not
  retry `hold` and immediately moves Booking to `CANCELLED`,
  marking `booking_item_units` cancelled; other refusals or
  unknown results retry or reconcile by `reservationId`),
  §3.5.1 steps 2–5 (precondition: `reservationId`, a stable ID
  created before the first Inventory call, is durably saved in
  the Booking creation transaction; the Workflow calls
  Inventory `hold` with the saved `reservationId` and
  `bookingId`; `reservationId` must be saved before the first
  Inventory call and unchanged on any retry).
- [docs/diagrams/reservation-state.md](reservation-state.md) —
  early-release entry `[*] --> CANCELLED` and terminal
  `CANCELLED` (supporting only).
- [docs/diagrams/booking-state.md](booking-state.md) —
  `HOLD_PENDING --> CANCELLED` on `RESERVATION_CANCELLED`,
  no `hold` retry (supporting only).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the authoritative source for inventory; a release that wins
  before a late hold prevents that same reservation ID from
  creating a new hold; at-least-once + idempotent processing
  with stable operation IDs), §4 (local transaction
  boundaries; no transaction across a network call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-05 in `tools/risks_task_map.json` (unmapped).
  Related entry OQ-11 is cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

One `sequenceDiagram` block, declaring exactly 3
participants, in order: `Workflow`, `Inventory`, `Booking`.
No other participant is declared or auto-created. The diagram
uses an enlarged 18px font via the top-level `fontSize` in the
`%%{init}%%` directive. The release arrival (steps 2–3) is
shown by `Note`s over `Inventory` only — §3.4.3 names no
release caller, and no message into `Inventory` is drawn for
the release. Exactly one `hold` message appears (step 4).
Commit boundary (a) is marked with a `Note` over `Inventory`
(step 3); commit boundary (b) is marked with a `Note` over
`Booking` paired with `activate`/`deactivate` (step 6).
`Note` texts carry only the boundary/owner and the key fact;
the full detail stays in the Message order and Commit
boundaries tables below. `CANCELLED` is terminal — no
outgoing message is drawn from a cancelled state.

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Inventory
    participant Booking

    Note over Workflow: Precondition - reservationId durably saved before first Inventory call (§3.5.1 step 2)
    Note over Inventory: A release for reservationId arrives before the hold Activity, ID unknown, insert-or-lock on unique reservation_id
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction creates reservation directly in CANCELLED, no seat/counter change
    Workflow->>Inventory: hold (reservationId, bookingId)
    Inventory-->>Workflow: RESERVATION_CANCELLED (reservationId, bookingId)
    Note over Booking: Commit boundary (b) - ONE local Booking transaction: HOLD_PENDING to CANCELLED, booking_item_units cancelled
    activate Booking
    Workflow->>Booking: transition to CANCELLED, mark booking_item_units cancelled (bookingId, reservationId)
    Booking-->>Workflow: CANCELLED (bookingId, reservationId)
    deactivate Booking
    Note over Workflow: NO retry - no second hold is sent, a repeated hold with same ID is rejected again with RESERVATION_CANCELLED
```

## Message order

One row per step of the diagram above, in execution order.
Steps 1, 2, 3, 6 (the boundary `Note`) and 8 are `Note`s (not
messages); the release arrival is shown by `Note`s over
`Inventory`, with no message drawn for the release. Operation
IDs shown in a step are the IDs labelled on that message or
`Note`.

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Workflow) | Precondition: `reservationId` durably saved before the first Inventory call | `reservationId`, `bookingId` (§3.5.1 step 2). |
| 2 | — (`Note` over Inventory) | A `release` for `reservationId` arrives before the Workflow's `hold` Activity runs; `reservationId` is unknown; both commands first insert or lock the reservation record, serialized on the unique `reservation_id` constraint | `reservationId`. |
| 3 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction creates the reservation record directly in `CANCELLED`; no seat or counter change | `reservationId`. |
| 4 | Workflow → Inventory | `hold` — the late hold, same `reservationId` | `reservationId`, `bookingId`. |
| 5 | Inventory → Workflow | `RESERVATION_CANCELLED` — domain result, not a transport exception | `reservationId`, `bookingId`. |
| 6 | — (`Note` over Booking), then Workflow → Booking | Commit boundary (b) `Note`, then transition to `CANCELLED`, mark `booking_item_units` cancelled | `bookingId`, `reservationId`. |
| 7 | Booking → Workflow | `CANCELLED` | `bookingId`, `reservationId`. |
| 8 | — (`Note` over Workflow) | **NO retry**: no second `hold` is sent; a repeated `hold` with the same ID is rejected again with `RESERVATION_CANCELLED` | `reservationId`, `bookingId`. |

## Commit boundaries

Each boundary is a local transaction in the owning module.
No transaction spans the `Workflow ->> Inventory` or
`Workflow ->> Booking` calls. Exactly two boundaries are
drawn.

| Boundary | Owner | Committed atomically | Diagram mark |
|---|---|---|---|
| (a) Inventory release transaction | Inventory | ONE local transaction: the reservation record is created directly in `CANCELLED` for the unknown `reservationId`; no seat or counter change. | `Note` over `Inventory` at step 3. |
| (b) Booking transition transaction | Booking | ONE local transaction: `HOLD_PENDING` → `CANCELLED` plus `booking_item_units` marked cancelled. | `Note` over `Booking` + `activate`/`deactivate` at step 6. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.5.1, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Inventory release transaction | After the Inventory commit, before the late `hold` arrives (step 4). | Inventory keeps the reservation record in `CANCELLED`; the late `hold` with the same `reservationId` is rejected with `RESERVATION_CANCELLED`, and the record insert/lock is serialized on the unique `reservation_id` constraint. | No seat or counter change; the same `reservationId` can never create a new hold. |
| (b) Booking transition transaction | After the Booking commit, before the `CANCELLED` reply reaches the Workflow (step 7). | Temporal deterministic replay from history; the Workflow re-checks the reservation state by `reservationId` and sends no second `hold` — a repeated `hold` is rejected again with `RESERVATION_CANCELLED`. | `HOLD_PENDING → CANCELLED` is durable once; no retry and no resurrection of the hold. |
## Invariants preserved

- A `release` for an unknown `reservationId` is not a no-op:
  Inventory creates the reservation directly in `CANCELLED`
  with no seat or counter change (§3.4.3).
- Competing `hold` and `release` serialize on the unique
  `reservation_id` constraint; both commands first insert or
  lock the reservation record (§3.4.3).
- A subsequent `hold` with the same ID is rejected with the
  domain result `RESERVATION_CANCELLED`; a release winning
  before a late hold prevents that reservation ID from
  creating a new hold (§3.4.3, coding-rules §1–§2).
- On `RESERVATION_CANCELLED` the Workflow does not retry
  `hold`; Booking goes directly to `CANCELLED` and
  `booking_item_units` are marked cancelled (§3.5.1 step 6).
  Only this refusal is shown as no-retry here; other
  refusals or unknown results retry or reconcile by
  `reservationId` (§3.5.1 step 6).
- `reservationId` is stable, created before the first
  Inventory call, durably saved in the Booking creation
  transaction, and unchanged on any retry (§3.5.1 steps 2–5).
- Each boundary is a local transaction in the owning module;
  no transaction spans a network call (coding-rules §4).
- `CANCELLED` is terminal: no outgoing message is drawn from
  a cancelled state.

## Unresolved / deferred

This diagram decides nothing that is still open. The
following are cited only; their owners and closing gates are
in `docs/architecture/risks.md`. No register entry is mapped
for 1.5-05 in `tools/risks_task_map.json`.

- `OPEN — OQ-11` — guard for `HOLD_PENDING → FAILED`: which
  definitive hold/fraud refusals terminate the booking as
  `FAILED` versus retry/reconcile by `reservationId`, and the
  retry bound. This task decides nothing about OQ-11:
  `RESERVATION_CANCELLED` alone is the definitive no-retry
  case per §3.5.1 step 6. No other refusal is presented as
  no-retry in this diagram.
- Fenced to sibling tasks, not drawn here: expiry handling
  and the expiry race (1.5-06), unknown payment outcomes
  (1.5-07), happy-path and other race diagrams (1.5-01 …,
  1.5-04).
- Beyond those fences, **none deferred**: no new deferral is
  introduced by this diagram.

## Verification

Verification was run in the `wt/1.5-05` worktree for this
task (1.5-05, new file only). The exact commands and observed
results are recorded below.

1. Structural check plus Kroki render (scratch script, not
   committed), POSTing the single fenced `mermaid` block to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/verify_1505.py docs/diagrams/release-before-hold.md
   ```

   Observed: `mermaid blocks: 1`; first line is the exact init
   directive `%%{init: {"fontSize": 18}}%%`, second line is
   `sequenceDiagram`; `declared: ['Workflow', 'Inventory',
   'Booking']`; messages in order `Workflow->>Inventory: hold
   (reservationId, bookingId)`, `Inventory-->>Workflow:
   RESERVATION_CANCELLED (reservationId, bookingId)`,
   `Workflow->>Booking: transition to CANCELLED, mark
   booking_item_units cancelled (bookingId, reservationId)`,
   `Booking-->>Workflow: CANCELLED (bookingId, reservationId)`;
   `used==declared: True`; `hold messages: 1`; no forbidden
   tokens in the mermaid block; `note lengths: [106, 134, 140,
   127, 128]` (all `<= 140`); `Message order rows: 8`;
   `Commit boundaries rows: 2`; `RESULT: PASS`; `Kroki: HTTP
   200, bytes=27695, has <svg: True`; `KROKI: PASS`; exit `0`.
   (An initial run failed Kroki with HTTP 400 because `;` in
   `Note` texts is a mermaid statement separator; the `;`s in
   the three affected `Note`s were replaced with `,` and the
   check was re-run to the PASS above.)

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit
   `0`.

No other tests were run: there is no Inventory/Booking code
in this task (diagram only, block 1.5), so unit/integration/
ArchUnit suites are not applicable and none is claimed as
passed.
