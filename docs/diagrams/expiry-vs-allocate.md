# Expiry vs Allocate — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-06**). The diagram below is derived primarily from
> Technical Specification v2.14 §3.4.4 (expiry vs allocate race),
> with supporting rules from §3.4.3, §3.4.6 and §11.2 item 4, and
> `docs/architecture/coding-rules.md` §1–§2 and §4. No
> implementation code exists; this file is not evidence of
> implementation. Two branches are drawn, one per possible winner.
> The winner is decided by commit order only — there is no fixed
> priority; the losing command's conditional guard fails and it
> changes no state. `Sweeper` is an Inventory-internal component
> (owner of expiry, §3.4.4), not a bounded context.

## Purpose

Show, in order, how the Inventory sweeper's conditional `release`
(expiry) and the Workflow's conditional `allocate` race on the same
`reservationId` from the same precondition — resource `HELD` with
`hold_expires_at <= database_now()` and no release committed yet —
and how exactly one of the two commits. Branch A: `allocate`
commits first, `HELD -> ALLOCATED`, and the later `release` is
rejected because the resource is no longer `HELD`; `ALLOCATED`
cannot expire automatically. Branch B: `release` commits first,
resource `HELD -> AVAILABLE` and the reservation record ends in
`CANCELLED`, and the later `allocate` is rejected with no re-hold;
the Workflow then confirms the release by query and Booking moves
to `EXPIRED`. The diagram makes the two commit boundaries
unambiguous: one local Inventory transaction per branch, plus, in
Branch B only, one local Booking transaction. No transaction spans
any message.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4, both closed), task 1.5-06: expiry vs allocate race;
  done criterion: exactly one winner.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.4.4 (primary:
  `hold_expires_at` is authoritative in PostgreSQL, TTL 10 min, no
  extension in MVP; expiry owner is the sweeper in Inventory —
  Workflow never releases Inventory directly and is not the source
  of truth about the deadline; release is conditional — only if the
  resource is still `HELD`, `reservationId` matches, and
  `hold_expires_at <= database_now()`; `HELD -> ALLOCATED` is a
  conditional transactional command checking `reservationId` match,
  hold validity and sales state; the expiry/allocate race is won
  by exactly one transition; an expired-but-unreleased reservation
  stays `HELD` (GA counter) until the release transaction commits —
  TTL alone changes nothing; if the hold is released, a later
  successful authorize does not restore the reserve (Payment must
  `VOID`); Booking learns expiry via Workflow timer -> query
  Inventory state by `reservationId`, repeating while release is
  uncommitted, then Booking -> `EXPIRED`, preserving the `VOID`
  intent if authorize is unknown), §3.4.3 (`ALLOCATED` cannot
  expire automatically; `HELD -> AVAILABLE` only via committed
  Inventory release), §3.4.6 (if authorize succeeded but allocate
  is forbidden by expiry, `VOID` is executed), §11.2 item 4 (hold
  expiry simultaneous with `HELD -> ALLOCATED` — exactly one
  admissible outcome).
- [docs/diagrams/reservation-state.md](reservation-state.md) —
  `HELD -> ALLOCATED` guard, `HELD -> CANCELLED` on committed
  release, resource -> `AVAILABLE` (supporting only).
- [docs/diagrams/inventory-reserved-seating.md](inventory-reserved-seating.md) —
  same guards (supporting only).
- [docs/diagrams/booking-state.md](booking-state.md) — `EXPIRED`
  only after confirmed release (supporting only).
