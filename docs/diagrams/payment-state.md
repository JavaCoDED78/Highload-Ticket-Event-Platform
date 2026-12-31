# Payment State Diagram

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-07**). The diagram below is derived from the
> state list of Technical Specification v2.14 §5.2, with the
> transition guards taken from §3.5.3–§3.5.4, §3.6.1–§3.6.2,
> §4.4.1–§4.4.2, §4.5, §5.5 and §3.12. No Payment code has
> been implemented yet; this file is not evidence of
> implementation. The separate `PaymentOperation` lifecycle
> (`SENT`, `SUCCEEDED`, `FAILED`, `UNKNOWN`) is a different
> state machine and belongs to task 1.4-08 — see
> [Boundary](#boundary-paymentoperation-statuses-are-not-payment-states).

## Purpose

Show the lifecycle of one Payment attempt — from creation
through authorize, capture, void, or refund — so that every
allowed transition, its guard, and the terminality of each
state are unambiguous for implementation. In particular,
`UNKNOWN` is **not terminal**: an unknown outcome is not a
failure, and the attempt moves to
`RECONCILIATION_REQUIRED` until a trustworthy result is
obtained. `FAILED`, `VOIDED`, and `REFUNDED` are the only
terminal states; `CAPTURED` is not terminal, because a
captured payment can still be refunded.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on
  block 1.2), task 1.4-07: payment flow state diagram per
  spec §5.2, with `UNKNOWN` explicitly non-terminal.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §5.2 (Payment
  flow state list only; `UNKNOWN` is not a terminal
  refusal, Payment does not regress on a stale webhook,
  and each external operation is tracked separately),
  §3.5.3 (authorize chain: authorize sent, 3-D Secure /
  `REQUIRES_ACTION`, capture only after confirmed
  authorize; the challenge deadline is the minimum of the
  challenge deadline and `hold_expires_at`, after which
  the attempt is `UNKNOWN` and a `VOID` intent is
  preserved; a trustworthy result comes only from a
  verified webhook or status inquiry, never from a browser
  return), §3.5.4 (cancel arbitration: after authorize,
  before capture — `VOID`; after capture sent or unknown
  — stay `ALLOCATED`; capture success — `SOLD`, then
  refund), §3.6.1 (the four operations authorize, capture,
  void, refund, whose statuses are separate from the
  Payment flow), §3.6.2 (3-D Secure: trustworthy result
  only via signed webhook or status inquiry, never the
  browser return), §4.4.1 / §4.4.2 (unknown authorize or
  capture → `UNKNOWN`, status inquiry and reconciliation,
  late success → `VOID`, trustworthy refusal → `FAILED`),
  §4.5 (refund: full refund in MVP; tickets are cancelled
  before the refund; an unsuccessful or unknown refund
  keeps the ticket cancelled), §5.5 (refund sum ≤
  successful capture minus prior successful refunds; late
  authorize → `VOID`; unknown capture holds `ALLOCATED`),
  §3.12 (reconciliation case).
- [docs/architecture/coding-rules.md](../architecture/coding-rules.md)
  — §1–§2 (unknown outcome is not failure; no Inventory
  release on assumption; late authorization is voided,
  never re-held; no overselling).
