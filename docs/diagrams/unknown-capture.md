# Unknown Capture Outcome — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-08**). Done criterion: the resource stays
> `ALLOCATED` while the capture outcome is unknown. The diagram
> below is derived primarily from Technical Specification v2.14
> §4.4.2 (unknown capture outcome), with supporting rules from
> §3.4.3, §3.5.3, §3.5.4, §3.6.1, §3.12, §3.13, §4.5, §5.2 and
> §5.5, and `docs/architecture/coding-rules.md` §1–§2. No
> implementation code exists; this file is not evidence of
> implementation. Both blocks start from the same precondition
> (capture sent, response lost, operation `UNKNOWN`, resource
> already `ALLOCATED`). Block A: the status inquiry confirms
> capture success, so the process continues to `SOLD`, ticket
> issuance and `CONFIRMED`. Block B: the status inquiry
> establishes a definitive refusal, so compensation runs and
> the resource is released. In both blocks the resource stays
> `ALLOCATED` until a trustworthy result is established — it
> is never released on assumption, and `ALLOCATED` cannot
> expire automatically.

## Purpose

Show, in order, how an unknown `capture` outcome is resolved
by status inquiry rather than by assumption, and what differs
when the inquiry confirms success versus a definitive
refusal. In both blocks Payment marks the operation
`UNKNOWN` / `PENDING_RECONCILIATION` (not failure) and
inquires with `getOperationStatus` reusing the same
`captureOperationId`. Block A continues only on confirmed
capture success: `confirmSold`, ticket issuance, then
`CONFIRMED`. Block B compensates only after a definitive
refusal is reliably established, ending in a committed
`ALLOCATED -> AVAILABLE` release. The diagram makes the
commit boundaries unambiguous: Block A has two (Inventory
`confirmSold` and Ticketing issuance); Block B has one
(Inventory `release`). No transaction spans any message.
Reconciliation (§3.12) and the §3.13 inquiry schedule are
described in prose and tables only; neither is drawn as a
participant.

### Orchestrator pin decisions

The decisions below are Orchestrator pin decisions for
task 1.5-08, labelled as such; they are not quoted from the
specification:

- **D1.** Split by trustworthy resolution outcome, not by
  TTL: Block A = confirmed capture success, Block B =
  definitive (trustworthy) refusal. Unlike unknown
  authorize (1.5-07), `ALLOCATED` cannot expire
  automatically (§3.4.3), so neither block contains
  `Sweeper`, TTL, `EXPIRED` or `HELD`. The only difference
  between the blocks is the inquiry result.
- **D2.** The drawn result path is a status inquiry
  (`Payment -> PSP: getOperationStatus (captureOperationId)`,
  §4.4.2 step 3, §3.6.1). A verified webhook is the
  alternative trustworthy path — mentioned in a `Note` /
  prose only, never drawn as a message. The Relay /
  Dispatcher / Booking-inbox chain is not drawn (fenced
  to 1.5-04 and `purchase-reserved-seating.md` Phase 2b).
- **D3.** Block B draws `release` only — no `void` and no
  Booking terminal state. §3.5.4/§4.5 say void/release
  "in an admissible order" without enumerating the order,
  and the terminal Booking state after compensation is
  OPEN — OQ-12. Block B ends at the committed
  `ALLOCATED -> AVAILABLE` release.
- **D4.** Exactly one capture operation per block: one
  `captureOperationId`, distinct from `authorizeOperationId`;
  inquiry and retries reuse the same ID, never a second
  capture with a new ID (§3.6.1, §3.5.5).
- **D5.** `CONFIRMED` only after `SOLD` + issuance (Block A
  last step, §3.5.3 steps 8–9, §5.5). Cancel-intent
  conditionality of `CONFIRMED` is fenced to 1.5-11.
