# Challenge After Expiry to VOID — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-10**). Done criterion: a foreign reservation
> (different `reservationId`) is not affected — the release
> guard is `reservationId`-scoped and `VOID` is scoped to
> this `paymentId` / `authorizeOperationId` only. The diagram
> below is derived primarily from Technical Specification
> v2.14 §3.5.3 steps 4–6 and §3.5.3 deadline / TTL
> paragraphs, with supporting rules from §3.4.4, §3.6.1,
> §3.6.2, §4.4.1 and §18 scenario 24, and
> `docs/architecture/coding-rules.md` §1–§2. No
> implementation code exists; this file is not evidence of
> implementation. The PSP requires a challenge, Payment
> stores `REQUIRES_ACTION`, and the client completes the
> challenge externally. The action deadline passes with no
> trustworthy result, the Inventory sweeper releases only
> this `reservationId` by TTL, Booking moves to `EXPIRED`,
> and the late confirmed success ends in `VOID`. A foreign
> reservation is not released, re-held or voided.

## Purpose

Show, in order, how a challenge finishing after expiry
leads to `VOID` without touching any other reservation.
Workflow authorizes once; the PSP answers
`REQUIRES_ACTION`; Payment records the action deadline —
the minimum of the challenge deadline and
`hold_expires_at` — and the challenge id, and Workflow
waits. The client completes the challenge via `actionUrl`
externally, but completion is not proof. When the deadline
passes with no trustworthy result Payment moves to
`UNKNOWN` (not failure), preserving the `VOID` intent and
releasing nothing on assumption. The Inventory sweeper
then commits a conditional `release` for this
`reservationId` only; Workflow confirms the release by
querying Inventory state, and Booking moves to `EXPIRED`
in one local Booking transaction. Only after
`getOperationStatus` confirms the late success does
Payment `void` under a distinct `voidOperationId`. The
diagram makes the two commit boundaries unambiguous: one
local Inventory transaction for the release and one local
Booking transaction for `EXPIRED`. Payment-local writes
are not commit boundaries. No transaction spans any
message.

### Orchestrator pin decisions

The decisions below are Orchestrator pin decisions for
task 1.5-10, labelled as such; they are not quoted from
the specification:

- **D1.** Exactly one `sequenceDiagram` block, exactly
  7 participants in order: `Client`, `Workflow`,
  `Payment`, `PSP`, `Sweeper`, `Inventory`, `Booking`.
  No other participant is declared or auto-created.
- **D2.** Exactly one authorize operation: one
  `authorizeOperationId`, two hops. The challenge
  completion creates no new authorize. A repeat
  callback/challenge creates no new authorize (§3.6.2).
- **D3.** The action deadline is the minimum of the
  challenge deadline and `hold_expires_at` (§3.6.2);
  the same hold TTL applies, with no extension in MVP
  (§3.5.3 TTL paragraph). Challenge completion is not
  proof; only a signed webhook or a server-to-server
  status inquiry is trustworthy. The drawn result path
  is `getOperationStatus`.
- **D4.** Expiry release is owned by the Inventory
  sweeper only, under the conditional guard: still
  `HELD`, `reservationId` match,
  `hold_expires_at <= database_now()` (§3.4.4). No
  `Payment -> Inventory` or `Workflow -> Inventory:
  release` message is drawn. `CONFIRMED` appears only
  as a negated invariant, never as an effect.
- **D5.** Exactly two commit boundaries: (a) the
  Inventory release, (b) Booking `EXPIRED`. Payment
  writes (`REQUIRES_ACTION`, `UNKNOWN`, inquiry result,
  void execution) are not commit boundaries. No
  transaction spans any message.
