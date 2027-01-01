# 3-D Secure Browser Return Without Confirmation — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-09**). Done criterion: the booking is not
> `CONFIRMED` on this path. The diagram below is derived
> primarily from Technical Specification v2.14 §3.5.3 steps
> 4–5 and §3.6.2 (3-D Secure / SCA), with supporting rules
> from §3.5.2, §5.1 and §18 scenario 23, and
> `docs/architecture/coding-rules.md` §1–§2. No
> implementation code exists; this file is not evidence of
> implementation. The PSP requires a 3-D Secure challenge,
> Payment stores `REQUIRES_ACTION`, and the client is
> redirected through `actionUrl`. The browser then returns —
> possibly to a success page — but that return is UX only
> and is not proof of payment. A re-read after the return
> still shows `REQUIRES_ACTION`, the hold is still `HELD`,
> and the booking is **not `CONFIRMED`**. Only a verified
> webhook or a server-to-server status inquiry is the
> source of truth, and neither is drawn as a success
> message here.

## Purpose

Show, in order, how a 3-D Secure browser return leaves
the booking unconfirmed. Workflow authorizes once; the
PSP answers `REQUIRES_ACTION`; Payment records the
action deadline and challenge id and Workflow waits.
The client reads the stored status, receives only a safe
`actionUrl`, completes the external browser challenge,
and returns. The return writes nothing and causes no
state transition. A re-read after the return returns
Payment's currently stored state only — still
`REQUIRES_ACTION`, no trustworthy result yet — so the
booking is not `CONFIRMED` and the hold is still
`HELD`. The diagram makes the single commit boundary
unambiguous: one local Payment transaction recording
`REQUIRES_ACTION` with its deadline and challenge id.
The status reads and the browser challenge/return are
not commit boundaries. No transaction spans any message.

### Orchestrator pin decisions

The decisions below are Orchestrator pin decisions for
task 1.5-09, labelled as such; they are not quoted from
the specification:

- **D1.** Exactly one `sequenceDiagram` block, exactly
  5 participants in order: `Client`, `API`, `Workflow`,
  `Payment`, `PSP`. No other participant is declared or
  auto-created. The trustworthy confirmation path
  (signed webhook / Payment status inquiry to the PSP)
  is `Note` / prose only, fenced to
  `purchase-reserved-seating.md` Phase 2 and 1.5-04.
- **D2.** Exactly one authorize to the PSP, one
  `authorizeOperationId`. The browser challenge, the
  return, and both status reads create no new authorize.
  A repeat callback/challenge creates no new authorize
  (§3.6.2).
- **D3.** The browser return is not proof (§3.5.3 step
  5, §3.6.2). `getPaymentStatus` reads return only
  Payment's currently stored state; they do not query
  the PSP. `CONFIRMED` appears only as the negated
  invariant (`NOT CONFIRMED`), never as a message
  effect or state assignment on this path.
- **D4.** Payment stores `REQUIRES_ACTION`, the action
  deadline — the minimum of the challenge deadline and
  `hold_expires_at` — and the PSP challenge id
  (§3.6.2). The same hold TTL applies; no extension in
  MVP (§3.5.3 TTL paragraph).
- **D5.** Exactly one commit boundary: the Payment
  transaction recording `REQUIRES_ACTION`, deadline and
  challenge id. No transaction spans any message; the
  browser challenge and return write nothing.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on
  blocks 1.3 and 1.4, both closed), task 1.5-09:
  3-D Secure, browser return without confirmation; done
  criterion: Booking is not `CONFIRMED`.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.5.3 steps
  4–5 (primary: PSP requires 3-D Secure, Payment moves
  to `REQUIRES_ACTION`, the client gets a safe
  `actionUrl` without PSP secrets and Workflow waits;
  the browser return is not proof of successful payment
  — the source of truth is a verified PSP webhook or a
  server-to-server status inquiry), §3.5.3 TTL paragraph
  (3-D Secure uses the same hold TTL; no extension in
  MVP; extending the TTL is a separate business
  decision and ADR), §3.6.2 (Payment stores
  `REQUIRES_ACTION`, the action deadline and the PSP
  challenge id; the client gets only a safe URL /
  redirect metadata; the return URL is UX only and for
  re-reading status; a trustworthy result arrives via
  signed webhook or server-to-server inquiry; a repeat
  callback/challenge creates no new authorize; the
  action deadline is the minimum of the PSP challenge
  deadline and `hold_expires_at`), §3.5.2 (`GET
  /payments/{id}` returns `actionUrl` / redirect
  metadata only at `REQUIRES_ACTION`), §5.1 /
  [docs/diagrams/booking-state.md](booking-state.md)
  (`PAYMENT_PENDING -> REQUIRES_ACTION`; only a verified
  webhook or status inquiry returns to
  `PAYMENT_PENDING`; `CONFIRMED` only after confirmed
  capture, `SOLD` and issuance of every order unit),
  §18 scenario 23 (user returns from a 3-D Secure
  success page but the PSP webhook/status has not yet
  confirmed payment — Booking does not become
  `CONFIRMED`), §21.7 (3-D Secure does not confirm
  payment on browser return alone).