- **D6.** Reconciliation is `Note` / prose only. The
  §3.12 case and the §3.13 inquiry schedule (10 s, 30 s,
  1, 2, 5 min, then every 15 min; webhook ends the wait;
  `capture` `UNKNOWN` alert 15 min, manual queue 1 h,
  resource stays `ALLOCATED`) are never drawn as a
  participant.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on
  blocks 1.3 and 1.4, both closed), task 1.5-08: unknown
  capture; done criterion: the resource stays `ALLOCATED`.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.4.2 (primary:
  on network timeout Payment marks the result
  `UNKNOWN`/`PENDING_RECONCILIATION`, Inventory stays
  `ALLOCATED`, Payment requests the provider status or
  waits for a trustworthy webhook, reconciliation repeats
  the check; confirmed capture continues to `SOLD` and
  Ticket Issuance, definitive refusal starts compensation;
  automatic release on an unknown financial result is
  forbidden), §3.4.3 (`ALLOCATED` is assigned under a
  confirmed payment authorization and cannot expire
  automatically; `ALLOCATED -> AVAILABLE` only after a
  reliably established capture failure or successful
  `VOID`; `ALLOCATED -> SOLD` on confirmed capture),
  §3.5.3 steps 7–9 (after confirmed `ALLOCATED`, Payment
  executes `CAPTURE`; after confirmed capture Inventory
  moves `ALLOCATED -> SOLD`; Ticketing issues
  idempotently; Booking becomes `CONFIRMED` only after
  confirmed `SOLD` and issuance of every order unit),
  §3.5.4 (after capture is sent or at `CAPTURE_UNKNOWN`
  the resource stays `ALLOCATED` until the capture result
  is confirmed; on reliably established capture failure,
  void/release run in an admissible order), §3.6.1 (each
  operation has its own stable ID and idempotency key;
  a repeat with a new ID must not be created because of
  a transport timeout; `getPaymentStatus` /
  `getOperationStatus` is the mandatory result path;
  operation statuses include `SENT`, `SUCCEEDED`,
  `FAILED`, `UNKNOWN`, `RECONCILIATION_REQUIRED`), §3.12
  (reconciliation covers unknown-status operations and
  `ALLOCATED` held longer than allowed; an open case does
  not cancel automatic checks; `ALLOCATED` must not be
  released while a financial operation result is
  unknown), §3.13 (unknown result is requested after
  10 s, 30 s, 1, 2 and 5 minutes, then every 15 minutes;
  a webhook is accepted at any time and ends the wait;
  `capture` `UNKNOWN`: alert 15 min, manual queue 1 h,
  resource stays `ALLOCATED`), §4.5 (cancellation rules;
  void/release on definitive capture failure in an
  admissible order), §5.2 (Payment operation statuses;
  `UNKNOWN` is not a terminal refusal), §5.5 (unknown
  capture holds the resource in `ALLOCATED`; `CONFIRMED`
  only after confirmed capture, `SOLD` and successful
  issuance of every unit; cancellation race: no release
  before a trustworthy result).
- [docs/diagrams/unknown-authorize-late-void.md](unknown-authorize-late-void.md)
  — structure, `Note`-only commit-boundary style and
  status-inquiry precedent (supporting only).
- [docs/diagrams/purchase-reserved-seating.md](purchase-reserved-seating.md)
  — Phase 2b payment-result relay chain (supporting
  only; the Relay / Dispatcher / Booking-inbox chain is
  not drawn here).
- `docs/architecture/coding-rules.md` — §1–§2 (unknown
  outcome is not failure; if capture is unknown the
  resource remains `ALLOCATED` until a trustworthy result
  and required reconciliation/compensation; never release
  on assumption; `CONFIRMED` only after confirmed capture,
  `SOLD` and issuance), §4 (local transactions only; no
  transaction across a call).
- `docs/architecture/risks.md` — no register entry is
  mapped for 1.5-08 in `tools/risks_task_map.json`
  (unmapped). Related entries R-02, OQ-05 and OQ-12 are
  cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per resolution outcome.