- **D6.** A foreign reservation (different
  `reservationId`) is untouched: the release guard is
  `reservationId`-scoped and `VOID` is scoped to this
  `paymentId` / `authorizeOperationId` only.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on
  blocks 1.3 and 1.4, both closed), task 1.5-10:
  challenge after expiry → `VOID`; done criterion: a
  foreign reservation is not affected.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.5.3 steps
  4–6 (primary: PSP requires a challenge, Payment moves
  to `REQUIRES_ACTION`, the client completes the
  challenge externally, Workflow waits; challenge
  finishing after expiry → no allocation, late
  successful authorize → `VOID`), §3.5.3 TTL paragraph
  (same hold TTL, no extension in MVP), §3.5.3 deadline
  paragraph (`REQUIRES_ACTION` deadline = min(challenge
  deadline, `hold_expires_at`); on deadline without a
  trustworthy result Payment → `UNKNOWN`, the hold is
  released by Inventory per §3.4.4, Booking → `EXPIRED`
  after confirmed release, `VOID` intent preserved),
  §3.6.2 (Payment stores `REQUIRES_ACTION`, action
  deadline and PSP challenge id; trustworthy result only
  via signed webhook or server-to-server inquiry; repeat
  callback/challenge creates no new authorize; expired
  hold → late authorize `VOID`, no old-hold restore;
  challenge time does not change hold TTL), §3.4.4
  (expiry owner = Inventory sweeper, not Workflow;
  conditional release only if still `HELD`,
  `reservationId` match,
  `hold_expires_at <= database_now()`; TTL alone changes
  nothing; Booking learns expiry via Workflow timer →
  query Inventory by `reservationId`, repeating while
  unreleased, then `EXPIRED`), §4.4.1 steps 3–4 (expiry
  incl. `REQUIRES_ACTION` deadline → release, `EXPIRED`,
  `VOID` intent; late success → `VOID`, definitive
  refusal → `FAILED`), §3.6.1 (`void` for unknown
  authorize preserves intent, runs after confirmed
  success; `getOperationStatus` is the mandatory result
  path; each operation has its own stable ID),
  §18 scenario 24.
- [docs/diagrams/3ds-browser-return-no-confirmation.md](3ds-browser-return-no-confirmation.md)
  — 1.5-09 `REQUIRES_ACTION` / deadline / challenge id
  and browser return is not proof precedent (supporting
  only).
- [docs/diagrams/unknown-authorize-late-void.md](unknown-authorize-late-void.md)
  — 1.5-07 Branch B sweeper release, Workflow state
  query, `EXPIRED` and late-success `VOID` precedent
  (supporting only).
- [docs/diagrams/payment-state.md](payment-state.md) —
  `REQUIRES_ACTION --> UNKNOWN`, `UNKNOWN` non-terminal
  (supporting only).
- `docs/architecture/coding-rules.md` — §1–§2 (unknown
  outcome is not failure; late authorization after
  expiry must be voided, never re-held; release only by
  a committed Inventory transaction), §4 (local
  transactions only; no transaction across a call).
- `docs/architecture/risks.md` — no register entry is
  mapped for 1.5-10 in `tools/risks_task_map.json`
  (unmapped). Related entries R-02 and OQ-05 are cited,
  not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Exactly one `sequenceDiagram` block, declaring exactly
7 participants, in order: `Client`, `Workflow`,
`Payment`, `PSP`, `Sweeper`, `Inventory`, `Booking`. No
other participant is declared or auto-created. The block
uses an enlarged 18px font via the top-level `fontSize`
in the `%%{init}%%` directive, as the first line,
followed by `sequenceDiagram`. `Note` texts carry only
the key fact and stay at or under 140 characters;
exhaustive detail stays in the Message order and Commit
boundaries tables below. No transaction spans any
message.

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Client
    participant Workflow
    participant Payment
    participant PSP
    participant Sweeper
    participant Inventory
    participant Booking

    Note over Inventory: Precondition: HELD under reservationId, authorize sent, PSP answered REQUIRES_ACTION
    Workflow->>Payment: authorize (authorizeOperationId)
    Payment->>PSP: authorize (authorizeOperationId)
    PSP-->>Payment: REQUIRES_ACTION - challenge required (authorizeOperationId)
    Note over Payment: Stores REQUIRES_ACTION, deadline = min(challenge deadline, hold_expires_at), challenge id
    Client->>PSP: complete challenge via actionUrl (external redirect, no new authorize)
    Note over Payment: Deadline passed, no trustworthy result - not proof, UNKNOWN, VOID intent preserved, no release
    Sweeper->>Inventory: release (reservationId) - guard: HELD, reservationId match, hold_expires_at <= database_now()
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, HELD to AVAILABLE
    Inventory-->>Sweeper: released (reservationId)
    Workflow->>Inventory: get reservation state (reservationId)
    Inventory-->>Workflow: released (reservationId)
    Note over Booking: Commit boundary (b) - ONE local Booking transaction, Booking to EXPIRED, VOID intent preserved
    Payment->>PSP: getOperationStatus (authorizeOperationId)
    PSP-->>Payment: SUCCEEDED - late success, after hold already released (authorizeOperationId)
    Payment->>PSP: void (voidOperationId) - only after confirmed success
    PSP-->>Payment: void SUCCEEDED (voidOperationId)
    Note over Payment: Definitive refusal instead: FAILED, no VOID, no re-hold, no ALLOCATED, no CONFIRMED, foreign reservation untouched