- [docs/diagrams/unknown-capture.md](unknown-capture.md)
  and
  [docs/diagrams/unknown-authorize-late-void.md](unknown-authorize-late-void.md)
  — structure, `Note`-only commit-boundary style and
  status-inquiry precedent (supporting only).
- [docs/diagrams/purchase-reserved-seating.md](purchase-reserved-seating.md)
  — Phase 2 payment-result relay chain (supporting
  only; the relay chain is not drawn here).
- `docs/architecture/coding-rules.md` — §1–§2 (unknown
  outcome is not failure; `CONFIRMED` only after
  confirmed capture, `SOLD` and issuance; the critical
  path does not depend on browser-side signals), §4
  (local transactions only; no transaction across a
  call).
- `docs/architecture/risks.md` — no register entry is
  mapped for 1.5-09 in `tools/risks_task_map.json`
  (unmapped). Related entry OQ-05 is cited, not
  decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Exactly one `sequenceDiagram` block, declaring exactly
5 participants, in order: `Client`, `API`, `Workflow`,
`Payment`, `PSP`. No other participant is declared or
auto-created. The block uses an enlarged 18px font via
the top-level `fontSize` in the `%%{init}%%` directive,
as the first line, followed by `sequenceDiagram`.
`Note` texts carry only the key fact and stay at or
under 140 characters; exhaustive detail stays in the
Message order and Commit boundaries tables below. No
transaction spans any message.

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Client
    participant API
    participant Workflow
    participant Payment
    participant PSP

    Note over Workflow,Payment: Precondition: Booking HELD, pay intent recorded, hold valid, Workflow waits for Payment
    Workflow->>Payment: authorize (authorizeOperationId)
    Payment->>PSP: authorize (authorizeOperationId)
    PSP-->>Payment: REQUIRES_ACTION - challenge required (authorizeOperationId)
    Note over Payment: Payment stores REQUIRES_ACTION, deadline = min(challenge deadline, hold_expires_at), challenge id
    Client->>API: GET /payments/{id} - status read
    API->>Payment: getPaymentStatus (paymentId)
    Payment-->>API: REQUIRES_ACTION + actionUrl / redirect metadata only, no PSP secrets (paymentId)
    API-->>Client: REQUIRES_ACTION + actionUrl
    Client->>PSP: browser challenge via actionUrl (external redirect, no operation ID, no new authorize)
    PSP-->>Client: return URL (browser return, possibly a success page - UX only, NOT proof)
    Note over Client,PSP: Return is not proof, truth is verified webhook or server-to-server status inquiry only
    Client->>API: GET /payments/{id} - re-read after return
    API->>Payment: getPaymentStatus (paymentId)
    Payment-->>API: still REQUIRES_ACTION / unconfirmed - no trustworthy result yet (paymentId)
    API-->>Client: still REQUIRES_ACTION - Booking NOT CONFIRMED, hold still HELD
    Note over Workflow: Workflow still waits for Payment, browser return causes no state transition