Block A declares exactly 6 participants, in order:
`Workflow`, `Payment`, `PSP`, `Inventory`, `Ticketing`,
`Booking`. Block B declares exactly 4 participants, in
order: `Workflow`, `Payment`, `PSP`, `Inventory`. No other
participant is declared or auto-created in either block.
Both blocks use an enlarged 18px font via the top-level
`fontSize` in the `%%{init}%%` directive, as the first
line, followed by `sequenceDiagram`. `Note` texts carry
only the key fact and stay at or under 140 characters;
exhaustive guard detail stays in the Message order and
Commit boundaries tables below. No transaction spans any
message.

### Block A — confirmed capture success

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Payment
    participant PSP
    participant Inventory
    participant Ticketing
    participant Booking

    Note over Inventory: Precondition: ALLOCATED confirmed, capture SENT, response lost, operation UNKNOWN
    Workflow->>Payment: capture (captureOperationId)
    Payment->>PSP: capture (captureOperationId)
    Note over Payment: UNKNOWN / PENDING_RECONCILIATION, not failure, resource stays ALLOCATED
    Payment->>PSP: getOperationStatus (captureOperationId)
    PSP-->>Payment: SUCCEEDED (captureOperationId)
    Note over Payment: Trustworthy success resolved, no compensation, continue - verified webhook is alternative
    activate Inventory
    Workflow->>Inventory: confirmSold (reservationId)
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, ALLOCATED to SOLD
    Inventory-->>Workflow: sold (reservationId)
    deactivate Inventory
    activate Ticketing
    Workflow->>Ticketing: issueTickets (ticketIssuanceId)
    Note over Ticketing: Commit boundary (b) - ONE local Ticketing transaction, idempotent by ticketIssuanceId
    Ticketing-->>Workflow: issued (ticketIssuanceId)
    deactivate Ticketing
    Workflow->>Booking: CONFIRMED (bookingId)
```

### Block B — definitive refusal, compensation by release

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Workflow
    participant Payment
    participant PSP
    participant Inventory

    Note over Inventory: Precondition: ALLOCATED confirmed, capture SENT, response lost, operation UNKNOWN
    Workflow->>Payment: capture (captureOperationId)
    Payment->>PSP: capture (captureOperationId)
    Note over Payment: UNKNOWN / PENDING_RECONCILIATION, not failure, resource stays ALLOCATED
    Payment->>PSP: getOperationStatus (captureOperationId)
    PSP-->>Payment: FAILED (captureOperationId)
    Note over Payment: Definitive refusal established, compensation only now - no release on assumption earlier
    Workflow->>Inventory: release (reservationId)
    Note over Inventory: Commit boundary (a) - ONE local Inventory transaction, ALLOCATED to AVAILABLE
    Inventory-->>Workflow: released (reservationId)
```

## Message order

One row per numbered step of each block, in execution
order. `Note` rows are marked as `Note`. Operation IDs
shown in a step are the IDs labelled on that message or
`Note`.

### Block A — confirmed capture success

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 0 | — (`Note` over Inventory) | Precondition: `ALLOCATED` confirmed, capture `SENT` with response lost, operation `UNKNOWN` | `reservationId`, `captureOperationId`. |
| 1 | Workflow → Payment | `capture` | `captureOperationId`. |
| 2 | Payment → PSP | `capture` — response lost / transport timeout | `captureOperationId`. |
| 3 | — (`Note` over Payment) | Payment marks the operation `UNKNOWN` / `PENDING_RECONCILIATION` (not failure); resource stays `ALLOCATED` | `captureOperationId`. |
| 4 | Payment → PSP | `getOperationStatus` — drawn result path (§4.4.2 step 3, §3.6.1); a verified webhook is the alternative trustworthy path, not drawn | `captureOperationId`. |
| 5 | PSP → Payment | `SUCCEEDED` — trustworthy success resolved | `captureOperationId`. |
| 6 | — (`Note` over Payment) | Trustworthy success resolved; no compensation; continue | `captureOperationId`. |
| 7 | Workflow → Inventory | `confirmSold` — only on confirmed capture (`activate`/`deactivate` around steps 7–9 only) | `reservationId`. |
| 8 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, `ALLOCATED -> SOLD` | `reservationId`. |
| 9 | Inventory → Workflow | `sold` | `reservationId`. |
| 10 | Workflow → Ticketing | `issueTickets` (`activate`/`deactivate` around steps 10–12 only) | `ticketIssuanceId`. |
| 11 | — (`Note` over Ticketing) | Commit boundary (b): ONE local Ticketing transaction, idempotent by `ticketIssuanceId` | `ticketIssuanceId`. |
| 12 | Ticketing → Workflow | `issued` | `ticketIssuanceId`. |
| 13 | Workflow → Booking | `CONFIRMED` — only after `SOLD` and issuance (§3.5.3 steps 8–9, §5.5) | `bookingId`. |

