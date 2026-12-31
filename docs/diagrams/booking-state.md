# Booking State Diagram — Ticket & Event Platform

> Status: design-phase artifact for sprint plan block **1.4**
> (tasks **1.4-01** diagram, **1.4-02** transition table, and
> **1.4-03** concurrent-transition table). The diagram, the
> [transition table](#transition-table), and the
> [concurrent-transition table](#concurrent-transition-table) below
> are derived from the narrative of Technical Specification v2.14.
> No Booking state machine has been implemented yet; this file is
> not evidence of implementation. The tables are the block-1.4
> working tables; the canonical transition table remains ADR-010
> (sprint plan block 4.8). Where the narrative leaves a guard or a
> terminal choice open, that is recorded explicitly in the tables
> (marked `OPEN — OQ-11/OQ-12, ADR-010`) and in
> [Unresolved / deferred to ADR-010](#unresolved--deferred-to-adr-010)
> instead of being invented here.

## Purpose

Show the 11 public Booking statuses from specification §5.1 and the
transitions between them, so that every status is reachable from the
initial state and the domain state machine is unambiguous for
implementation. Workflow-internal steps are deliberately **not**
Booking states (see [Non-states](#non-states-workflow-internal-steps)).

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on block 1.2),
  task 1.4-01: diagram with all 11 statuses, all reachable; task
  1.4-02: transition table (from, command/event, guard, to, side
  effects), terminal statuses without outgoing regressions; task
  1.4-03: concurrent-transition table (pay, cancel, expiry,
  confirm), winner named for every pair.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.4.4 (hold TTL, expiry
  only after a confirmed Inventory release), §3.5.1 (durable
  creation, `reservationId` saved before Inventory,
  `workflow_command_outbox`), §3.5.2 (purchase API), §3.5.3
  (payment, `REQUIRES_ACTION` / 3-D Secure deadline), §3.5.4
  (cancel arbitration, `CONFIRMED → CANCEL_REQUESTED → CANCELLED`
  only after a successful refund), §3.12 (reconciliation),
  §3.13 (unknown-result thresholds), §4.2–§4.5 (purchase,
  unknown authorize/capture, cancellation and refund), §5.1
  (the 11 public statuses; terminal statuses do not regress on
  duplicate commands/webhooks), §5.2 (Payment `UNKNOWN` /
  `RECONCILIATION_REQUIRED`), §5.5 (invariants).
- `docs/architecture/coding-rules.md` — §1–§2 (no overselling,
  `CONFIRMED` only after confirmed capture + Inventory `SOLD` +
  issuance, unknown outcome is not failure, no release on
  assumption).
- `docs/architecture/glossary.md` — Booking, Unknown outcome,
  Compensation unit, Reconciliation case.

## Diagram

One `stateDiagram-v2` with exactly the 11 public statuses. Terminal
states are labelled `(terminal)` in the diagram and have no outgoing
transitions. `CONFIRMED` is **not** terminal: it can move to
`CANCEL_REQUESTED` for a post-confirmation refund (§3.5.4, §4.5).

```mermaid
stateDiagram-v2
    state "HOLD_PENDING" as HOLD_PENDING
    state "HELD" as HELD
    state "PAYMENT_PENDING" as PAYMENT_PENDING
    state "REQUIRES_ACTION" as REQUIRES_ACTION
    state "CONFIRMED" as CONFIRMED
    state "CANCEL_REQUESTED" as CANCEL_REQUESTED
    state "CANCELLED (terminal)" as CANCELLED
    state "EXPIRED (terminal)" as EXPIRED
    state "FAILED (terminal)" as FAILED
    state "COMPENSATION_PENDING" as COMPENSATION_PENDING
    state "RECONCILIATION_REQUIRED" as RECONCILIATION_REQUIRED

    [*] --> HOLD_PENDING : POST /bookings durable create + START

    HOLD_PENDING --> HELD : Inventory hold confirmed
    HOLD_PENDING --> CANCELLED : RESERVATION_CANCELLED release won before hold
    HOLD_PENDING --> CANCEL_REQUESTED : cancel command accepted
    HOLD_PENDING --> FAILED : definitive hold or fraud refusal
    HOLD_PENDING --> RECONCILIATION_REQUIRED : unknown Inventory hold result

    HELD --> PAYMENT_PENDING : pay PAY_REQUESTED with TTL minimum met
    HELD --> CANCEL_REQUESTED : cancel before authorize
    HELD --> EXPIRED : hold expiry with confirmed Inventory release

    PAYMENT_PENDING --> REQUIRES_ACTION : PSP requires 3-D Secure
    PAYMENT_PENDING --> CONFIRMED : confirmed capture + SOLD + issuance complete
    PAYMENT_PENDING --> CANCEL_REQUESTED : cancel after capture sent or CAPTURE_UNKNOWN
    PAYMENT_PENDING --> FAILED : trustworthy authorize or capture decline
    PAYMENT_PENDING --> RECONCILIATION_REQUIRED : authorize or capture UNKNOWN
    PAYMENT_PENDING --> COMPENSATION_PENDING : trustworthy capture failure needs compensation

    REQUIRES_ACTION --> PAYMENT_PENDING : challenge resolved by verified webhook or status inquiry
    REQUIRES_ACTION --> EXPIRED : action deadline with confirmed Inventory release
    REQUIRES_ACTION --> CANCEL_REQUESTED : cancel while awaiting action
    REQUIRES_ACTION --> RECONCILIATION_REQUIRED : no trustworthy result after deadline

    CONFIRMED --> CANCEL_REQUESTED : cancel after CONFIRMED via START_REFUND

    CANCEL_REQUESTED --> CANCELLED : cancellation completed after trustworthy result
    CANCEL_REQUESTED --> COMPENSATION_PENDING : void refund or release compensation in progress
    CANCEL_REQUESTED --> RECONCILIATION_REQUIRED : capture void or refund UNKNOWN

    COMPENSATION_PENDING --> CANCELLED : compensation completed
    COMPENSATION_PENDING --> FAILED : compensation completed with trustworthy failure
    COMPENSATION_PENDING --> RECONCILIATION_REQUIRED : void or refund UNKNOWN

    RECONCILIATION_REQUIRED --> PAYMENT_PENDING : trustworthy result resumes payment
    RECONCILIATION_REQUIRED --> EXPIRED : hold expiry with confirmed Inventory release
    RECONCILIATION_REQUIRED --> CANCEL_REQUESTED : cancellation decision on trustworthy result
    RECONCILIATION_REQUIRED --> COMPENSATION_PENDING : trustworthy failure starts compensation
```

## Non-states: workflow-internal steps

`FRAUD_CHECK_PENDING`, `CAPTURE_PENDING`, `TICKET_ISSUANCE_PENDING`
and similar detailed steps are **not** public Booking statuses
(§5.1). They live in workflow/status history and operation records.
In particular, the internal authorize → Inventory `HELD → ALLOCATED`
→ capture → Inventory `ALLOCATED → SOLD` → issuance sequence inside
`PAYMENT_PENDING` (§3.5.3, §4.2) is collapsed into the single
`PAYMENT_PENDING → CONFIRMED` edge; `CONFIRMED` is entered only
after confirmed capture, Inventory `SOLD`, and successful issuance
for every order unit (§3.5.3, §5.5).

## Transition basis

Transitions are drawn only from the spec narrative, grouped by
source section:

- **Creation and hold — §3.5.1, §3.5.2, §4.2.** `POST /bookings`
  durably creates the Booking in `HOLD_PENDING`, saves the stable
  `reservationId` before the first Inventory call, and records the
  `START` command in `workflow_command_outbox`. Confirmed hold
  gives `HELD`. A `RESERVATION_CANCELLED` result (release won
  before hold) goes straight to `CANCELLED` with no `hold` retry.
  `pay` is accepted only from `HELD` with the minimum remaining
  TTL (§3.5.3), recorded as `PAY_REQUESTED`.
- **Payment and 3-D Secure — §3.5.3, §3.6.2, §5.2.** PSP
  3-D Secure/SCA moves `PAYMENT_PENDING → REQUIRES_ACTION`. Only a
  verified webhook or server-to-server status inquiry — never a
  browser return — proves the result. The `REQUIRES_ACTION`
  deadline is the earlier of the challenge deadline and
  `hold_expires_at`; on deadline without a confirmed result the
  hold is released by Inventory and, after confirmed release,
  Booking moves to `EXPIRED`, with the `VOID` intent preserved for
  a late successful authorize.
- **Cancel arbitration — §3.5.4, §4.5.** Cancel before authorize
  releases the hold through Inventory. During an unknown authorize
  cancel does not release on assumption; a late successful
  authorize receives `VOID`. After capture is sent or
  `CAPTURE_UNKNOWN`, cancel becomes `CANCEL_REQUESTED` and the
  resource stays `ALLOCATED`. After `CONFIRMED`, cancel goes
  through `RefundWorkflow` (`START_REFUND`) as
  `CONFIRMED → CANCEL_REQUESTED → CANCELLED`; `CANCELLED` is
  entered only after a successful refund. There is no separate
  Booking refund status — refund facts live in Payment and
  Ticketing.
- **Expiry — §3.4.4, §3.5.1.** `EXPIRED` is entered only after a
  confirmed Inventory release; the passage of `hold_expires_at`
  alone changes nothing. A release with a `reservationId` makes a
  new hold with the same ID impossible, and a late successful
  authorize after release is voided, never re-held.
- **Unknown outcomes — §3.5, §4.4, §5.2, §3.12, §3.13.** A
  timeout, reset, crash, or lost response after an operation may
  have been sent is `UNKNOWN`, not failure. Unknown authorize or
  capture moves Booking to `RECONCILIATION_REQUIRED`; Inventory
  stays `ALLOCATED` for an unknown capture and is never released
  on assumption. Reconciliation resolves only on a trustworthy
  result, then the booking resumes, expires, cancels, or starts
  compensation.
- **Compensation — §3.5.4, §4.4.2, §4.5, §3.13.** A trustworthy
  failure (e.g. a confirmed capture refusal) starts compensation —
  void/release, and for confirmed orders ticket cancellation
  before refund — shown as `COMPENSATION_PENDING`. Compensation
  itself may become `UNKNOWN` (`void`/`refund`), which routes back
  to `RECONCILIATION_REQUIRED`.
- **Terminal non-regression — §5.1.** `CANCELLED`, `EXPIRED`, and
  `FAILED` have no outgoing transitions: duplicate commands and
  webhooks do not regress a terminal status.

## Transition table

One row per state-to-state edge of the diagram above — 29 rows,
no omissions and no invented edges. The initial edge
`[*] --> HOLD_PENDING` (durable `POST /bookings` creation, §3.5.1)
is the entry trigger, not a state-to-state transition, and is
covered by the [Status table](#status-table) instead. Terminal
statuses `CANCELLED`, `EXPIRED`, and `FAILED` have **no outgoing
rows**: duplicate commands and webhooks do not regress a terminal
status (§5.1). `CONFIRMED` is not terminal — it has exactly one
outgoing row, to `CANCEL_REQUESTED`. Rows marked
`OPEN — OQ-11/OQ-12, ADR-010` keep the guard or terminal choice
explicitly undecided (see
[Unresolved / deferred to ADR-010](#unresolved--deferred-to-adr-010)).
The winner of a race between concurrent commands (pay / cancel /
expiry / confirmation) is decided in the
[Concurrent-transition table](#concurrent-transition-table) below
(task 1.4-03), reusing the states and guards of this table.

| From | Command / event | Guard | To | Side effects |
|---|---|---|---|---|
| `HOLD_PENDING` | Inventory hold confirmed | Inventory confirms the hold for the `reservationId` saved before the first Inventory call (§3.5.1) | `HELD` | Fix `HELD` and the price snapshot (§3.5.1, §4.2) |
| `HOLD_PENDING` | `RESERVATION_CANCELLED` — release won before hold | Inventory release for the same `reservationId` completed before the hold (§3.5.1) | `CANCELLED` | No `hold` retry; `booking_item_units` marked cancelled (§3.5.1) |
| `HOLD_PENDING` | Cancel command accepted | `POST /bookings/{id}/cancel` accepted: owner check, `Idempotency-Key`, aggregate version (§3.5.2, §3.5.4) | `CANCEL_REQUESTED` | Record `CANCEL_REQUESTED` in `workflow_command_outbox` in the same transaction (§3.5.1); release only via a safe Inventory command (§3.5.4) |
| `HOLD_PENDING` | Definitive hold or fraud refusal | OPEN — OQ-11, ADR-010: which definitive hold/fraud refusals terminate as `FAILED` versus retry/reconcile by `reservationId`, and the retry bound, are undecided (§3.5.1, §5.1) | `FAILED` | OPEN — OQ-11: no side effects specified beyond the terminal outcome; do not invent a retry/reconcile boundary here |
| `HOLD_PENDING` | Unknown Inventory hold result | Timeout, reset, crash, or lost response after the hold request may have been sent — unknown outcome, not failure (§3.5.1, §4.4) | `RECONCILIATION_REQUIRED` | Retry / status inquiry by the same `reservationId`; no release on assumption (§3.5.1); reconciliation case (§3.12) |
| `HELD` | `pay` / `PAY_REQUESTED` | Booking is `HELD` and remaining TTL is at least the configured minimum (5 minutes, §3.13) (§3.5.3) | `PAYMENT_PENDING` | Record the intent and `PAY_REQUESTED` in `workflow_command_outbox` in the same transaction; a repeated signal creates no second payment (§3.5.3) |
| `HELD` | Cancel before authorize | Cancel accepted before authorize is sent (§3.5.4, §4.5) | `CANCEL_REQUESTED` | Inventory releases the hold; the repeated cancel command is safe (§3.5.4, §4.5) |
| `HELD` | Hold expiry with confirmed Inventory release | `hold_expires_at` passed **and** Inventory release committed (resource still `HELD`, `reservationId` match, database time, §3.4.4) | `EXPIRED` | Passage of `hold_expires_at` alone changes nothing (§3.4.4, §5.5); a later successful authorize is voided (`VOID`), never re-held (§3.4.4, §3.5.3) |
| `PAYMENT_PENDING` | PSP requires 3-D Secure | PSP requires 3-D Secure/SCA during authorize (§3.5.3, §3.6.2) | `REQUIRES_ACTION` | Client receives only `actionUrl` / redirect metadata, no PSP secrets; wait for a verified webhook or server-to-server status inquiry — a browser return is not proof (§3.5.3) |
| `PAYMENT_PENDING` | Confirmed capture + SOLD + issuance complete | Confirmed capture, Inventory `ALLOCATED → SOLD`, and issuance for every order unit; conditional transition only when no cancel intent is recorded (§3.5.3, §3.5.4, §5.5) | `CONFIRMED` | Inventory `HELD → ALLOCATED → SOLD` sequence (§3.5.3, §4.2); issuance idempotent by stable IDs; a temporary Ticketing failure retries issuance without cancelling the successful capture (§3.5.3) |
| `PAYMENT_PENDING` | Cancel after capture sent or `CAPTURE_UNKNOWN` | Cancel accepted while capture is sent or unknown (§3.5.4, §4.5) | `CANCEL_REQUESTED` | Resource stays `ALLOCATED`; no release until a trustworthy capture result (§3.5.4, §4.5, §5.5) |
| `PAYMENT_PENDING` | Trustworthy authorize or capture decline | Decline is trustworthy (verified webhook or status inquiry), not `UNKNOWN`; declines requiring void/release use `COMPENSATION_PENDING` instead (§4.4.1, §4.4.2) | `FAILED` | Terminal; record the decline; no release on assumption — release only via a safe Inventory command after a trustworthy result (§4.4.1, §4.4.2) |
| `PAYMENT_PENDING` | Authorize or capture `UNKNOWN` | Timeout, reset, crash, or lost response after the operation may have been sent — unknown outcome, not failure (§3.5, §4.4, §5.2) | `RECONCILIATION_REQUIRED` | Inventory stays `ALLOCATED` for an unknown capture; status inquiry / verified webhook; reconciliation case (§4.4.2, §3.12) |
| `PAYMENT_PENDING` | Trustworthy capture failure needs compensation | Capture definitively failed and void/release compensation is required (§3.5.4, §4.4.2) | `COMPENSATION_PENDING` | Void/release in an admissible order; release only after a trustworthy result (§3.5.4, §4.5) |
| `REQUIRES_ACTION` | Challenge resolved by verified webhook or status inquiry | Verified webhook or server-to-server status inquiry resolves the challenge and the hold is still valid (never a browser return, §3.5.3) | `PAYMENT_PENDING` | Resume the authorize → `ALLOCATED` → capture → `SOLD` → issuance sequence (§3.5.3) |
| `REQUIRES_ACTION` | Action deadline with confirmed Inventory release | Deadline reached (earlier of the challenge deadline and `hold_expires_at`) without a confirmed result, and Inventory release committed (§3.5.3, §3.4.4) | `EXPIRED` | Preserve the `VOID` intent for a late successful authorize; the expired hold is not recreated (§3.5.3, §4.4.1) |
| `REQUIRES_ACTION` | Cancel while awaiting action | Cancel accepted while the action is pending (§3.5.4, §4.5) | `CANCEL_REQUESTED` | No release on assumption while authorize is unknown; a late successful authorize receives `VOID` (§3.5.4, §4.5) |
| `REQUIRES_ACTION` | No trustworthy result after deadline | Deadline passed with no verified webhook or status-inquiry result (§3.5.3) | `RECONCILIATION_REQUIRED` | Payment stays `UNKNOWN`; preserve the `VOID` intent; reconciliation case (§3.5.3, §3.12) |
| `CONFIRMED` | Cancel after `CONFIRMED` via `START_REFUND` | Cancel accepted after `CONFIRMED`; automatic refund is blocked if any ticket is `USED` without a separate approved policy (§3.5.4, §4.5) | `CANCEL_REQUESTED` | Record `START_REFUND` in `workflow_command_outbox` (`RefundWorkflow`, `REJECT_DUPLICATE`); `CANCEL_REQUESTED` is fixed at command acceptance; no separate Booking refund status (§3.5.4, §4.5) |
| `CANCEL_REQUESTED` | Cancellation completed after trustworthy result | Cancellation completed on a trustworthy result (release, void, or successful refund) (§3.5.4, §4.5) | `CANCELLED` | After a successful refund, tickets become `REFUNDED` and Inventory availability follows the refund rules (§4.5); `booking_item_units` deactivated (§4.3) |
| `CANCEL_REQUESTED` | Void, refund, or release compensation in progress | Trustworthy result shows compensation is required (§3.5.4, §4.4.2) | `COMPENSATION_PENDING` | If tickets exist, Ticketing atomically cancels all `ISSUED` tickets before the refund is sent (§4.5); release only after a trustworthy void result (§3.5.4) |
| `CANCEL_REQUESTED` | Capture, void, or refund `UNKNOWN` | Timeout, reset, crash, or lost response after the operation may have been sent (§3.5, §4.4) | `RECONCILIATION_REQUIRED` | Resource stays `ALLOCATED` while capture is unknown; no release on assumption (§4.5, §5.5); reconciliation case (§3.12) |
| `COMPENSATION_PENDING` | Compensation completed | Compensation finished; the terminal choice is OPEN — OQ-12, ADR-010: `CANCELLED` versus `FAILED` and the conditions are undecided (§3.5.4, §4.5, §5.1) | `CANCELLED` | OPEN — OQ-12: effects depend on the compensation type (void/release/refund); no terminal choice is invented here |
| `COMPENSATION_PENDING` | Compensation completed with trustworthy failure | Compensation finished with a trustworthy failure; the terminal choice is OPEN — OQ-12, ADR-010 (§3.5.4, §4.5, §5.1) | `FAILED` | OPEN — OQ-12: effects depend on the compensation type; no terminal choice is invented here |
| `COMPENSATION_PENDING` | Void or refund `UNKNOWN` | Timeout, reset, crash, or lost response after void/refund may have been sent (§3.5, §4.4, §3.13) | `RECONCILIATION_REQUIRED` | No release on assumption; an unfinished refund keeps the ticket cancelled and the resource unavailable until the case resolves (§3.13, §3.12) |
| `RECONCILIATION_REQUIRED` | Trustworthy result resumes payment | Trustworthy result arrives and the hold is still valid (§4.4.1, §3.5.3) | `PAYMENT_PENDING` | Continue authorize/capture/allocate as in §3.5.3; if the hold has expired, use the `EXPIRED` row instead (§4.4.1) |
| `RECONCILIATION_REQUIRED` | Hold expiry with confirmed Inventory release | `hold_expires_at` passed and Inventory release committed (§3.4.4, §4.4.1) | `EXPIRED` | Preserve the `VOID` intent for a late successful authorize (§4.4.1) |
| `RECONCILIATION_REQUIRED` | Cancellation decision on trustworthy result | Trustworthy result arrives and the cancellation decision is taken (§3.5.4, §4.5) | `CANCEL_REQUESTED` | Release/void only after the trustworthy result; no release on assumption (§3.5.4, §4.5) |
| `RECONCILIATION_REQUIRED` | Trustworthy failure starts compensation | Trustworthy failure confirmed (§4.4.2, §3.5.4) | `COMPENSATION_PENDING` | Void/release/refund compensation in an admissible order; tickets are cancelled before refund if issued (§4.5) |

## Concurrent-transition table

All 6 unordered pairs among the four competing transitions — `pay`,
`cancel`, `expiry`, and `confirm` — with the winner named for each
pair. The four transitions, as used in the
[Transition table](#transition-table) above:

- **pay** — `HELD → PAYMENT_PENDING` (`PAY_REQUESTED`, minimum
  remaining TTL, §3.5.3).
- **cancel** — `→ CANCEL_REQUESTED` before authorize, after capture
  sent / `CAPTURE_UNKNOWN`, or after `CONFIRMED` via `START_REFUND`
  (§3.5.4, §4.5).
- **expiry** — `→ EXPIRED` only after a confirmed Inventory release;
  the passage of `hold_expires_at` alone changes nothing (§3.4.4).
- **confirm** — `PAYMENT_PENDING → CONFIRMED` only on confirmed
  capture, Inventory `SOLD`, and issuance for every order unit,
  conditionally when no cancel intent is recorded (§3.5.3, §3.5.4,
  §5.5).

A pair only competes while both transitions are applicable from the
current Booking state (for example, `confirm` only from
`PAYMENT_PENDING`, `expiry` only from `HELD`, `REQUIRES_ACTION`, or
`RECONCILIATION_REQUIRED`). "Winner" means the first durable /
conditional transition committed — by aggregate version for
`pay`/`cancel` commands (§3.5.4, §4.5) and by the conditional
Inventory transition for `expiry` vs `allocate` (§3.4.4). Arrival
time or wall-clock order alone does not decide a pair; where the
outcome depends on which transition commits first, both branches
are stated and the tie-break is the commit order named in the row.
No row invents a fixed priority the specification does not give.

| Pair | Winner | Resulting Booking state | Losing transition outcome | Governing rule |
|---|---|---|---|---|
| `pay` vs `cancel` | First durable intent committed, serialized by aggregate version (optimistic locking / conditional transitions) | `cancel` first → `CANCEL_REQUESTED` (then `CANCELLED` after a trustworthy result / compensation); `pay` first → `PAYMENT_PENDING`, and `cancel` is then applied by the stage rules of §3.5.4 | `pay` losing → rejected: no `PAY_REQUESTED`, no second payment. `cancel` losing (after `pay` committed) → not rejected outright: before authorize → `CANCEL_REQUESTED`; after capture sent or `CAPTURE_UNKNOWN` → `CANCEL_REQUESTED` with the resource kept `ALLOCATED`; after `CONFIRMED` → `START_REFUND` | §3.5.4, §4.5 |
| `pay` vs `expiry` | First committed transition: `pay` acceptance from `HELD` with minimum TTL, or the conditional Inventory release commit. The timestamp alone decides nothing | `pay` first → `PAYMENT_PENDING` (expiry is no longer a direct transition; the `HELD → ALLOCATED` vs release race then decides, §3.4.4); release first → `EXPIRED` (terminal) | `pay` losing → rejected, no hold and no payment; a later successful authorize is voided (`VOID`), never re-held. `expiry` losing → deferred/superseded by the accepted `pay`; if authorize then becomes `UNKNOWN`, expiry still applies after a confirmed release (`EXPIRED`, `VOID` intent preserved, §4.4.1) | §3.4.4, §3.5.3, §4.4.1 |
| `pay` vs `confirm` | `confirm` — it is downstream of `pay`, not a competitor: `pay` must be accepted first, and `confirm` wins as the outcome only after confirmed capture, Inventory `SOLD`, and issuance for every order unit | `CONFIRMED` (conditions met); a duplicate or late `pay` does not change the state | Repeated `pay` → idempotent no-op, no second payment (§3.5.3). `confirm` without `pay` / confirmed capture → not taken; the booking stays in its current state (e.g. `PAYMENT_PENDING` / `REQUIRES_ACTION`) | §3.5.3, §5.5 |
| `cancel` vs `confirm` | A recorded cancel intent beats `confirm`; a committed `CONFIRMED` beats `cancel` only as a direct transition (cancel is rerouted to refund). Tie-break: the `CONFIRMED` transition is conditional on no cancel intent being recorded | Cancel intent first → `CANCEL_REQUESTED` (never `CONFIRMED`); on a trustworthy capture success, `ALLOCATED → SOLD` is fixed first, then refund (§4.5); while issuance is in progress, the issuance result is resolved first, then refund/void and ticket cancellation (§3.5.4). `CONFIRMED` first → `CONFIRMED`, then `CANCEL_REQUESTED` via `START_REFUND`, and `CANCELLED` only after a successful refund (§3.5.4, §4.5) | `confirm` losing → not entered; capture and issuance are not rolled back, the refund/compensation path applies instead. `cancel` losing → no direct transition; `START_REFUND` path (`CONFIRMED → CANCEL_REQUESTED → CANCELLED`) | §3.5.4, §4.5 |
| `cancel` vs `expiry` | First committed transition out of `HELD`: cancel intent / cancel release, or the conditional expiry release commit. The specification gives no fixed priority independent of commit order | `cancel` first → `CANCEL_REQUESTED` (release by cancel, then `CANCELLED` / compensation per the trustworthy result); expiry release first → `EXPIRED` (terminal) | `cancel` losing → rejected; terminal `EXPIRED` does not regress (§5.1). `expiry` losing → the release that commits is cancel's release, not expiry's. During an unknown authorize, `cancel` does not release on assumption; expiry after a confirmed release → `EXPIRED` with the `VOID` intent preserved (§4.4.1) | §3.4.4, §3.5.4, §4.4.1, §5.1 |
| `confirm` vs `expiry` | First committed conditional Inventory transition — `HELD → ALLOCATED` vs release — and `confirm` additionally requires capture, `SOLD`, and issuance. The expiry/allocate race is won by exactly one transition | `allocate` + capture + `SOLD` + issuance first → `CONFIRMED`; expiry is then impossible (resource `SOLD`; only the refund path applies). Release first → `EXPIRED` (terminal), late authorize voided, hold never recreated | `confirm` losing → not entered; `VOID` intent preserved for a late successful authorize (§3.5.3). `expiry` losing → no `EXPIRED` from `CONFIRMED` (only `CANCEL_REQUESTED` via refund). In `REQUIRES_ACTION`: deadline without a confirmed result → `EXPIRED` after a confirmed release; a resolved challenge with the hold still valid → `PAYMENT_PENDING`, so `confirm` remains possible | §3.4.4, §3.5.3, §4.4.1, §5.5 |

## Status table

| State | Entry trigger | Terminal? |
|---|---|---|
| `HOLD_PENDING` | Durable `POST /bookings` creation with `reservationId` and `START` command saved (§3.5.1) | No |
| `HELD` | Inventory hold confirmed and price snapshot fixed (§3.5.1) | No |
| `PAYMENT_PENDING` | `pay` / `PAY_REQUESTED` accepted from `HELD` with minimum TTL (§3.5.3), or payment resumed after `REQUIRES_ACTION` / reconciliation | No |
| `REQUIRES_ACTION` | PSP requires 3-D Secure/SCA (§3.5.3, §3.6.2) | No |
| `CONFIRMED` | Confirmed capture + Inventory `SOLD` + issuance for every order unit (§3.5.3, §5.5) | No — cancel leads to `CANCEL_REQUESTED` (§3.5.4) |
| `CANCEL_REQUESTED` | Cancel command accepted before `CONFIRMED`, after capture sent / `CAPTURE_UNKNOWN`, or after `CONFIRMED` via `START_REFUND` (§3.5.4) | No |
| `CANCELLED` | `RESERVATION_CANCELLED` (release before hold), completed cancellation, or completed compensation (§3.5.1, §3.5.4) | **Yes** |
| `EXPIRED` | Hold expiry / `REQUIRES_ACTION` deadline with confirmed Inventory release (§3.4.4, §3.5.3) | **Yes** |
| `FAILED` | Trustworthy decline / definitive refusal, or completed compensation with a trustworthy failure | **Yes** |
| `COMPENSATION_PENDING` | Trustworthy failure or cancellation decision starts void/release/refund compensation (§3.5.4, §4.4.2) | No |
| `RECONCILIATION_REQUIRED` | Unknown authorize/capture/hold/void/refund result needing trustworthy resolution (§3.5, §4.4, §3.12) | No |

## Reachability verification

Reachability was verified programmatically over the parsed
`stateDiagram-v2` edges (breadth-first search from the initial
`[*] → HOLD_PENDING` edge), not by eye. The check asserted:

- exactly 11 distinct public states are declared and used;
- all 11 states are reachable from the initial state;
- `CANCELLED`, `EXPIRED`, and `FAILED` have no outgoing
  transitions;
- `CONFIRMED` is reachable and has exactly one outgoing edge
  (to `CANCEL_REQUESTED`);
- the workflow-internal steps `FRAUD_CHECK_PENDING`,
  `CAPTURE_PENDING`, and `TICKET_ISSUANCE_PENDING` do not appear
  as states or edges.

The exact command and observed result are recorded in
[Verification](#verification).

## Invariants preserved

- `CONFIRMED` only after confirmed capture, Inventory `SOLD`, and
  successful issuance for every order unit (§5.5).
- `reservationId` is saved before the first Inventory call and
  reused on every retry; a release wins over a late hold and no
  hold is recreated from `CANCELLED` (§3.5.1, §5.5).
- A late successful authorize after expiry/cancellation is voided
  (`VOID`); the expired hold is not recreated (§3.4.4, §3.5.3).
- Unknown outcomes are not failures; no release is made on
  assumption while capture is unknown (§3.5, §4.4, §5.5).
- Terminal statuses do not regress on duplicate commands or
  webhooks (§5.1).

## Unresolved / deferred to ADR-010

The transition table above records every diagram edge, but it does
not fix the following guards. They stay explicitly open in the
table (marked `OPEN — OQ-11/OQ-12, ADR-010`) and are deferred to
the canonical transition table in ADR-010 (block 4.8):

- The exact guard for `HOLD_PENDING → FAILED` (which definitive
  hold/fraud refusals end the booking versus retry/reconcile).
- Whether a completed compensation ends in `CANCELLED` or
  `FAILED`, and under which conditions.

The precedence when `pay`, `cancel`, expiry, and confirmation race
is addressed by the [Concurrent-transition table](#concurrent-transition-table)
(task 1.4-03): every pair names its winner by first committed
durable/conditional transition, with no fixed priority invented
where the specification gives none. That table is a block-1.4
working artifact; the canonical decision remains ADR-010 and
`docs/architecture/risks.md` OQ-13 stays `Open` until ADR-010 is
accepted.

No edge in the diagram depends on an ADR that does not yet exist;
the diagram shows only transitions supported by the §3.4.4 / §3.5 /
§4.4–§4.5 / §5.1 narrative above.

## Verification

Verification was run in the `wt/1.4-01` worktree:

1. Graph parse + BFS reachability (scratch script, not committed):

   ```bash
   python3 <scratch>/verify_booking_state.py docs/diagrams/booking-state.md
   ```

   Observed: `declared: [... 11 states ...]`, `edges (30)`,
   `reachable: [... all 11 ...]`, `CANCELLED: no outgoing edges OK`,
   `EXPIRED: no outgoing edges OK`, `FAILED: no outgoing edges OK`,
   workflow-internal steps absent from the diagram,
   `RESULT: PASS - exactly 11 states, all reachable, terminals have
   no outgoing`, exit `0`.

2. Kroki render (scratch script, not committed; POST with a browser
   User-Agent to `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/booking-state.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200, bytes=57916,
   has <svg: True`, `RESULT: PASS - all mermaid blocks rendered via
   Kroki`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit `0`.

Transition-table verification (task 1.4-02, run in the
`wt/1.4-02` worktree):

4. Diagram-edge ↔ table-row equality (scratch script, not
   committed): parse the `stateDiagram-v2` edges and the
   `## Transition table` rows and assert the row `(From, To)`
   pairs equal the state-to-state edge set exactly (same count,
   no duplicates, no extras), that `CANCELLED`, `EXPIRED`, and
   `FAILED` have no outgoing rows, that `CONFIRMED` has exactly
   one outgoing row, and that the `OPEN — OQ-11/OQ-12` markers
   are present:

   ```bash
   python3 <scratch>/verify_booking_transition_table.py docs/diagrams/booking-state.md
   ```

   Observed: `diagram edges total: 30, state-to-state: 29`,
   `table rows: 29`, `row (From, To) pairs == diagram
   state-to-state edge set: OK`, `CANCELLED: no outgoing rows
   OK`, `EXPIRED: no outgoing rows OK`, `FAILED: no outgoing
   rows OK`, `CONFIRMED: exactly one outgoing row to
   CANCEL_REQUESTED OK`, `OPEN markers for OQ-11/OQ-12 present:
   OK`, `RESULT: PASS - table covers all 29 state-to-state edges
   exactly, terminals have no outgoing rows`, exit `0`.

5. Markdown link check (re-run after adding the table):

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit `0`.

Concurrent-transition-table verification (task 1.4-03, run in the
`wt/1.4-03` worktree):

6. Concurrent-table coverage (scratch script, not committed):
   parse the `## Concurrent-transition table` rows and assert
   exactly 6 rows covering all 6 unordered pairs among `pay`,
   `cancel`, `expiry`, and `confirm`, each with a named winner
   (no `OPEN` placeholder) and a resulting Booking state:

   ```bash
   python3 <scratch>/verify_concurrent.py docs/diagrams/booking-state.md
   ```

   Observed: `concurrent rows: 6`, one `OK` line per pair
   (`pay`/`cancel`, `pay`/`expiry`, `pay`/`confirm`,
   `cancel`/`confirm`, `cancel`/`expiry`, `confirm`/`expiry`),
   `pairs covered: all 6 unordered pairs`,
   `RESULT: PASS - exactly 6 rows, all pairs, named winner +
   resulting state each`, exit `0`.

7. Markdown link check (re-run after adding the concurrent table):

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit `0`.

No other tests were run: there is no Booking state-machine code in
this task (diagram, transition table, and concurrent-transition
table only, block 1.4), so unit/integration/ArchUnit suites are
not applicable and none is claimed as passed. The 1.4-01/1.4-02
reachability checks were not re-run: neither the diagram nor the
29-row transition table was modified.
