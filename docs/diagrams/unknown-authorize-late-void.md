# Unknown Authorize Outcome and Late VOID — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-07**). The diagram below is derived primarily from
> Technical Specification v2.14 §4.4.1 (unknown authorize outcome),
> with supporting rules from §3.4.4, §3.5.1, §3.6.1, §3.6.2, §4.5
> and §11.2 items 13 and 24, and `docs/architecture/coding-rules.md`
> §1–§2. No implementation code exists; this file is not evidence of
> implementation. Two branches are drawn from the same precondition
> (authorize sent, response lost, operation `UNKNOWN`). Branch A:
> the hold is still valid when the PSP confirms success, so the
> process continues and no `VOID` and no release occur. Branch B:
> the hold expires first, the Inventory sweeper releases the
> resource by TTL, Booking moves to `EXPIRED`, and the late
> confirmed success ends in `VOID`. The resource is released **only**
> by the sweeper's TTL-driven conditional release — never by
> Payment, never by Workflow, and never by the passage of time
> alone. `Sweeper` is an Inventory-internal component (owner of
> expiry, §3.4.4), not a bounded context.

## Purpose

Show, in order, how an unknown `authorize` outcome is resolved by
status inquiry rather than by assumption, and what differs when the
hold is still valid versus when it has expired. Branch A: Payment
marks the operation `UNKNOWN` (not failure), inquires with
`getOperationStatus`, and on confirmed success while the hold is
still `HELD` and unexpired the process continues — no `VOID`, no
release. Branch B: the sweeper's conditional `release` commits
`HELD -> AVAILABLE` under the TTL guard, Workflow confirms the
release by querying Inventory state by `reservationId` (repeating
while the release is uncommitted), Booking moves to `EXPIRED` in
one local Booking transaction preserving the `VOID` intent, and the
late confirmed success is cancelled with `void` under a distinct
`voidOperationId`. If inquiry instead returns a definitive refusal,
the operation ends `FAILED` and no `VOID` is sent. The diagram
makes the two Branch B commit boundaries unambiguous: one local
Inventory transaction for the conditional release and one local
Booking transaction for `EXPIRED`. Branch A commits no state
transition. No transaction spans any message.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4, both closed), task 1.5-07: unknown authorize and
  late `VOID`; done criterion: the resource is released only by
  TTL.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.4.1 (primary:
  Payment marks the result `UNKNOWN` and inquires the provider
  status; while the hold is valid, confirmed success continues;
  on hold expiry the place is released by Inventory per TTL,
  Booking moves to `EXPIRED` after confirmed release, Payment
  saves the `VOID` intent; late success ends in `VOID`,
  definitive refusal ends in `FAILED`), §3.4.4 (expiry owner is
  the Inventory sweeper; release is conditional — still `HELD`,
  `reservationId` match, `hold_expires_at <= database_now()`;
  TTL alone changes nothing; a released hold is not restored by a
  later successful authorize — Payment must `VOID`; Booking
  learns expiry via Workflow timer → query Inventory by
  `reservationId`, repeating while release is uncommitted, then
  `EXPIRED`, preserving the `VOID` intent if authorize is
  unknown), §3.6.1 (`void` for an unknown authorize saves intent
  and executes only after confirmation of successful
  authorization; `getPaymentStatus`/`getOperationStatus` is the
  mandatory result path; each operation has its own stable
  operation ID), §4.5 (unknown authorize: Payment establishes
  the result; late successful authorize gets `VOID`; no release
  on assumption), §3.6.2 (if the hold expired before confirmed
  successful authorize, late authorization ends in `VOID`;
  Inventory does not restore the old hold), §11.2 items 13 and
  24 (late authorize → `VOID`, other reservations untouched).
- [docs/diagrams/expiry-vs-allocate.md](expiry-vs-allocate.md) —
  Branch B sweeper release, Workflow state query and `EXPIRED`
  flow precedent (supporting only).
- [docs/diagrams/release-before-hold.md](release-before-hold.md) —
  `Note`-only arrival and commit-boundary style (supporting
  only).
- [docs/diagrams/payment-result-relay.md](payment-result-relay.md) —
  Payment status inquiry precedent (supporting only).