- [docs/diagrams/purchase-reserved-seating.md](purchase-reserved-seating.md) —
  Phase 2a `allocate` label/guard precedent (supporting only).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is the
  authoritative source for inventory; hold expiry timestamp alone
  does not release inventory, the release must be committed by an
  Inventory transaction; late authorization after expiry must be
  voided, not re-held), §4 (local transactions only; no
  transaction across a call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-06 in `tools/risks_task_map.json` (unmapped).
  Related entry OQ-13 is cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per winner. Branch A declares
exactly 3 participants, in order: `Sweeper`, `Workflow`,
`Inventory`. Branch B declares exactly 4 participants, in order:
`Sweeper`, `Workflow`, `Inventory`, `Booking`. No other
participant is declared or auto-created; in particular there is
no `Payment`, `PSP`, `Relay`, `Dispatcher` or `Client`. Both
blocks use an enlarged 18px font via the top-level `fontSize`
in the `%%{init}%%` directive, as the first line, followed by `sequenceDiagram`. Exactly one
`allocate` message and exactly one `release` message appear per
block; exactly one Inventory transition commits per block
(`HELD -> ALLOCATED` xor `HELD -> AVAILABLE`). `Note` texts carry
only the key fact and stay at or under 140 characters; exhaustive
guard detail stays in the Message order and Commit boundaries
tables below. No transaction spans any message.

### Branch A — allocate wins

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Sweeper
    participant Workflow
    participant Inventory

    Note over Inventory: Precondition - resource HELD, hold_expires_at <= database_now(), release not yet committed
    Workflow->>Inventory: allocate (reservationId, bookingId)
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, conditional update HELD -> ALLOCATED
    Inventory-->>Workflow: allocated (reservationId)
    Sweeper->>Inventory: release (reservationId)
    Inventory-->>Sweeper: rejected - guard failed, no longer HELD (ALLOCATED) (reservationId)
    Note over Inventory: ALLOCATED cannot expire automatically, exactly one transition committed, expiry no longer applies
```

### Branch B — expiry wins

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Sweeper
    participant Workflow
    participant Inventory
    participant Booking

    Note over Inventory: Precondition - resource HELD, hold_expires_at <= database_now(), release not yet committed
    Sweeper->>Inventory: release (reservationId)
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, resource HELD -> AVAILABLE, reservation CANCELLED
    Inventory-->>Sweeper: released (reservationId)
    Workflow->>Inventory: allocate (reservationId, bookingId)
    Inventory-->>Workflow: rejected - guard failed, hold expired and released (reservationId)
    Workflow->>Inventory: query reservation state (reservationId)
    Inventory-->>Workflow: state released (reservationId)
    Note over Booking: Commit boundary (b) - ONE local Booking transaction, transition to EXPIRED
    activate Booking
    Workflow->>Booking: transition to EXPIRED (bookingId, reservationId)
    Booking-->>Workflow: EXPIRED (bookingId, reservationId)
    deactivate Booking
    Note over Workflow: VOID required - authorize succeeded but allocate rejected by expiry, hold never recreated
```

## Message order

One row per numbered step of each branch, in execution order.
`Note` rows are marked as `Note`. Operation IDs shown in a step
are the IDs labelled on that message or `Note`.

### Branch A — allocate wins

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Inventory) | Precondition: resource `HELD`, `hold_expires_at <= database_now()`, release NOT yet committed — expired-but-unreleased still `HELD` | `reservationId`, `bookingId`. |
| 2 | Workflow → Inventory | `allocate` — guards: `reservationId` match, hold still valid, sales open | `reservationId`, `bookingId`. |
| 3 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, conditional update `HELD -> ALLOCATED` | `reservationId`. |
| 4 | Inventory → Workflow | `allocated` | `reservationId`. |
| 5 | Sweeper → Inventory | `release` — guards: still `HELD`, `reservationId` match, `hold_expires_at <= database_now()` | `reservationId`. |
| 6 | Inventory → Sweeper | `rejected - guard failed, no longer HELD (ALLOCATED)` — no state change | `reservationId`. |
| 7 | — (`Note` over Inventory) | `ALLOCATED` cannot expire automatically; exactly one transition committed (`HELD -> ALLOCATED`); expiry no longer applies | `reservationId`. |