- [docs/architecture/risks.md](../architecture/risks.md) —
  OQ-04, OQ-05, OQ-06 (open; see
  [Unresolved / deferred](#unresolved--deferred)); R-03
  and R-07 are risk-register context, not diagram
  decisions.

## Diagram

One `stateDiagram-v2` with exactly thirteen states:
`CREATED`, `AUTHORIZATION_PENDING`, `REQUIRES_ACTION`,
`AUTHORIZED`, `CAPTURE_PENDING`, `CAPTURED`,
`VOID_PENDING`, `VOIDED`, `REFUND_PENDING`, `REFUNDED`,
`FAILED`, `UNKNOWN`, `RECONCILIATION_REQUIRED`. There is
one entry edge (`[*] → CREATED`) plus 25 state-to-state
edges. `FAILED`, `VOIDED`, and `REFUNDED` are terminal:
they have no outgoing edges. `CAPTURED` is not terminal
(it goes to `REFUND_PENDING`). `UNKNOWN` is **not
terminal**: it goes to `RECONCILIATION_REQUIRED`.
`RECONCILIATION_REQUIRED` is also not terminal: it has
five outgoing edges. `UNKNOWN` and
`RECONCILIATION_REQUIRED` are operation-agnostic waiting
states — they may be entered more than once for different
operations (authorize, capture, void, refund). Each edge
is labelled with its trigger and guard; the guards are
expanded in the [Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "CREATED" as CREATED
    state "AUTHORIZATION_PENDING" as AUTHORIZATION_PENDING
    state "REQUIRES_ACTION" as REQUIRES_ACTION
    state "AUTHORIZED" as AUTHORIZED
    state "CAPTURE_PENDING" as CAPTURE_PENDING
    state "CAPTURED" as CAPTURED
    state "VOID_PENDING" as VOID_PENDING
    state "VOIDED" as VOIDED
    state "REFUND_PENDING" as REFUND_PENDING
    state "REFUNDED" as REFUNDED
    state "FAILED" as FAILED
    state "UNKNOWN" as UNKNOWN
    state "RECONCILIATION_REQUIRED" as RECONCILIATION_REQUIRED

    [*] --> CREATED : Payment attempt created by Workflow
    CREATED --> AUTHORIZATION_PENDING : authorize sent
    AUTHORIZATION_PENDING --> REQUIRES_ACTION : PSP requires 3-D Secure or SCA
    AUTHORIZATION_PENDING --> AUTHORIZED : trustworthy authorize success
    AUTHORIZATION_PENDING --> FAILED : trustworthy authorize decline
    AUTHORIZATION_PENDING --> UNKNOWN : timeout or lost response after authorize may have been sent
    REQUIRES_ACTION --> AUTHORIZED : trustworthy success after challenge, never browser return alone
    REQUIRES_ACTION --> FAILED : trustworthy decline after challenge
    REQUIRES_ACTION --> UNKNOWN : challenge or hold deadline passed with no trustworthy result, VOID intent preserved
    AUTHORIZED --> CAPTURE_PENDING : capture after confirmed authorize and confirmed ALLOCATED
    AUTHORIZED --> VOID_PENDING : cancel after authorize before capture, including late authorize after expiry or cancel
    CAPTURE_PENDING --> CAPTURED : trustworthy capture success
    CAPTURE_PENDING --> FAILED : trustworthy capture failure
    CAPTURE_PENDING --> UNKNOWN : timeout or lost response after capture may have been sent, Inventory stays ALLOCATED
    CAPTURED --> REFUND_PENDING : refund requested, full refund in MVP
    VOID_PENDING --> VOIDED : trustworthy void success
    VOID_PENDING --> UNKNOWN : timeout or lost response after void may have been sent
    REFUND_PENDING --> REFUNDED : trustworthy refund success
    REFUND_PENDING --> FAILED : trustworthy refund failure
    REFUND_PENDING --> UNKNOWN : timeout or lost response after refund may have been sent
    UNKNOWN --> RECONCILIATION_REQUIRED : reconciliation case, status inquiry, or verified-webhook wait
    RECONCILIATION_REQUIRED --> AUTHORIZED : trustworthy authorize success resolved, hold still valid
    RECONCILIATION_REQUIRED --> CAPTURED : trustworthy capture success resolved
    RECONCILIATION_REQUIRED --> VOIDED : late successful authorize voided or void resolved
    RECONCILIATION_REQUIRED --> REFUNDED : trustworthy refund success resolved
    RECONCILIATION_REQUIRED --> FAILED : trustworthy failure resolved for authorize, capture, void, or refund
```

## State definitions

Every state below is a value of the Payment flow status
(§5.2), one Payment attempt. The states name the Payment
attempt, not an individual `PaymentOperation` and not the
underlying Booking or Inventory record: the effects of
each edge on those records are stated in the transition
table.

| State | Meaning | Terminal? |
|---|---|---|
| `CREATED` | Payment attempt created by the Workflow (§3.5.3 step 3); no authorize has been sent yet. | No — outgoing: authorize sent. |
| `AUTHORIZATION_PENDING` | Authorize sent to the PSP; awaiting a trustworthy result. | No — outgoing: `REQUIRES_ACTION`, `AUTHORIZED`, `FAILED`, `UNKNOWN`. |
| `REQUIRES_ACTION` | PSP requires 3-D Secure / SCA challenge (§3.5.3, §3.6.2); awaiting a trustworthy result after the challenge. | No — outgoing: `AUTHORIZED`, `FAILED`, `UNKNOWN`. |
| `AUTHORIZED` | Authorize confirmed by a trustworthy result; capture or void may follow. | No — outgoing: `CAPTURE_PENDING`, `VOID_PENDING`. |
| `CAPTURE_PENDING` | Capture sent after confirmed authorize / confirmed `ALLOCATED`; awaiting a trustworthy result. | No — outgoing: `CAPTURED`, `FAILED`, `UNKNOWN`. |
| `CAPTURED` | Capture confirmed by a trustworthy result; the sale is fixed. A refund may still be requested (§4.5, §5.5). | No — outgoing: `REFUND_PENDING`. |
| `VOID_PENDING` | Void sent for an authorized (not yet captured) payment; awaiting a trustworthy result. | No — outgoing: `VOIDED`, `UNKNOWN`. |
| `VOIDED` | Void confirmed by a trustworthy result; the authorization is annulled. | Yes — no outgoing edges. |
| `REFUND_PENDING` | Refund requested for a captured payment (full refund in MVP); awaiting a trustworthy result. | No — outgoing: `REFUNDED`, `FAILED`, `UNKNOWN`. |
| `REFUNDED` | Refund confirmed by a trustworthy result. | Yes — no outgoing edges. |
| `FAILED` | A trustworthy result established failure for authorize, capture, void, or refund. Never entered on a timeout or lost response alone. | Yes — no outgoing edges. |
| `UNKNOWN` | The outcome of an authorize, capture, void, or refund operation is unknown (timeout, reset, crash, lost response after the operation may have been sent). Not a failure; Inventory is never released on assumption. | **No — outgoing: `RECONCILIATION_REQUIRED`.** |
| `RECONCILIATION_REQUIRED` | A reconciliation case is open (§3.12, §4.4): the attempt waits for a trustworthy result via status inquiry or a verified webhook. | No — outgoing: `AUTHORIZED`, `CAPTURED`, `VOIDED`, `REFUNDED`, `FAILED`. |

## Transition table

One row per diagram edge — 26 rows, no omissions and no
invented edges. The `[*]` row is an entry trigger, not a
state-to-state transition. A "trustworthy result" means a
verified PSP webhook or a server-to-server status inquiry
(§3.5.3 step 5, §3.6.2); a browser return is UX only and
never moves the Payment. The **Notes** column states the
effect on the Inventory / Booking records where the spec
requires one.

| From | Trigger / command | Guard | To | Notes |
|---|---|---|---|---|
| `[*]` | Payment attempt created | Workflow creates the Payment (§3.5.3 step 3). | `CREATED` | Entry state; the only `[*]` edge. |
| `CREATED` | Authorize sent | Authorize operation started for this Payment attempt. | `AUTHORIZATION_PENDING` | — |
| `AUTHORIZATION_PENDING` | PSP requires 3-D Secure / SCA | PSP response requires a customer challenge (§3.5.3, §3.6.2). | `REQUIRES_ACTION` | Challenge deadline is the minimum of the challenge deadline and `hold_expires_at` (§3.5.3). |
| `AUTHORIZATION_PENDING` | Trustworthy authorize success | Verified webhook or status inquiry confirms authorize success (§3.5.3, §3.6.2). | `AUTHORIZED` | Authorize is confirmed; capture or void may follow. |
| `AUTHORIZATION_PENDING` | Trustworthy authorize decline | Verified webhook or status inquiry confirms a decline (§4.4.1). | `FAILED` | Terminal; a decline is a trustworthy failure, not an unknown outcome. |
| `AUTHORIZATION_PENDING` | Timeout, reset, crash, or lost response | The authorize may have been sent, so the outcome is unknown (§4.4.1, coding-rules §1–§2). | `UNKNOWN` | **Not a failure**; the attempt is reconciled, never assumed failed. |
| `REQUIRES_ACTION` | Trustworthy success after challenge | Verified webhook or status inquiry confirms success after the challenge; a browser return alone never counts (§3.5.3, §3.6.2). | `AUTHORIZED` | — |
| `REQUIRES_ACTION` | Trustworthy decline after challenge | Verified webhook or status inquiry confirms a decline after the challenge (§4.4.1). | `FAILED` | Terminal. |
| `REQUIRES_ACTION` | Deadline with no trustworthy result | The deadline — the minimum of the challenge deadline and `hold_expires_at` — passes with no trustworthy result (§3.5.3). | `UNKNOWN` | **VOID intent is preserved** for a late successful authorize; the hold is never recreated (§3.5.3, §3.6.2). |
| `AUTHORIZED` | Capture after confirmed authorize | Authorize is confirmed and Inventory `ALLOCATED` is confirmed (§3.5.3, §3.5.4). | `CAPTURE_PENDING` | Capture is sent only after confirmed authorize. |
| `AUTHORIZED` | Cancel after authorize, before capture | Cancel arbitration: after authorize, before capture (§3.5.4). Includes a late successful authorize after expiry or cancel (§3.5.3, §3.6.2). | `VOID_PENDING` | Late authorize is voided; the expired hold is never recreated (§3.4.4, §3.5.3). |
| `CAPTURE_PENDING` | Trustworthy capture success | Verified webhook or status inquiry confirms capture success (§4.4.2). | `CAPTURED` | Inventory `ALLOCATED → SOLD` (§3.5.4); capture success fixes the sale. |
| `CAPTURE_PENDING` | Trustworthy capture failure | Verified webhook or status inquiry confirms capture failure (§4.4.2). | `FAILED` | Terminal; a reliably established failure only — never on a timeout. |
| `CAPTURE_PENDING` | Timeout, reset, crash, or lost response | The capture may have been sent, so the outcome is unknown (§4.4.2, coding-rules §1–§2). | `UNKNOWN` | **Inventory stays `ALLOCATED`**; never released on assumption (§4.4.2, §5.5). |
| `CAPTURED` | Refund requested | Refund of a captured payment (§4.5). Full refund in MVP; refund sum ≤ successful capture minus prior successful refunds (§5.5). Tickets are cancelled before the refund (§4.5). | `REFUND_PENDING` | `CAPTURED` is not terminal. |
| `VOID_PENDING` | Trustworthy void success | Verified webhook or status inquiry confirms void success (§4.4.2). | `VOIDED` | Terminal. |
| `VOID_PENDING` | Timeout, reset, crash, or lost response | The void may have been sent, so the outcome is unknown (§4.4.2). | `UNKNOWN` | **Not a failure**; reconciled via inquiry / verified webhook. |
| `REFUND_PENDING` | Trustworthy refund success | Verified webhook or status inquiry confirms refund success (§4.5). | `REFUNDED` | Terminal. |
| `REFUND_PENDING` | Trustworthy refund failure | Verified webhook or status inquiry confirms refund failure (§4.5). | `FAILED` | Terminal. An unsuccessful refund keeps the ticket cancelled (§4.5). |
| `REFUND_PENDING` | Timeout, reset, crash, or lost response | The refund may have been sent, so the outcome is unknown (§4.5). | `UNKNOWN` | **Not a failure**; an unknown refund keeps the ticket cancelled and the resource unavailable (§4.5). |
| `UNKNOWN` | Reconciliation case / status inquiry / verified-webhook wait | The unknown outcome is escalated to a reconciliation case (§3.12, §4.4). | `RECONCILIATION_REQUIRED` | `UNKNOWN` is not terminal. May be re-entered for a later operation. |
| `RECONCILIATION_REQUIRED` | Trustworthy authorize success resolved | Inquiry or verified webhook confirms authorize success and the hold is still valid (§4.4.1). | `AUTHORIZED` | If the hold is no longer valid, the late success goes to `VOIDED` instead (see below). |
| `RECONCILIATION_REQUIRED` | Trustworthy capture success resolved | Inquiry or verified webhook confirms capture success (§4.4.2). | `CAPTURED` | Inventory `ALLOCATED → SOLD`. |
| `RECONCILIATION_REQUIRED` | Late successful authorize voided / void resolved | A late successful authorize is voided, or the void outcome resolves successfully (§4.4.1, §4.4.2). | `VOIDED` | Terminal; the hold is never recreated. |
| `RECONCILIATION_REQUIRED` | Trustworthy refund success resolved | Inquiry or verified webhook confirms refund success (§4.5). | `REFUNDED` | Terminal. |
| `RECONCILIATION_REQUIRED` | Trustworthy failure resolved | Inquiry or verified webhook confirms failure for authorize, capture, void, or refund (§4.4.1, §4.4.2). | `FAILED` | Terminal. Only a trustworthy failure resolves to `FAILED`, never an assumption. |

## Forbidden transitions

- **No edge other than the 26 above exists.** In
  particular, there are no shortcuts: `CREATED` cannot go
  directly to `AUTHORIZED` or `CAPTURED`, and no state
  may jump past its pending state.
- **No backward / regression edges.** A stale or
  out-of-order webhook never regresses the Payment (§5.2,
  §3.6.3 step 4). Terminal states (`FAILED`, `VOIDED`,
  `REFUNDED`) have no outgoing edges.
- **`FAILED` is never entered on an unknown outcome.**
  A timeout, reset, crash, or lost response after an
  operation may have been sent moves the Payment to
  `UNKNOWN`, never directly to `FAILED` (§4.4.1, §4.4.2,
  coding-rules §1–§2). Only a trustworthy failure
  resolves to `FAILED`.
- **`UNKNOWN` is not terminal.** It has exactly one
  outgoing edge, to `RECONCILIATION_REQUIRED`, and no
  path from `UNKNOWN` ends the attempt without a
  trustworthy result.
- **No hold recreation after a late authorize.** A
  successful authorize that arrives after expiry or
  cancel goes to `VOID_PENDING` / `VOIDED`; the hold is
  never recreated (§3.4.4, §3.5.3, §3.6.2).

## Boundary: `PaymentOperation` statuses are not Payment states

Each external operation (authorize, capture, void, refund)
is tracked separately and may have `SENT`, `SUCCEEDED`,
`FAILED`, or `UNKNOWN` (§5.2, §3.6.1). Those operation
statuses are **not** Payment flow states and do not
appear in this diagram; the operation lifecycle belongs
to task 1.4-08. In particular, an operation's `CREATED`
or `UNKNOWN` must not be confused with the Payment
states of the same name here. `REQUIRES_ACTION` is a
Payment (authorize) flow state only. Likewise, Booking
statuses (e.g. `PAYMENT_PENDING`, `CONFIRMED`) and
Inventory states (e.g. `HELD`, `ALLOCATED`, `SOLD`) are
not Payment states; they appear here only as edge guards
and effects.

## Invariants preserved

- `UNKNOWN` is not terminal and not a failure: the
  attempt moves to `RECONCILIATION_REQUIRED` until a
  trustworthy result (verified webhook or status inquiry)
  resolves it (§5.2, §4.4, coding-rules §1–§2).
- No Inventory release on assumption: unknown capture
  keeps Inventory `ALLOCATED` until a trustworthy result
  (§4.4.2, §5.5, coding-rules §1–§2); after capture is
  sent or unknown, cancel arbitration keeps `ALLOCATED`
  (§3.5.4).
- Trustworthy result only: verified webhook or
  server-to-server status inquiry; a browser return is
  UX only (§3.5.3 step 5, §3.6.2).
- Late successful authorize after expiry or cancel →
  `VOID`; the hold is never recreated (§3.4.4, §3.5.3,
  §3.6.2).
- Refund: full refund in MVP; refund sum ≤ successful
  capture minus prior successful refunds (§5.5); tickets
  are cancelled before the refund, and an unsuccessful or
  unknown refund keeps the ticket cancelled and the
  resource unavailable (§4.5).
- No backward / regression: a stale or out-of-order
  webhook never regresses the Payment (§5.2, §3.6.3
  step 4); terminal states `FAILED`, `VOIDED`, and
  `REFUNDED` have no outgoing edges.
- `CAPTURED` is not terminal: a captured payment can go
  to `REFUND_PENDING` (§4.5).
- PostgreSQL remains the authoritative source for
  inventory and payment state; no state in this diagram
  is derived from a cache, workflow history, or message
  projection (coding-rules §1–§2).

## Unresolved / deferred

The diagram-internal decisions (the 13-state set, the 26
edges, and the terminality of `FAILED`, `VOIDED`, and
`REFUNDED`) are fixed by §5.2 and the guards above; no
diagram-internal deferral remains. The following open
questions in `docs/architecture/risks.md` are **not
decided by this file** and remain OPEN:

- **OQ-05** — real PSP: authorize/capture, 3-D Secure,
  idempotency, status inquiry, webhook signing, refund,
  and settlement files. This diagram assumes the PSP
  contract shape of §3.5.3 / §3.6.2 only.
- **OQ-06** — refund policy after event start/end and
  handling of already-used tickets. The diagram shows
  only the MVP full-refund path (§4.5).
- **OQ-04** — platform fee, tax rules, currency/rounding,
  and revenue-recognition point. No fee or tax state is
  modelled here.

R-03 (duplicate capture effect) and R-07 (PSP outage
misclassified as failure) in `docs/architecture/risks.md`
are risk-register context for the guards above, not
decisions taken by this diagram.

## Verification

Verification was run in the `wt/1.4-07` worktree; the
exact commands and observed results are recorded below
after the checks were executed.

1. Structural check (scratch script, not committed):
   parse the `stateDiagram-v2` block; assert the declared
   states are exactly the 13 above, the edge set is
   exactly the 26 edges above, BFS from `[*]` reaches all
   13 states, the terminal set is exactly
   `{FAILED, VOIDED, REFUNDED}`, `UNKNOWN` and
   `RECONCILIATION_REQUIRED` have outgoing edges, the
   State definitions section lists exactly the 13 states,
   and the transition table has exactly 26 rows matching
   the diagram edges:

   ```bash
   python3 <scratch>/verify_payment_state.py docs/diagrams/payment-state.md
   ```

   Observed: `declared: ['AUTHORIZATION_PENDING',
   'AUTHORIZED', 'CAPTURED', 'CAPTURE_PENDING', 'CREATED',
   'FAILED', 'RECONCILIATION_REQUIRED', 'REFUNDED',
   'REFUND_PENDING', 'REQUIRES_ACTION', 'UNKNOWN',
   'VOIDED', 'VOID_PENDING']`, `edges (26)`,
   `reachable: [...]` (all 13 states), `terminal set:
   ['FAILED', 'REFUNDED', 'VOIDED']`, `UNKNOWN outgoing:
   ['RECONCILIATION_REQUIRED']`,
   `RECONCILIATION_REQUIRED outgoing: ['AUTHORIZED',
   'CAPTURED', 'FAILED', 'REFUNDED', 'VOIDED']`, `edge set
   == expected: True`, `state definitions: [...]` (all 13),
   `transition table rows: 26`, `table edges == diagram
   edges: True`, `RESULT: PASS - 13 states, 26 edges,
   UNKNOWN non-terminal, terminals FAILED/VOIDED/REFUNDED`,
   exit `0`.

2. Kroki render of every mermaid block (scratch script,
   not committed; POST with a browser `User-Agent` to
   `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/payment-state.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=51076, has <svg: True`, `RESULT: PASS - all
   mermaid blocks rendered via Kroki`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All three checks were re-run after recording these results
in this section and passed again with the same output.

No other tests were run: there is no Payment state-machine
code in this task (diagram only, block 1.4), so
unit/integration/ArchUnit suites are not applicable and
none is claimed as passed.