- `docs/architecture/coding-rules.md` — §1–§2 (unknown outcome
  is not failure; late authorization after expiry must be
  voided, never re-held; release only by a committed Inventory
  transaction), §4 (local transactions only; no transaction
  across a call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-07 in `tools/risks_task_map.json` (unmapped).
  Related entries R-02 and OQ-05 are cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per branch. Branch A declares
exactly 3 participants, in order: `Workflow`, `Payment`, `PSP`.
Branch B declares exactly 6 participants, in order: `Workflow`,
`Payment`, `PSP`, `Sweeper`, `Inventory`, `Booking`. No other
participant is declared or auto-created. Both blocks use an
enlarged 18px font via the top-level `fontSize` in the
`%%{init}%%` directive, as the first line, followed by
`sequenceDiagram`. `Note` texts carry only the key fact and stay
at or under 140 characters; exhaustive guard detail stays in
the Message order and Commit boundaries tables below. No
transaction spans any message.

### Branch A — success confirmed while the hold is still valid

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Payment
    participant PSP

    Workflow->>Payment: authorize (authorizeOperationId)
    Payment->>PSP: authorize (authorizeOperationId)
    Note over Payment: UNKNOWN, not failure - response lost, hold still HELD and unexpired
    Payment->>PSP: getOperationStatus (authorizeOperationId)
    PSP-->>Payment: SUCCEEDED (authorizeOperationId)
    Note over Payment: Hold still valid, process continues on confirmed success
```

### Branch B — hold expires first, late success ends in VOID

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Payment
    participant PSP
    participant Sweeper
    participant Inventory
    participant Booking

    Note over Inventory: Precondition - resource HELD under reservationId, authorize SENT, response lost, operation UNKNOWN
    Workflow->>Payment: authorize (authorizeOperationId)
    Payment->>PSP: authorize (authorizeOperationId)
    Note over Payment: UNKNOWN, not failure - VOID intent preserved, no release on assumption
    Sweeper->>Inventory: release (reservationId)
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, HELD to AVAILABLE
    Inventory-->>Sweeper: released (reservationId)
    Workflow->>Inventory: get reservation state (reservationId)
    Inventory-->>Workflow: released (reservationId)
    Note over Booking: Commit boundary (b) - ONE local Booking transaction, Booking to EXPIRED, VOID intent preserved
    Payment->>PSP: getOperationStatus (authorizeOperationId)
    PSP-->>Payment: SUCCEEDED (authorizeOperationId)
    Payment->>PSP: void (voidOperationId)
    PSP-->>Payment: void SUCCEEDED (voidOperationId)
    Note over Payment: Definitive refusal instead would end operation FAILED, with no VOID
```

## Message order

One row per numbered step of each branch, in execution order.
`Note` rows are marked as `Note`. Operation IDs shown in a step
are the IDs labelled on that message or `Note`.

### Branch A — success confirmed while the hold is still valid

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | Workflow → Payment | `authorize` | `authorizeOperationId`. |
| 2 | Payment → PSP | `authorize` — response lost / transport timeout | `authorizeOperationId`. |
| 3 | — (`Note` over Payment) | Payment marks the operation `UNKNOWN` (not failure); hold still `HELD` and unexpired | `authorizeOperationId`, `reservationId`. |
| 4 | Payment → PSP | `getOperationStatus` — mandatory result path | `authorizeOperationId`. |
| 5 | PSP → Payment | `SUCCEEDED` | `authorizeOperationId`. |
| 6 | — (`Note` over Payment) | Hold still valid, process continues on confirmed success; no `VOID`, no release | `authorizeOperationId`. |

Branch A draws exactly one authorize operation (one
`authorizeOperationId`, two hops), zero `void` and zero `release`
messages. No `Inventory`, `Sweeper` or `Booking` participant
appears in this branch.

### Branch B — hold expires first, late success ends in VOID

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 0 | — (`Note` over Inventory) | Precondition: resource `HELD` under `reservationId`, authorize `SENT` with response lost, operation `UNKNOWN` | `reservationId`, `authorizeOperationId`. |
| 1 | Workflow → Payment | `authorize` | `authorizeOperationId`. |
| 2 | Payment → PSP | `authorize` — response lost | `authorizeOperationId`. |
| 3 | — (`Note` over Payment) | Payment marks `UNKNOWN` (not failure), preserves the `VOID` intent, releases nothing on assumption | `authorizeOperationId`. |
| 4 | Sweeper → Inventory | `release` — conditional guard: still `HELD`, `reservationId` match, `hold_expires_at <= database_now()` | `reservationId`. |
| 5 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, `HELD -> AVAILABLE` | `reservationId`. |
| 6 | Inventory → Sweeper | `released` | `reservationId`. |
| 7 | Workflow → Inventory | `get reservation state` — Workflow timer fired; drawn once, repeated while the release is uncommitted | `reservationId`. |
| 8 | Inventory → Workflow | `released` — confirmed release; Booking → `EXPIRED` only now | `reservationId`. |
| 9 | — (`Note` over Booking) | Commit boundary (b): ONE local Booking transaction, Booking → `EXPIRED`, `VOID` intent preserved | `bookingId`, `reservationId`. |
| 10 | Payment → PSP | `getOperationStatus` — mandatory result path | `authorizeOperationId`. |
| 11 | PSP → Payment | `SUCCEEDED` — late success, after the hold was already released | `authorizeOperationId`. |
| 12 | Payment → PSP | `void` — executed only after confirmed success; `voidOperationId` is distinct from `authorizeOperationId` | `voidOperationId`. |
| 13 | PSP → Payment | `void SUCCEEDED` | `voidOperationId`. |
| 14 | — (`Note` over Payment) | Definitive-failure alternative (not a message): if inquiry returns definitive refusal, operation → `FAILED`, no `VOID` | `authorizeOperationId`. |

Branch B draws exactly one authorize operation (one
`authorizeOperationId`, two hops), exactly one `release` and
exactly one `void`. No `Workflow → Inventory: release`, no
`Payment → Inventory` message of any kind, no re-hold, and no
`CONFIRMED` appear. The resource is released only by the
sweeper's TTL-driven conditional release at step 4–6.

## Commit boundaries

Each boundary is a local transaction in the owning module. No
transaction spans any message. Branch A draws no commit boundary
(no state transition is committed in this diagram). Branch B
draws exactly two boundaries. Payment operation status writes
(`UNKNOWN`, inquiry result, `void` execution) are Payment-local
records, not transactions spanning messages.

| Boundary | Branch | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Inventory release transaction | B | Inventory | ONE local transaction: conditional update `HELD -> AVAILABLE` on still-`HELD`, `reservationId` match and `hold_expires_at <= database_now()` | `Note` over `Inventory` at Branch B step 5. |
| (b) Booking `EXPIRED` transaction | B | Booking | ONE local transaction: Booking → `EXPIRED` after confirmed release, `VOID` intent preserved | `Note` over `Booking` at Branch B step 9. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.4.4, §3.12, §4.4.1, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Inventory release transaction (Branch B) | After the Inventory commit, before the `released` reply reaches the Sweeper (Branch B step 6). | The Workflow queries the reservation state by `reservationId` (Branch B step 7) and acts only on the confirmed release; a repeated sweeper `release` fails the still-`HELD` guard. Payment releases nothing on assumption while the authorize outcome is `UNKNOWN`. | Exactly one `HELD → AVAILABLE` transition, by TTL-driven conditional release only; no release on assumption. |
| (b) Booking `EXPIRED` transaction (Branch B) | After the Booking commit, before `getOperationStatus` resolves the authorize (Branch B step 10). | Payment status inquiry by `authorizeOperationId` (or a verified webhook) is the source of truth; a late `SUCCEEDED` is followed by `void` with a distinct `voidOperationId`, never by a re-hold. | `EXPIRED` is written only after a confirmed release, the `VOID` intent is preserved, and no `CONFIRMED` is issued for the released hold. |
## Invariants preserved

- Unknown outcome is not failure: a lost response after
  `authorize` is sent marks the operation `UNKNOWN`, and Payment
  establishes the result by `getOperationStatus` (§4.4.1,
  §3.6.1, coding-rules §1–§2).
- While the hold is valid, confirmed success continues the
  process; no `VOID` and no release (Branch A, §4.4.1).
- Expiry owner is the Inventory sweeper; release is conditional
  (still `HELD`, `reservationId` match, `hold_expires_at <=
  database_now()`); TTL alone changes nothing and an
  expired-but-unreleased resource stays `HELD` until the release
  transaction commits (§3.4.4).
- Booking learns expiry via Workflow timer → query Inventory by
  `reservationId`, repeating while release is uncommitted, then
  moves to `EXPIRED` only after confirmed release, preserving
  the `VOID` intent if authorize is unknown (§3.4.4).
- A released hold is never restored by a later successful
  authorize; late success ends in `VOID` under a distinct
  `voidOperationId`, and `void` executes only after confirmation
  of successful authorization (§3.4.4, §3.6.1, §3.6.2, §4.5).
- Definitive refusal ends the operation `FAILED`, with no
  `VOID` (§4.4.1).
- Each boundary is a local transaction in the owning module; no
  transaction spans a message (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The following
are cited only; their owners and closing gates are in
`docs/architecture/risks.md`. No register entry is mapped
for 1.5-07 in `tools/risks_task_map.json`.

- `OPEN — R-02` — Inventory released while an outcome is
  unknown, or a late authorize recreating an expired hold.
  Cited, not decided: this diagram shows the specified
  handling (release only by TTL, late success → `VOID`), not
  the workflow implementation evidence R-02 still requires.
- `OPEN — OQ-05` — real PSP: authorize/capture, 3-D Secure,
  idempotency, status inquiry, webhook signing, refund and
  settlement files. Cited, not decided: `getOperationStatus`
  and `void` here are the emulator-level contract from
  §3.6.1/§4.4.1 only.
- Fenced to sibling tasks, not drawn here: unknown capture
  (1.5-08), 3-D Secure / challenge after expiry (1.5-09,
  1.5-10), cancel arbitration (1.5-11). Recovery paths after a crash
  at each commit: see [Recovery paths](#recovery-paths).
- Beyond those fences, **none deferred**: no new deferral is
  introduced by this diagram.

## Verification

Verification was run in the `wt/1.5-07` worktree for this
task (1.5-07, new file only). The exact commands and observed
results are recorded below.

1. Structural check plus Kroki render (scratch script, not
   committed), POSTing both fenced `mermaid` blocks to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/verify_1507.py docs/diagrams/unknown-authorize-late-void.md
   ```

   Observed: `mermaid blocks: 2`; both blocks start with the
   exact init directive `%%{init: {"fontSize": 18}}%%`, second
   line `sequenceDiagram`; Branch A `declared:
   ['Workflow', 'Payment', 'PSP']`, `used: ['PSP', 'Payment',
   'Workflow']` — declared == used. Branch B `declared:
   ['Workflow', 'Payment', 'PSP', 'Sweeper', 'Inventory',
   'Booking']`, `used: ['Booking', 'Inventory', 'PSP',
   'Payment', 'Sweeper', 'Workflow']` — declared == used.
   Branch A messages in order: `Workflow->>Payment: authorize
   (authorizeOperationId)`, `Payment->>PSP: authorize
   (authorizeOperationId)`, `Payment->>PSP:
   getOperationStatus (authorizeOperationId)`, `PSP-->>Payment:
   SUCCEEDED (authorizeOperationId)`; one authorize operation
   (two hops, one `authorizeOperationId`), `release: 0`,
   `void: 0`, no `Inventory`/`Sweeper`/`Booking`. Branch B
   messages in order: `Workflow->>Payment: authorize
   (authorizeOperationId)`, `Payment->>PSP: authorize
   (authorizeOperationId)`, `Sweeper->>Inventory: release
   (reservationId)`, `Inventory-->>Sweeper: released
   (reservationId)`, `Workflow->>Inventory: get reservation
   state (reservationId)`, `Inventory-->>Workflow: released
   (reservationId)`, `Payment->>PSP: getOperationStatus
   (authorizeOperationId)`, `PSP-->>Payment: SUCCEEDED
   (authorizeOperationId)`, `Payment->>PSP: void
   (voidOperationId)`, `PSP-->>Payment: void SUCCEEDED
   (voidOperationId)`; one authorize operation, `release: 1`,
   `void: 1`; no `Payment -> Inventory`, no
   `Workflow -> Inventory: release`, and no `allocate` /
   `capture` / `CONFIRMED` token. `note lengths: [90, 79]`
   (Branch A) and `[124, 93, 97, 117, 90]` (Branch B), all
   `<= 140`. Kroki: `Kroki block 1: HTTP 200, bytes=25996,
   has <svg: True`; `Kroki block 2: HTTP 200, bytes=33257,
   has <svg: True`; `KROKI: PASS`; `RESULT: PASS`; exit `0`.
   (Two initial probe runs failed on probe-side filters only —
   `getOperationStatus` matched as `authorize`, and `released`
   replies matched as `release` commands; the filters were
   tightened to command labels and the run re-executed to the
   PASS above.)

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit
   `0`.

No other tests were run: there is no Payment/Inventory/Booking
code in this task (diagram only, block 1.5), so unit/integration/
ArchUnit suites are not applicable and none is claimed as
passed.