### Branch B — expiry wins

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Inventory) | Precondition: resource `HELD`, `hold_expires_at <= database_now()`, release NOT yet committed — expired-but-unreleased still `HELD` | `reservationId`, `bookingId`. |
| 2 | Sweeper → Inventory | `release` — guards: still `HELD`, `reservationId` match, `hold_expires_at <= database_now()` | `reservationId`. |
| 3 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, conditional update — resource `HELD -> AVAILABLE`, reservation record ends in `CANCELLED` | `reservationId`. |
| 4 | Inventory → Sweeper | `released` | `reservationId`. |
| 5 | Workflow → Inventory | `allocate` — guards: `reservationId` match, hold still valid, sales open | `reservationId`, `bookingId`. |
| 6 | Inventory → Workflow | `rejected - guard failed, hold expired and released` — no state change, no re-hold | `reservationId`. |
| 7 | Workflow → Inventory | `query reservation state` | `reservationId`. |
| 8 | Inventory → Workflow | `state released` — confirmed release; Booking -> `EXPIRED` only now | `reservationId`. |
| 9 | — (`Note` over Booking), then Workflow → Booking | Commit boundary (b) `Note`, then `transition to EXPIRED` (`activate`/`deactivate` around the exchange) | `bookingId`, `reservationId`. |
| 10 | — (`Note` over Workflow) | `VOID` required — authorize succeeded but allocate was rejected by expiry; hold is never recreated; if authorize was unknown, preserve the `VOID` intent | `bookingId`, `reservationId`. |