Block A draws exactly 9 messages and 5 `Note`s: exactly
one capture operation (one `captureOperationId`, two
hops — steps 1–2 — plus the inquiry at step 4 reusing
the same ID). `CONFIRMED` (step 13) comes after `sold`
(step 9) and `issued` (step 12). No `release`, `void`,
`refund`, `authorize`, `allocate`, `Sweeper`, `EXPIRED`
or `HELD` appears; there is no `Payment -> Inventory`
or `PSP -> Workflow` message and no `Dispatcher` /
`Relay` / `Client` / `API` participant.

### Block B — definitive refusal, compensation by release

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 0 | — (`Note` over Inventory) | Precondition: `ALLOCATED` confirmed, capture `SENT` with response lost, operation `UNKNOWN` | `reservationId`, `captureOperationId`. |
| 1 | Workflow → Payment | `capture` | `captureOperationId`. |
| 2 | Payment → PSP | `capture` — response lost | `captureOperationId`. |
| 3 | — (`Note` over Payment) | Payment marks the operation `UNKNOWN` / `PENDING_RECONCILIATION` (not failure); resource stays `ALLOCATED` | `captureOperationId`. |
| 4 | Payment → PSP | `getOperationStatus` — drawn result path (§4.4.2 step 3, §3.6.1) | `captureOperationId`. |
| 5 | PSP → Payment | `FAILED` — definitive refusal, trustworthy (not a timeout) | `captureOperationId`. |
| 6 | — (`Note` over Payment) | Definitive refusal established; compensation only now — no release on assumption earlier | `captureOperationId`. |
| 7 | Workflow → Inventory | `release` — guard: `reservationId` match + reliably established capture failure (§3.4.3); first `release` in this block | `reservationId`. |
| 8 | — (`Note` over Inventory) | Commit boundary (a): ONE local Inventory transaction, `ALLOCATED -> AVAILABLE` | `reservationId`. |
| 9 | Inventory → Workflow | `released` | `reservationId`. |