```

## Message order

One row per numbered step, in execution order. `Note`
rows are marked as `Note`. Operation IDs shown in a step
are the IDs labelled on that message or `Note`. Step 0
is the precondition `Note`; steps 1–17 follow the
diagram top to bottom.

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 0 | — (`Note` over Inventory) | Precondition: resource `HELD` under `reservationId`; authorize sent, PSP answered `REQUIRES_ACTION`; action deadline = min(challenge deadline, `hold_expires_at`) | `reservationId`, `authorizeOperationId`. |
| 1 | Workflow → Payment | `authorize` | `authorizeOperationId`. |
| 2 | Payment → PSP | `authorize` | `authorizeOperationId`. |
| 3 | PSP → Payment | `REQUIRES_ACTION` — challenge required | `authorizeOperationId`. |
| 4 | — (`Note` over Payment) | Payment stores `REQUIRES_ACTION`, action deadline = min(challenge deadline, `hold_expires_at`), PSP challenge id; Workflow waits; no trustworthy result yet | `authorizeOperationId`, `paymentId`. |
| 5 | Client → PSP | Complete challenge via `actionUrl` — external redirect; no operation ID, no new authorize | — (no operation ID). |
| 6 | — (`Note` over Payment) | Deadline passed with no trustworthy result — challenge completion is not proof; Payment → `UNKNOWN` (not failure), `VOID` intent preserved, no release on assumption | `authorizeOperationId`, `paymentId`. |
| 7 | Sweeper → Inventory | `release` — conditional guard: still `HELD`, `reservationId` match, `hold_expires_at <= database_now()` | `reservationId`. |
| 8 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, `HELD -> AVAILABLE` | `reservationId`. |
| 9 | Inventory → Sweeper | `released` | `reservationId`. |
| 10 | Workflow → Inventory | `get reservation state` — Workflow timer fired; drawn once, repeats while release uncommitted | `reservationId`. |
| 11 | Inventory → Workflow | `released` — confirmed release only now | `reservationId`. |
| 12 | — (`Note` over Booking) | Commit boundary (b): ONE local Booking transaction, Booking → `EXPIRED`, `VOID` intent preserved | `bookingId`, `reservationId`. |
| 13 | Payment → PSP | `getOperationStatus` — mandatory result path | `authorizeOperationId`. |
| 14 | PSP → Payment | `SUCCEEDED` — late success, after the hold was already released | `authorizeOperationId`. |
| 15 | Payment → PSP | `void` — only after confirmed success; `voidOperationId` is distinct from `authorizeOperationId` | `voidOperationId`. |
| 16 | PSP → Payment | `void SUCCEEDED` | `voidOperationId`. |
| 17 | — (`Note` over Payment) | Definitive refusal instead → operation `FAILED`, no `VOID`; no re-hold / no `ALLOCATED` / no `CONFIRMED`; a foreign reservation (different `reservationId`) is untouched | `authorizeOperationId`, `paymentId`. |

The diagram draws exactly 12 messages and 6 `Note`s
(including the precondition). Exactly one authorize
reaches the PSP (one `authorizeOperationId`, two hops —
steps 1–2). Exactly one `release` (step 7), exactly one
`void` (step 15) and exactly one `getOperationStatus`
(step 13). There is no `Payment -> Inventory` message,
no `Workflow -> Inventory: release` (step 10 is a state
query only), no `PSP -> Workflow` edge, and no
`Client -> Payment` / `Client -> API` confirmation
message. The only `CONFIRMED` token appears negated, in
step 17. No other `reservationId` value is drawn and no
other reservation is released, re-held or voided.

## Commit boundaries

Each boundary is a local transaction in the owning
module. No transaction spans any message. Exactly two
commit boundaries are drawn. Payment-local writes
(`REQUIRES_ACTION`, `UNKNOWN`, inquiry result, void
execution) are not commit boundaries.

| Boundary | Step | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Inventory release transaction | 7–8 | Inventory | ONE local transaction: conditional update `HELD -> AVAILABLE` on still-`HELD`, `reservationId` match and `hold_expires_at <= database_now()` | `Note` over `Inventory` at step 8. |
| (b) Booking `EXPIRED` transaction | 12 | Booking | ONE local transaction: Booking → `EXPIRED` after confirmed release, `VOID` intent preserved | `Note` over `Booking` at step 12. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.4.4, §3.12, §4.4.1, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Inventory release transaction | After the Inventory commit, before the `released` reply reaches the Sweeper (step 9). | The Workflow queries the reservation state by `reservationId` (step 10) and acts only on the confirmed release; a repeated sweeper `release` fails the still-`HELD` guard. Payment releases nothing on assumption while the outcome is `UNKNOWN`. | Exactly one `HELD → AVAILABLE` transition, by TTL-driven conditional release only; no release on assumption. |
| (b) Booking `EXPIRED` transaction | After the Booking commit, before `getOperationStatus` resolves the authorize (step 13). | Payment status inquiry by `authorizeOperationId` (or a verified webhook) is the source of truth; a late `SUCCEEDED` is followed by `void` with a distinct `voidOperationId`, never by a re-hold. | `EXPIRED` is written only after a confirmed release, the `VOID` intent is preserved, and no `CONFIRMED` is issued for the released hold. |
## Invariants preserved

- A foreign reservation is not affected: the release
  guard is `reservationId`-scoped (still `HELD`,
  `reservationId` match,
  `hold_expires_at <= database_now()`) and `VOID` is
  scoped to this `paymentId` / `authorizeOperationId`
  only. No other reservation is released, re-held or
  voided (§3.4.4, §3.6.1, §3.6.2, §18 scenario 24).
- Unknown outcome is not failure: when the action
  deadline passes with no trustworthy result, Payment
  moves to `UNKNOWN` (not failure), preserves the
  `VOID` intent and releases nothing on assumption
  (§3.5.3 deadline paragraph, §4.4.1, coding-rules
  §1–§2).
- Challenge completion is not proof. Only a signed
  webhook or a server-to-server status inquiry is the
  source of truth; the drawn result path is
  `getOperationStatus` (§3.5.3, §3.6.1, §3.6.2).
- Expiry owner is the Inventory sweeper, not Workflow;
  TTL alone changes nothing and an expired-but-unreleased
  resource stays `HELD` until the release transaction
  commits (§3.4.4).
- Booking learns expiry via Workflow timer → query
  Inventory by `reservationId`, repeating while release
  is uncommitted, then moves to `EXPIRED` only after
  confirmed release (§3.4.4).
- A released hold is never restored by a later
  successful authorize; late success ends in `VOID`
  under a distinct `voidOperationId`, executed only
  after confirmation of successful authorization
  (§3.4.4, §3.6.1, §3.6.2, §4.4.1). Definitive refusal
  ends the operation `FAILED`, with no `VOID`.
- Exactly one authorize operation: the challenge and
  any repeat callback create no new authorize (§3.6.2);
  retries and inquiry reuse the same
  `authorizeOperationId`.
- The action deadline is the minimum of the challenge
  deadline and `hold_expires_at`; the same hold TTL
  applies, with no extension in MVP (§3.5.3, §3.6.2).
- `CONFIRMED` appears only as a negated invariant on
  this path; no allocation, no `ALLOCATED` and no
  confirmation follow a late success (§3.5.3 steps 4–6,
  §3.6.2).
- Each boundary is a local transaction in the owning
  module; no transaction spans a message
  (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The
following are cited only; their owners and closing
gates are in `docs/architecture/risks.md`. No register
entry is mapped for 1.5-10 in
`tools/risks_task_map.json` (unmapped).

- `OPEN — R-02` — Inventory released while an outcome
  is unknown, or a late authorize recreating an expired
  hold. Cited, not decided: this diagram shows the
  specified handling (deadline → `UNKNOWN`, sweeper
  release by TTL, late success → `VOID`), not the
  workflow implementation evidence R-02 still requires.
- `OPEN — OQ-05` — real PSP: authorize/capture, 3-D
  Secure, idempotency, status inquiry, webhook signing,
  refund and settlement files. Cited, not decided:
  `REQUIRES_ACTION`, `actionUrl`, the action deadline
  and `getOperationStatus` here are the emulator-level
  contract from §3.5.3/§3.6.1/§3.6.2 only.
- Fenced to sibling tasks, not drawn here: browser
  return without confirmation (1.5-09), generic
  lost-response unknown authorize (1.5-07), cancel
  arbitration (1.5-11). Recovery paths after a crash at
  each commit: see [Recovery paths](#recovery-paths).
- Beyond those fences, **none deferred**: no new
  deferral is introduced by this diagram.

## Verification

Verification was run in the `wt/1.5-10` worktree for
this task (1.5-10, new file only). The exact commands
and observed results are recorded below after the run.

1. Structural check plus Kroki render (scratch script,
   not committed), POSTing the fenced `mermaid` block
   to `https://kroki.io/mermaid/svg` with a browser
   `User-Agent`:

   ```bash
   python3 <scratch>/verify_1510.py docs/diagrams/challenge-after-expiry-void.md
   ```

   Observed: `mermaid blocks: 1`; the block starts with
   the exact init directive `%%{init: {"fontSize": 18}}%%`,
   second line `sequenceDiagram`. `declared: ['Client',
   'Workflow', 'Payment', 'PSP', 'Sweeper', 'Inventory',
   'Booking']`, `used: ['Booking', 'Client', 'Inventory',
   'PSP', 'Payment', 'Sweeper', 'Workflow']` — declared
   == used. Messages in order: `Workflow->>Payment:
   authorize (authorizeOperationId)`, `Payment->>PSP:
   authorize (authorizeOperationId)`, `PSP-->>Payment:
   REQUIRES_ACTION - challenge required
   (authorizeOperationId)`, `Client->>PSP: complete
   challenge via actionUrl (external redirect, no new
   authorize)`, `Sweeper->>Inventory: release
   (reservationId) - guard: HELD, reservationId match,
   hold_expires_at <= database_now()`,
   `Inventory-->>Sweeper: released (reservationId)`,
   `Workflow->>Inventory: get reservation state
   (reservationId)`, `Inventory-->>Workflow: released
   (reservationId)`, `Payment->>PSP:
   getOperationStatus (authorizeOperationId)`,
   `PSP-->>Payment: SUCCEEDED - late success, after hold
   already released (authorizeOperationId)`,
   `Payment->>PSP: void (voidOperationId) - only after
   confirmed success`, `PSP-->>Payment: void SUCCEEDED
   (voidOperationId)` — 12 messages / 6 Notes, exactly
   one authorize operation (two hops), exactly one
   `release`, exactly one `void` command and exactly one
   `getOperationStatus`; forbidden edges absent
   (`Payment -> Inventory`, `Workflow -> Inventory:
   release`, `PSP -> Workflow`, `Client -> Payment` /
   `Client -> API`), no `capture` in the diagram or
   Message order, `CONFIRMED` negated only. `notes: 6
   full-line lengths: [109, 112, 117, 97, 117, 137] text
   lengths: [84, 89, 94, 72, 94, 114]`, all `<= 140`;
   `commit boundary notes: 2`. Kroki: `Kroki: HTTP 200,
   bytes=36062, has <svg: True`; all key labels present
   (`Client`, `Workflow`, `Payment`, `PSP`, `Sweeper`,
   `Inventory`, `Booking`, `REQUIRES_ACTION`,
   `authorizeOperationId`, `voidOperationId`,
   `getOperationStatus`, `reservationId`, `actionUrl`,
   `EXPIRED`, `UNKNOWN`); `KROKI: PASS`; `RESULT: PASS`;
   exit `0`. (Three initial probe runs failed on
   probe-side issues only: the `void` count matched the
   `void SUCCEEDED` reply as well as the command, the ID
   check wrongly required an ID on the intentionally
   ID-less `Client -> PSP` challenge, and the
   `CONFIRMED` check matched the explanatory prose
   sentence below the Message order table; the probe was
   tightened to command labels / table rows and the run
   above passed.)

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

No other tests were run: there is no
Payment/Inventory/Booking code in this task (diagram
only, block 1.5), so unit/integration/ArchUnit suites
are not applicable and none is claimed as passed.