Branch B step 9's reply `Booking -> Workflow: EXPIRED
(bookingId, reservationId)` is the response to the
`transition to EXPIRED` message in the same numbered step.

## Commit boundaries

Each boundary is a local transaction in the owning module. No
transaction spans any message. Exactly three boundaries are
drawn: one Inventory boundary per branch, plus the Booking
boundary in Branch B only.

| Boundary | Branch | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Inventory allocate transaction | A | Inventory | ONE local transaction: conditional update `HELD -> ALLOCATED` on `reservationId` match, hold validity and sales state | `Note` over `Inventory` at Branch A step 3. |
| (a) Inventory release transaction | B | Inventory | ONE local transaction: conditional update — resource `HELD -> AVAILABLE`, reservation record ends in `CANCELLED`, on still-`HELD`, `reservationId` match and `hold_expires_at <= database_now()` | `Note` over `Inventory` at Branch B step 3. |
| (b) Booking `EXPIRED` transition transaction | B | Booking | ONE local transaction: transition to `EXPIRED`, only after confirmed release | `Note` over `Booking` + `activate`/`deactivate` at Branch B step 9. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.4.4, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Inventory allocate transaction (Branch A) | After the Inventory commit, before the `allocated` reply reaches the Workflow (Branch A step 4). | Temporal deterministic replay from history; a repeated `allocate` fails the still-`HELD` guard, and the sweeper `release` fails the same guard against an already-`ALLOCATED` resource. | Exactly one `HELD → ALLOCATED` transition; `ALLOCATED` cannot expire automatically and no second transition is possible. |
| (a) Inventory release transaction (Branch B) | After the Inventory commit, before the `released` reply reaches the Sweeper (Branch B step 4). | The Workflow queries the reservation state by `reservationId` (Branch B step 7) and acts only on the confirmed release; a repeated sweeper `release` fails the still-`HELD` guard. | Exactly one `HELD → AVAILABLE` transition; expiry is committed by the Inventory transaction, not by the deadline alone. |
| (b) Booking `EXPIRED` transition transaction (Branch B) | After the Booking commit, before the `EXPIRED` reply reaches the Workflow (Branch B step 9). | Temporal deterministic replay from history; the Workflow re-checks the reservation state and preserves the `VOID` intent for a late authorize success instead of re-holding. | `EXPIRED` is written only after a confirmed release; the hold is never recreated. |
## Invariants preserved

- `hold_expires_at` is authoritative (PostgreSQL, TTL 10 min, no
  extension in MVP); the sweeper in Inventory owns expiry — the
  Workflow never releases Inventory directly and is not the source
  of truth about the deadline (§3.4.4).
- Release is conditional — only if the resource is still `HELD`,
  `reservationId` matches, and `hold_expires_at <=
  database_now()` (§3.4.4). `HELD -> ALLOCATED` is a conditional
  transactional command checking `reservationId` match, hold
  validity and sales state (§3.4.4).
- The expiry/allocate race is won by exactly one transition:
  commit order decides, there is no fixed priority, and the
  losing command's guard fails and changes no state (§3.4.4,
  §11.2 item 4). Both operations can never succeed.
- An expired-but-unreleased reservation stays `HELD` (GA counter)
  until the release transaction commits; TTL alone changes
  nothing (§3.4.4).
- `ALLOCATED` cannot expire automatically; `HELD -> AVAILABLE`
  only via committed Inventory release (§3.4.3).
- Booking learns expiry via Workflow timer -> query Inventory
  state by `reservationId`, repeating while release is
  uncommitted, then Booking -> `EXPIRED` only after confirmed
  release (§3.4.4).
- If the hold is released, a later successful authorize does not
  restore the reserve; `VOID` is required and the hold is never
  recreated (§3.4.4, §3.4.6).
- Each boundary is a local transaction in the owning module; no
  transaction spans a message (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The following
are cited only; their owners and closing gates are in
`docs/architecture/risks.md`. No register entry is mapped
for 1.5-06 in `tools/risks_task_map.json`.

- `OPEN — OQ-13` — race precedence for `pay` / `cancel` /
  expiry / confirmation, winner per pair. Cited, not decided:
  the expiry/allocate pair shown here is decided by commit
  order in §3.4.4; OQ-13 covers the other pairs (e.g. pay vs
  cancel, cancel vs expiry, confirm vs cancel).
- Fenced to sibling tasks, not drawn here: unknown authorize /
  `VOID` execution (1.5-07, 1.5-10), unknown capture (1.5-08),
  cancel/pay races (1.5-11).
- Beyond those fences, **none deferred**: no new deferral is
  introduced by this diagram, and none is deferred beyond the
  OQ-13 citation above.

## Verification

Verification was run in the `wt/1.5-06` worktree for this
task (1.5-06, new file only). The exact commands and observed
results are recorded below.

1. Structural check plus Kroki render (scratch script, not
   committed), POSTing both fenced `mermaid` blocks to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/verify_1506.py docs/diagrams/expiry-vs-allocate.md
   ```

   Observed: `mermaid blocks: 2`; both blocks start with the
   exact init directive `%%{init: {"fontSize": 18}}%%`, second
   line `sequenceDiagram`; Branch A `declared: ['Sweeper',
   'Workflow', 'Inventory']`, `used: ['Inventory', 'Sweeper',
   'Workflow']` — declared == used. Branch B `declared:
   ['Sweeper', 'Workflow', 'Inventory', 'Booking']`, `used:
   ['Booking', 'Inventory', 'Sweeper', 'Workflow']` — declared
   == used. Branch A messages in
   order: `Workflow->>Inventory: allocate (reservationId,
   bookingId)`, `Inventory-->>Workflow: allocated
   (reservationId)`, `Sweeper->>Inventory: release
   (reservationId)`, `Inventory-->>Sweeper: rejected - guard
   failed, no longer HELD (ALLOCATED) (reservationId)`. Branch B
   messages in order: `Sweeper->>Inventory: release
   (reservationId)`, `Inventory-->>Sweeper: released
   (reservationId)`, `Workflow->>Inventory: allocate
   (reservationId, bookingId)`, `Inventory-->>Workflow:
   rejected - guard failed, hold expired and released
   (reservationId)`, `Workflow->>Inventory: query reservation
   state (reservationId)`, `Inventory-->>Workflow: state
   released (reservationId)`, `Workflow->>Booking: transition to
   EXPIRED (bookingId, reservationId)`, `Booking-->>Workflow:
   EXPIRED (bookingId, reservationId)`. Per block: `allocate
   messages: 1; release messages: 1`; no forbidden sender ->
   receiver pair (`Sweeper -> Workflow`, `Sweeper -> Booking`,
   `Workflow -> Sweeper`) and no `Payment`/`PSP`/`Relay`/
   `Dispatcher`/`Client` token; `note lengths: [90, 91, 97]`
   (Branch A) and `[90, 104, 74, 89]` (Branch B), all `<= 140`.
   `Message order rows Branch A: 7`; `Message order rows Branch
   B: 10`; `Commit boundaries rows: 3`; `RESULT: PASS`. Kroki:
   `Kroki block 1: HTTP 200, bytes=26548, has <svg: True`;
   `Kroki block 2: HTTP 200, bytes=30097, has <svg: True`;
   `KROKI: PASS`; exit `0`.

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