Block B draws exactly 6 messages and 4 `Note`s: exactly
one capture operation (one `captureOperationId`, two
hops — steps 1–2 — plus the inquiry at step 4 reusing
the same ID). The only `release` is step 7, after the
definitive refusal at step 5; there is no `release`
before step 7. Block B draws no `void`, no `refund`,
no `authorize`, no `allocate`, no `confirmSold`, no
`issueTickets`, no `CONFIRMED`, no `SOLD`, no
`Sweeper`, no `EXPIRED` and no `HELD`; there are no
`Booking` or `Ticketing` participants and no
`Payment -> Inventory` or `PSP -> Workflow` message.
The block ends at the committed `ALLOCATED -> AVAILABLE`
release; any `void` ordering or Booking terminal state
after compensation is deferred — see
[Unresolved / deferred](#unresolved--deferred).

Reconciliation (§3.12) repeats the check for an unknown
operation and flags `ALLOCATED` held longer than allowed;
the §3.13 inquiry schedule is 10 s, 30 s, 1, 2 and
5 minutes, then every 15 minutes, a webhook ends the
wait, and a `capture` `UNKNOWN` raises an alert after
15 minutes and reaches the manual queue after 1 hour —
in all cases the resource stays `ALLOCATED`.

## Commit boundaries

Each boundary is a local transaction in the owning
module. No transaction spans any message. The `UNKNOWN`
marking and the inquiry result commit no Inventory
transition; Payment status writes (`UNKNOWN`, inquiry
result) are Payment-local records, not boundaries
spanning messages.

| Boundary | Block | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Inventory `confirmSold` transaction | A | Inventory | ONE local transaction: `ALLOCATED -> SOLD` on confirmed capture | `Note` over `Inventory` at Block A step 8. |
| (b) Ticketing issuance transaction | A | Ticketing | ONE local Ticketing transaction: issuance, idempotent by `ticketIssuanceId` | `Note` over `Ticketing` at Block A step 11. |
| (a) Inventory `release` transaction | B | Inventory | ONE local transaction: `ALLOCATED -> AVAILABLE` after a definitive (trustworthy) refusal only | `Note` over `Inventory` at Block B step 8. |

Block A draws exactly two commit boundaries; Block B
draws exactly one.

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.12, §4.4.2, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Inventory `confirmSold` transaction (Block A) | After the Inventory commit, before the `sold` reply reaches the Workflow (Block A step 9). | Temporal deterministic replay from history; a repeated `confirmSold` is guarded by `reservationId` match against an already-`SOLD` resource and changes nothing. | Exactly one `ALLOCATED → SOLD` transition, only on a trustworthy (inquiry/webhook) capture success. |
| (b) Ticketing issuance transaction (Block A) | After the Ticketing commit, before the `issued` reply reaches the Workflow (Block A step 12). | Temporal deterministic replay from history; a repeated `issueTickets` is idempotent by `ticketIssuanceId`. | At most one active ticket per unit; `CONFIRMED` only after `SOLD` and issuance. |
| (a) Inventory `release` transaction (Block B) | After the Inventory commit, before the `released` reply reaches the Workflow (Block B step 9). | Temporal deterministic replay from history; a repeated `release` is guarded by `reservationId` match against an already-released resource and changes nothing. | Exactly one `ALLOCATED → AVAILABLE` transition, only after a definitive (trustworthy) refusal; while the outcome is `UNKNOWN` the resource stays `ALLOCATED` and reconciliation (§3.12) repeats the check. |
## Invariants preserved

- Unknown outcome is not failure: a lost response after
  `capture` is sent marks the operation `UNKNOWN` /
  `PENDING_RECONCILIATION`, and Payment establishes the
  result by `getOperationStatus` (§4.4.2, §3.6.1,
  coding-rules §1–§2).
- The resource stays `ALLOCATED` while capture is
  `UNKNOWN` and is never released on assumption
  (§4.4.2, §5.5, §3.12); automatic release on an
  unknown financial result is forbidden.
- `ALLOCATED` cannot expire automatically (§3.4.3);
  `ALLOCATED -> AVAILABLE` only after a reliably
  established capture failure.
- `SOLD` only on confirmed capture (§3.5.3 step 8).
- `CONFIRMED` only after `SOLD` + issuance (§3.5.3
  steps 8–9, §5.5).
- Retry and inquiry reuse the same `captureOperationId`
  (§3.6.1, §3.5.5); a second capture with a new ID is
  never created because of a transport timeout.
- Each boundary is a local transaction in the owning
  module; no transaction spans a message
  (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The
following are cited only; their owners and closing
gates are in `docs/architecture/risks.md`. No register
entry is mapped for 1.5-08 in `tools/risks_task_map.json`
(unmapped).

- `OPEN — R-02` — Inventory released while a capture
  outcome is unknown, or a late authorize recreating an
  expired hold. Cited, not decided: this diagram shows
  the specified handling (stay `ALLOCATED` until a
  trustworthy result), not the workflow implementation
  evidence R-02 still requires.
- `OPEN — OQ-05` — real PSP: authorize/capture, 3-D
  Secure, idempotency, status inquiry, webhook signing,
  refund and settlement files. Cited, not decided:
  `getOperationStatus` and the inquiry schedule here
  are the emulator-level contract from
  §3.6.1/§4.4.2/§3.13 only.
- `OPEN — OQ-12` — terminal state after completed
  compensation (`CANCELLED` vs `FAILED`, and under
  which conditions). Cited, not decided: Block B ends
  at the committed `ALLOCATED -> AVAILABLE` release and
  draws no Booking terminal state and no `void`
  ordering.
- Fenced to sibling tasks, not drawn here: unknown
  authorize (1.5-07), 3-D Secure / challenge after
  expiry (1.5-09, 1.5-10), cancel/capture race
  (1.5-11). Crash recovery at each commit boundary: see
  [Recovery paths](#recovery-paths).
- Beyond those fences, **none deferred**: no new
  deferral is introduced by this diagram.

## Verification

Verification was run in the `wt/1.5-08` worktree for
this task (1.5-08, new file only). The exact commands
and observed results are recorded below after the run.

1. Structural check plus Kroki render (scratch script,
   not committed), POSTing both fenced `mermaid` blocks
   to `https://kroki.io/mermaid/svg` with a browser
   `User-Agent`:

   ```bash
   python3 <scratch>/verify_1508.py docs/diagrams/unknown-capture.md
   ```

   Observed: `mermaid blocks: 2`; both blocks start with
   the exact init directive `%%{init: {"fontSize": 18}}%%`,
   second line `sequenceDiagram`. Block A `declared:
   ['Workflow', 'Payment', 'PSP', 'Inventory', 'Ticketing',
   'Booking']`, `used: ['Booking', 'Inventory', 'PSP',
   'Payment', 'Ticketing', 'Workflow']` — declared == used.
   Block B `declared: ['Workflow', 'Payment', 'PSP',
   'Inventory']`, `used: ['Inventory', 'PSP', 'Payment',
   'Workflow']` — declared == used. Block A messages in
   order: `Workflow->>Payment: capture (captureOperationId)`,
   `Payment->>PSP: capture (captureOperationId)`,
   `Payment->>PSP: getOperationStatus (captureOperationId)`,
   `PSP-->>Payment: SUCCEEDED (captureOperationId)`,
   `Workflow->>Inventory: confirmSold (reservationId)`,
   `Inventory-->>Workflow: sold (reservationId)`,
   `Workflow->>Ticketing: issueTickets (ticketIssuanceId)`,
   `Ticketing-->>Workflow: issued (ticketIssuanceId)`,
   `Workflow->>Booking: CONFIRMED (bookingId)` — 9
   messages / 5 Notes, one `captureOperationId`, forbidden
   set absent, `CONFIRMED` after `sold` and `issued`.
   Block B messages in order: `Workflow->>Payment: capture
   (captureOperationId)`, `Payment->>PSP: capture
   (captureOperationId)`, `Payment->>PSP:
   getOperationStatus (captureOperationId)`,
   `PSP-->>Payment: FAILED (captureOperationId)`,
   `Workflow->>Inventory: release (reservationId)`,
   `Inventory-->>Workflow: released (reservationId)` — 6
   messages / 4 Notes, one `captureOperationId`, forbidden
   set absent, `release` only at message index 4 (step 7).
   Block A `activate`/`deactivate` placement OK. `note
   lengths: [81, 71, 89, 72, 85]` (Block A) and `[81, 71,
   88, 77]` (Block B), all `<= 140`. Kroki: `Kroki block
   1: HTTP 200, bytes=33040, has <svg: True`; `Kroki block
   2: HTTP 200, bytes=28829, has <svg: True`; `KROKI:
   PASS`; `RESULT: PASS`; exit `0`. (Initial probe runs
   failed on probe-side issues only: the `allocate` check
   false-positive on `ALLOCATED` and the `CONFIRMED`
   check false-positive on lowercase `confirmed` in a
   `Note`, both tightened to word-boundary / case-sensitive
   checks; and Kroki returned HTTP 400 until semicolons
   were removed from `Note` texts, which Mermaid's parser
   treats as statement terminators. The final run above
   is the PASS after those fixes.)

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

No other tests were run: there is no Payment/Inventory/
Ticketing/Booking code in this task (diagram only,
block 1.5), so unit/integration/ArchUnit suites are
not applicable and none is claimed as passed.
