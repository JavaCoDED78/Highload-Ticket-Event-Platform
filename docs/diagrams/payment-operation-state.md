# PaymentOperation State Diagram

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-08**). The diagram below is derived from the
> operation statuses of Technical Specification v2.14 §3.6.1
> and §5.2, with the guards taken from §3.6.2, §3.6.3,
> §4.4.1–§4.4.2 and §3.12. No PaymentOperation code has been
> implemented yet; this file is not evidence of
> implementation. The Payment flow lifecycle
> (`AUTHORIZATION_PENDING`, `AUTHORIZED`, `CAPTURE_PENDING`,
> …) is a different state machine and belongs to task 1.4-07 —
> see [Boundary vs Payment flow](#boundary-vs-payment-flow).

## Purpose

Show the lifecycle of one `PaymentOperation` — a single
external payment action (`AUTHORIZE`, `CAPTURE`, `VOID`, or
`REFUND`) recorded in `payment_operations` — so that every
allowed transition, its guard, and the terminality of each
status are unambiguous for implementation. In particular,
`UNKNOWN` is **not terminal** and `FAILED` is never entered
on a timeout or lost response alone: a timeout, reset,
crash, or lost response after the operation may have been
sent moves the operation to `UNKNOWN`, then to
`RECONCILIATION_REQUIRED`, until a trustworthy result is
obtained. `SUCCEEDED` and `FAILED` are the only terminal
states.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on
  block 1.2), task 1.4-08: PaymentOperation state diagram
  with the six statuses `CREATED`, `SENT`, `SUCCEEDED`,
  `FAILED`, `UNKNOWN`, and `RECONCILIATION_REQUIRED`.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.6.1 (operation
  statuses: at least `CREATED`, `SENT`, `SUCCEEDED`, `FAILED`,
  `UNKNOWN`, `RECONCILIATION_REQUIRED`; idempotency: same key
  + same request hash returns the stored result, same key +
  different content is a conflict; a transport timeout must
  not create a new operation with a new ID; `void` for an
  unknown authorize preserves intent), §5.2 (each external
  operation is tracked separately; `UNKNOWN` is not a
  terminal refusal), §3.6.2 (a trustworthy result comes
  only via a signed webhook or a server-to-server status
  inquiry, never from a browser return), §3.6.3 (webhook
  Inbox; no regression on a stale webhook), §4.4.1–§4.4.2
  (unknown authorize/capture → inquiry and reconciliation;
  late success → `VOID`), §3.12 (reconciliation case).
- [docs/architecture/glossary.md](../architecture/glossary.md)
  — "Payment operation": the six statuses, the
  timeout/reset/crash/lost-response rule (`UNKNOWN`, not
  `FAILED`, no new `operation_id`), and read-only status
  queries (`getPaymentStatus`, `getOperationStatus`) are not
  payment operations.
- [docs/architecture/coding-rules.md](../architecture/coding-rules.md)
  — §1–§2 (unknown outcome is not failure; no Inventory
  release on assumption; PostgreSQL is the authoritative
  source; a retry reuses the same `operation_id`).