```

## Message order

One row per numbered step, in execution order. `Note`
rows are marked as `Note`. Operation IDs shown in a
step are the IDs labelled on that message or `Note`.
Step 0 is the precondition `Note`; steps 1–16 follow
the diagram top to bottom.

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 0 | — (`Note` over Workflow, Payment) | Precondition: Booking `HELD`, pay intent already recorded (fenced to 1.5-03), hold still valid, Workflow created the Payment operation and waits | `reservationId`, `paymentId`, `authorizeOperationId`. |
| 1 | Workflow → Payment | `authorize` | `authorizeOperationId`. |
| 2 | Payment → PSP | `authorize` | `authorizeOperationId`. |
| 3 | PSP → Payment | `REQUIRES_ACTION` — challenge required | `authorizeOperationId`. |
| 4 | — (`Note` over Payment) | Payment stores `REQUIRES_ACTION`, action deadline = min(challenge deadline, `hold_expires_at`), challenge id; Workflow waits for Payment | `authorizeOperationId`, `paymentId`. |
| 5 | Client → API | `GET /payments/{id}` — status read | `paymentId`. |
| 6 | API → Payment | `getPaymentStatus` — returns Payment's currently stored state only; does not query the PSP | `paymentId`. |
| 7 | Payment → API | `REQUIRES_ACTION` + `actionUrl` / redirect metadata only, no PSP secrets | `paymentId`. |
| 8 | API → Client | `REQUIRES_ACTION` + `actionUrl` | `paymentId`. |
| 9 | Client → PSP | Browser challenge via `actionUrl` — external redirect; no operation ID, no new authorize | — (no operation ID). |
| 10 | PSP → Client | Return URL — browser return, possibly a success page; UX only, NOT proof | — (no operation ID). |
| 11 | — (`Note` over Client, PSP) | Return is not proof; source of truth is a verified webhook or server-to-server status inquiry (neither drawn as a success message here) | `authorizeOperationId`. |
| 12 | Client → API | `GET /payments/{id}` — re-read after return | `paymentId`. |
| 13 | API → Payment | `getPaymentStatus` — returns Payment's currently stored state only; does not query the PSP | `paymentId`. |
| 14 | Payment → API | Still `REQUIRES_ACTION` / unconfirmed — no trustworthy result yet | `paymentId`. |
| 15 | API → Client | Still `REQUIRES_ACTION` — Booking NOT `CONFIRMED`, hold still `HELD` | `paymentId`. |
| 16 | — (`Note` over Workflow) | Workflow still waits for Payment; browser return causes no state transition | `authorizeOperationId`. |

The diagram draws exactly 13 messages and 4 `Note`s
(including the precondition). Exactly one authorize
reaches the PSP (one `authorizeOperationId`, two hops
— steps 1–2). The return (step 10) and the re-read
(steps 12–15) create no new authorize. There is no
webhook message, no `PSP -> API` edge, and no
`Client -> Payment`, `Client -> Workflow`,
`PSP -> Workflow`, `Payment -> Client` or
`Workflow -> API` edge. No state transition is drawn
after step 3; only the negated `NOT CONFIRMED`
invariant appears, at step 15.

## Commit boundaries

Each boundary is a local transaction in the owning
module. No transaction spans any message. Exactly one
commit boundary is drawn.

| Boundary | Step | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Payment `REQUIRES_ACTION` transaction | 3–4 | Payment | ONE local transaction: `REQUIRES_ACTION`, action deadline = min(challenge deadline, `hold_expires_at`), PSP challenge id | `Note` over `Payment` at step 4. |

The status reads (steps 5–8 and 12–15) are not commit
boundaries. The browser challenge (step 9) and the
return (step 10) write nothing. No other state
transition is committed in this diagram; Workflow
still waits for Payment at step 16.

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.5.2, §3.5.3, §3.6.1, §3.6.2.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Payment `REQUIRES_ACTION` transaction | After the Payment commit, before the status reads (steps 5–8). | Payment serves the stored `REQUIRES_ACTION` state and `actionUrl` from its durable record; `getPaymentStatus` returns the stored state only and does not query the PSP. The Workflow keeps waiting for Payment; only a verified webhook or a server-to-server status inquiry by `authorizeOperationId` can resolve the operation. | The browser return (step 10) writes nothing and creates no new authorize; the Booking is not `CONFIRMED` and the hold stays `HELD` until a trustworthy result. |
## Invariants preserved

- The browser return is not proof of successful
  payment (§3.5.3 step 5, §3.6.2, §18 scenario 23,
  §21.7). Only a verified webhook or a server-to-server
  status inquiry is the source of truth.
- `CONFIRMED` only after confirmed capture, `SOLD` and
  issuance of every order unit (§3.5.3 steps 8–9,
  §5.1). On this path the booking is not `CONFIRMED`
  and the hold is still `HELD`.
- Exactly one authorize operation: a repeat
  callback/challenge or a re-read creates no new
  authorize (§3.6.2, §3.5.5); retries reuse the same
  `authorizeOperationId`.
- `GET /payments/{id}` exposes `actionUrl` / redirect
  metadata only at `REQUIRES_ACTION`, without PSP
  secrets (§3.5.2, §3.6.2).
- The action deadline is the minimum of the challenge
  deadline and `hold_expires_at` (§3.6.2); 3-D Secure
  uses the same hold TTL, with no extension in MVP
  (§3.5.3 TTL paragraph).
- `REQUIRES_ACTION` returns to `PAYMENT_PENDING` only
  on a verified webhook or status inquiry
  (§5.1, [booking-state.md](booking-state.md)).
- Each boundary is a local transaction in the owning
  module; no transaction spans a message
  (coding-rules §4).

## Unresolved / deferred

This diagram decides nothing that is still open. The
following are cited only; their owners and closing
gates are in `docs/architecture/risks.md`. No register
entry is mapped for 1.5-09 in
`tools/risks_task_map.json` (unmapped).

- `OPEN — OQ-05` — real PSP: authorize/capture, 3-D
  Secure, idempotency, status inquiry, webhook signing,
  refund and settlement files. Cited, not decided: the
  `REQUIRES_ACTION` / `actionUrl` / deadline behaviour
  here is the emulator-level contract from
  §3.5.2/§3.5.3/§3.6.2 only.
- TTL extension for a 3-D Secure challenge: deferred
  per §3.5.3 — a separate business decision and ADR,
  not implicit behaviour. No `OQ-<nn>` entry is
  assigned to it in `docs/architecture/risks.md`; this
  diagram draws no extension.
- Fenced to sibling tasks, not drawn here: challenge
  after expiry → `VOID` (1.5-10), unknown authorize /
  deadline → `UNKNOWN` / `EXPIRED` (1.5-07),
  payment-result relay (1.5-04), and the happy path
  (`purchase-reserved-seating.md`).
- Beyond those fences, **none deferred**: no new
  deferral is introduced by this diagram.

## Verification

Verification was run in the `wt/1.5-09` worktree for
this task (1.5-09, new file only). The exact commands
and observed results are recorded below after the run.

1. Structural check plus Kroki render (scratch script,
   not committed), POSTing the fenced `mermaid` block
   to `https://kroki.io/mermaid/svg` with a browser
   `User-Agent`:

   ```bash
   python3 <scratch>/verify_1509.py docs/diagrams/3ds-browser-return-no-confirmation.md
   ```

   Observed: `mermaid blocks: 1`; the block starts with
   the exact init directive `%%{init: {"fontSize": 18}}%%`,
   second line `sequenceDiagram`. `declared: ['Client',
   'API', 'Workflow', 'Payment', 'PSP']`, `used: ['API',
   'Client', 'PSP', 'Payment', 'Workflow']` — declared
   == used. Messages in order: `Workflow->>Payment:
   authorize (authorizeOperationId)`, `Payment->>PSP:
   authorize (authorizeOperationId)`, `PSP-->>Payment:
   REQUIRES_ACTION - challenge required
   (authorizeOperationId)`, `Client->>API: GET
   /payments/{id} - status read`, `API->>Payment:
   getPaymentStatus (paymentId)`, `Payment-->>API:
   REQUIRES_ACTION + actionUrl / redirect metadata only,
   no PSP secrets (paymentId)`, `API-->>Client:
   REQUIRES_ACTION + actionUrl`, `Client->>PSP: browser
   challenge via actionUrl (external redirect, no
   operation ID, no new authorize)`, `PSP-->>Client:
   return URL (browser return, possibly a success page -
   UX only, NOT proof)`, `Client->>API: GET
   /payments/{id} - re-read after return`,
   `API->>Payment: getPaymentStatus (paymentId)`,
   `Payment-->>API: still REQUIRES_ACTION / unconfirmed -
   no trustworthy result yet (paymentId)`,
   `API-->>Client: still REQUIRES_ACTION - Booking NOT
   CONFIRMED, hold still HELD` — 13 messages / 4 Notes,
   exactly one `Payment ->> PSP` authorize, forbidden
   edges absent, no bare `CONFIRMED` message, no
   `capture` / `allocate` / `confirmSold` / `SOLD` /
   issuance token in the diagram or Message order table.
   `note lengths: [87, 97, 86, 75]`, all `<= 140`. Kroki:
   `Kroki: HTTP 200, bytes=33326, has <svg: True`; all
   key labels present (`Client`, `API`, `Workflow`,
   `Payment`, `PSP`, `REQUIRES_ACTION`,
   `authorizeOperationId`, `actionUrl`, `NOT CONFIRMED`);
   `KROKI: PASS`; `RESULT: PASS`; exit `0`. (One initial
   probe run failed on probe-side issues only: the
   `CONFIRMED` check false-positive on `NOT
   \`CONFIRMED\`` in the Message order table and on an
   explanatory prose sentence below the table; the probe
   was tightened and the prose reworded to use only the
   negated form, then the run above passed.)

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

No other tests were run: there is no Payment/Booking
code in this task (diagram only, block 1.5), so
unit/integration/ArchUnit suites are not applicable
and none is claimed as passed.