- [docs/architecture/risks.md](../architecture/risks.md) —
  OQ-05 (open; see
  [Unresolved / deferred](#unresolved--deferred)). No
  risk-register entries are mapped to task 1.4-08.

## Diagram

One `stateDiagram-v2` with exactly six states: `CREATED`,
`SENT`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, and
`RECONCILIATION_REQUIRED`. There is one entry edge
(`[*] → CREATED`) plus seven state-to-state edges.
`SUCCEEDED` and `FAILED` are terminal: they have no
outgoing edges. `UNKNOWN` and `RECONCILIATION_REQUIRED`
are **not terminal**: `UNKNOWN` goes to
`RECONCILIATION_REQUIRED`, which resolves to `SUCCEEDED`
or `FAILED`. The machine is operation-agnostic — it
applies identically to `AUTHORIZE`, `CAPTURE`, `VOID`, and
`REFUND`. Each edge is labelled with its trigger and guard;
the guards are expanded in the
[Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "CREATED" as CREATED
    state "SENT" as SENT
    state "SUCCEEDED" as SUCCEEDED
    state "FAILED" as FAILED
    state "UNKNOWN" as UNKNOWN
    state "RECONCILIATION_REQUIRED" as RECONCILIATION_REQUIRED

    [*] --> CREATED : operation record durably created with stable operation_id, idempotency key, and request hash
    CREATED --> SENT : operation sent to the PSP
    SENT --> SUCCEEDED : trustworthy result confirms success
    SENT --> FAILED : trustworthy result confirms failure or decline
    SENT --> UNKNOWN : timeout, reset, crash, or lost response after the operation may have been sent
    UNKNOWN --> RECONCILIATION_REQUIRED : reconciliation case, status inquiry, or verified-webhook wait
    RECONCILIATION_REQUIRED --> SUCCEEDED : trustworthy success resolved
    RECONCILIATION_REQUIRED --> FAILED : trustworthy failure resolved
```

## State definitions

Every state below is a status of one `PaymentOperation`
(§3.6.1), one external action (`AUTHORIZE`, `CAPTURE`,
`VOID`, or `REFUND`). The states name the operation, not
the Payment flow, Booking, or Inventory record: the
effects of each edge on those records are stated in the
transition table.

| State | Meaning | Terminal? |
|---|---|---|
| `CREATED` | Operation record durably created before any external effect; stable `operation_id`, idempotency key, and request hash assigned (§3.6.1). No request has been sent to the PSP yet. | No — outgoing: `SENT`. |
| `SENT` | The operation has been sent to the PSP; awaiting a trustworthy result. | No — outgoing: `SUCCEEDED`, `FAILED`, `UNKNOWN`. |
| `SUCCEEDED` | A trustworthy result (verified webhook or status inquiry) confirms the operation succeeded. | Yes — no outgoing edges. |
| `FAILED` | A trustworthy result confirms failure or decline. Never entered on a timeout, reset, crash, or lost response alone. | Yes — no outgoing edges. |
| `UNKNOWN` | The outcome is unknown: timeout, reset, crash, or lost response after the operation may have been sent (§3.6.1, §4.4). Not a failure; no new `operation_id` is created. | **No — outgoing: `RECONCILIATION_REQUIRED`.** |
| `RECONCILIATION_REQUIRED` | A reconciliation case is open (§3.12, §4.4): the operation waits for a trustworthy result via status inquiry or a verified webhook. | No — outgoing: `SUCCEEDED`, `FAILED`. |

## Transition table

One row per diagram edge — 8 rows, no omissions and no
invented edges. The `[*]` row is an entry trigger, not a
state-to-state transition. A "trustworthy result" means a
verified PSP webhook or a server-to-server status inquiry
(§3.6.2); a browser return is UX only and never moves the
operation. A retry of an operation belongs to the original
operation, reuses the same `operation_id`, and is not a
`SENT` re-entry edge (§3.6.1, coding-rules §1–§2).

| From | Trigger / command | Guard | To | Notes |
|---|---|---|---|---|
| `[*]` | Operation record durably created | Stable `operation_id`, idempotency key, and request hash assigned before the external effect (§3.6.1). | `CREATED` | Entry state; the only `[*]` edge. |
| `CREATED` | Operation sent to the PSP | The operation record exists with its stable `operation_id` and request hash. | `SENT` | The only exit from `CREATED`; there is no direct path to `SUCCEEDED`, `FAILED`, or `UNKNOWN`. |
| `SENT` | Trustworthy success | Verified webhook or status inquiry confirms success (§3.6.2). | `SUCCEEDED` | Terminal. |
| `SENT` | Trustworthy failure or decline | Verified webhook or status inquiry confirms failure or decline (§4.4.1–§4.4.2). | `FAILED` | Terminal; a reliably established failure only — never on a timeout. |
| `SENT` | Timeout, reset, crash, or lost response | The operation may have been sent, so the outcome is unknown (§3.6.1, §4.4, coding-rules §1–§2). | `UNKNOWN` | **Not a failure**; no new `operation_id` is created; reconciled, never assumed failed. |
| `UNKNOWN` | Reconciliation case / status inquiry / verified-webhook wait | The unknown outcome is escalated to a reconciliation case (§3.12, §4.4). | `RECONCILIATION_REQUIRED` | `UNKNOWN` is not terminal. The operation keeps its original `operation_id`. |
| `RECONCILIATION_REQUIRED` | Trustworthy success resolved | Status inquiry or verified webhook confirms success (§3.6.2, §4.4.1–§4.4.2). | `SUCCEEDED` | Terminal. A late successful authorize is voided by a separate `VOID` operation; the expired hold is never recreated (§3.6.1). |
| `RECONCILIATION_REQUIRED` | Trustworthy failure resolved | Status inquiry or verified webhook confirms failure (§4.4.1–§4.4.2). | `FAILED` | Terminal. Only a trustworthy failure resolves to `FAILED`, never an assumption. |

## Forbidden transitions

- **No edge other than the 8 above exists.** In
  particular, `CREATED` cannot go directly to
  `SUCCEEDED`, `FAILED`, or `UNKNOWN`.
- **No `SENT` re-entry.** There are no
  `UNKNOWN → SENT`, `RECONCILIATION_REQUIRED → SENT`,
  `RECONCILIATION_REQUIRED → UNKNOWN`, or
  `RECONCILIATION_REQUIRED → CREATED` edges. A retry
  belongs to the original operation and reuses the same
  `operation_id`; it never creates a new operation.
- **Terminal states have no outgoing edges.**
  `SUCCEEDED` and `FAILED` are the only terminal states.
- **`FAILED` is never entered on an unknown outcome.** A
  timeout, reset, crash, or lost response after an
  operation may have been sent moves the operation to
  `UNKNOWN`, never directly to `FAILED` (§3.6.1, §4.4,
  coding-rules §1–§2). Only a trustworthy failure
  resolves to `FAILED`.
- **`UNKNOWN` and `RECONCILIATION_REQUIRED` are not
  terminal.** `UNKNOWN` has exactly one outgoing edge, to
  `RECONCILIATION_REQUIRED`, which has exactly two, to
  `SUCCEEDED` and `FAILED`. Both are waiting states,
  re-enterable across different operations.
- **No idempotency violation.** Same idempotency key +
  same request hash returns the stored result; same key +
  different content is a conflict (§3.6.1). A transport
  timeout never creates a new operation with a new ID.
- **No regression on a stale webhook.** A stale or
  out-of-order webhook never regresses an operation
  (§3.6.3, §5.2).

## Boundary vs Payment flow

This diagram is the per-operation lifecycle of §3.6.1
(task 1.4-08). It is **not** the Payment flow state
machine of §5.2 (task 1.4-07,
[payment-state.md](payment-state.md)). The two machines
share state names — `CREATED`, `UNKNOWN`,
`RECONCILIATION_REQUIRED`, and `FAILED` here are
operation statuses, not Payment flow states; do not
confuse them. Payment flow states
(`AUTHORIZATION_PENDING`, `AUTHORIZED`, `CAPTURE_PENDING`,
…) and Booking / Inventory states are not operation
statuses and do not appear in this diagram; they appear
only as edge guards and effects in prose.

`REQUIRES_ACTION` is **not** a `PaymentOperation` state
and has no edge in this diagram. It belongs only to the
authorize / Payment flow (3-D Secure / SCA challenge,
§3.6.1, §3.6.2, §5.2), where it is modelled in
[payment-state.md](payment-state.md). Read-only status
queries (`getPaymentStatus`, `getOperationStatus`) are
not payment operations and do not use this machine.

## Invariants preserved

- Unknown outcome is not failure: timeout, reset, crash,
  or lost response after an operation may have been sent
  moves the operation to `UNKNOWN`, never to `FAILED`
  (§3.6.1, §4.4, coding-rules §1–§2).
- `UNKNOWN` and `RECONCILIATION_REQUIRED` are not
  terminal: the operation waits for a trustworthy result
  (verified webhook or status inquiry) before resolving
  to `SUCCEEDED` or `FAILED` (§5.2, §3.12).
- Trustworthy result only: verified webhook or
  server-to-server status inquiry; a browser return is
  UX only (§3.6.2).
- No new operation on retry or timeout: a retry reuses
  the same `operation_id`; a transport timeout never
  creates a new operation with a new ID (§3.6.1).
- No Inventory release on assumption: an unknown capture
  keeps Inventory `ALLOCATED` until a trustworthy result
  (§4.4.2, §5.5, coding-rules §1–§2).
- Late successful authorize after expiry or cancel → a
  separate `VOID` operation; the hold is never recreated
  (§3.6.1, §4.4.1).
- PostgreSQL remains the authoritative source for
  inventory and payment state; no state in this diagram
  is derived from a cache, workflow history, or message
  projection (coding-rules §1–§2).

## Unresolved / deferred

The diagram-internal decisions (the six-state set, the
eight edges, and the terminality of `SUCCEEDED` and
`FAILED`) are fixed by §3.6.1 and §5.2; no
diagram-internal deferral remains. The following open
question in `docs/architecture/risks.md` is **not
decided by this file** and remains OPEN:

- **OQ-05** — real PSP: authorize/capture, 3-D Secure,
  idempotency, status inquiry, webhook signing, refund,
  and settlement files. This diagram assumes the PSP
  contract shape of §3.6.1 / §3.6.2 only.

No other decisions are deferred by this file.

## Verification

Verification was run in the `wt/1.4-08` worktree; the
exact commands and observed results are recorded below
after the checks were executed.

1. Structural check (scratch script, not committed):
   parse the `stateDiagram-v2` block; assert the declared
   states are exactly the 6 above, the edge set is
   exactly the 8 edges above, BFS from `[*]` reaches all
   6 states, the terminal set is exactly
   `{SUCCEEDED, FAILED}`, `UNKNOWN` and
   `RECONCILIATION_REQUIRED` have outgoing edges, the
   State definitions section lists exactly 6 states, and
   the transition table has exactly 8 rows matching the
   diagram edges.

   ```bash
   python3 <scratch>/verify_payment_operation_state.py docs/diagrams/payment-operation-state.md
   ```

   Observed: `declared: ['CREATED', 'FAILED',
   'RECONCILIATION_REQUIRED', 'SENT', 'SUCCEEDED',
   'UNKNOWN']`, `edges (8)`, `reachable: [...]` (all 6
   states), `terminal set: ['FAILED', 'SUCCEEDED']`,
   `UNKNOWN outgoing: ['RECONCILIATION_REQUIRED']`,
   `RECONCILIATION_REQUIRED outgoing: ['FAILED',
   'SUCCEEDED']`, `state definitions: ['CREATED', 'SENT',
   'SUCCEEDED', 'FAILED', 'UNKNOWN',
   'RECONCILIATION_REQUIRED']`, `transition table rows:
   8`, `table edges == diagram edges: True`, `RESULT:
   PASS - 6 states, 8 edges, UNKNOWN/RECONCILIATION_REQUIRED
   non-terminal, terminals SUCCEEDED/FAILED`, exit `0`.

2. Kroki render of every mermaid block (scratch script,
   not committed; POST with a browser `User-Agent` to
   `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/payment-operation-state.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=19531, has <svg: True`, `RESULT: PASS - all
   mermaid blocks rendered via Kroki`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All three checks were re-run after recording these results
in this section and passed again with the same output.

No other tests were run: there is no PaymentOperation
state-machine code in this task (diagram only, block
1.4), so unit/integration/ArchUnit suites are not
applicable and none is claimed as passed.
