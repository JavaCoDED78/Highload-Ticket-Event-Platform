# Booking Creation + `workflow_command_outbox` + Workflow Start — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-03**). The diagram below is derived primarily from
> Technical Specification v2.14 §3.5.1 (durable Booking creation
> and hold), with supporting rules from §3.5.2, §3.5.5, §2.5 and
> `docs/architecture/coding-rules.md` §1–§2, §4, §5. No
> implementation code exists; this file is not evidence of
> implementation. Only durable Booking creation, the `START`
> command in `workflow_command_outbox`, and Workflow start by
> the Command Dispatcher (§3.5.1 steps 1–3) are drawn. The
> diagram ends at Workflow start. Fraud Check, Inventory `hold`
> (steps 4–6), `PAY_REQUESTED`/`PAYMENT_RESULT`, cancel, expiry,
> release, unknown outcomes, 3-D Secure, issuance and recovery
> belong to other block 1.5 tasks and are not drawn (see
> [Unresolved / deferred](#unresolved--deferred)).

## Purpose

Show, in order, the messages of durable Booking creation from
`POST /bookings` to Workflow start, with every operation ID
labelled on the message or `Note` that carries it, and with
each local commit boundary marked. The central done criterion
is shown in commit boundary (a): a **single local transaction**
in Booking creates the Booking in `HOLD_PENDING`, the stable
`reservationId` (before any Inventory call), `bookingId`, the
request hash and the `START` command in
`workflow_command_outbox`. The Command Dispatcher then reads
that durable command under a lease and starts the Temporal
Workflow with `WorkflowId = bookingId` and
`WorkflowIdReusePolicy = REJECT_DUPLICATE`, marking the
command processed only after Temporal confirms. This makes
the durable creation, the outbox → Dispatcher → Workflow
start path, and the two commit boundaries unambiguous for
implementation and architecture review, and shows why
Workflow start closes the crash window between Booking
creation and Inventory reservation (§3.5.1).

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4, both closed), task 1.5-03: Booking creation +
  `workflow_command_outbox` + Workflow start; done criterion:
  commit boundaries are marked.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.5.1 (primary:
  `POST /bookings` with `Idempotency-Key`; Booking in one
  transaction creates `HOLD_PENDING`, saves `reservationId`
  created before any Inventory call, `bookingId`, request
  hash and `START` in `workflow_command_outbox`; Command
  Dispatcher reads the durable `START` and starts the
  Temporal Workflow with `workflowId = bookingId` — a repeat
  with the same Workflow ID creates no second business
  process; `workflow_command_outbox` is the single durable
  channel to Temporal and a command is written in the same
  transaction as the Booking change — direct Signal sending
  from the REST handler after commit is forbidden; minimal
  fields `command_id`, `booking_id`, `workflow_id`,
  `command_type`, per-Booking sequence number, input
  reference, `status`, `attempt_count`, `next_attempt_at`,
  `lease_until`, `dispatched_at`, `last_error`; Dispatcher
  uses lease/conditional update, sends one Booking's
  commands in creation order, marks a record processed only
  after Temporal confirms, and takes over records with an
  expired `lease_until`; for `START`,
  `WorkflowIdReusePolicy = REJECT_DUPLICATE`, and before
  starting the Dispatcher also checks the Booking status —
  a terminal Booking is not started again, and after
  `AlreadyStarted` the command is treated as processed
  after verifying the existing Workflow), §3.5.2
  (`POST /bookings` → `202`, `bookingId`, `statusUrl`; all
  mutating requests take `Idempotency-Key`), §3.5.5
  (stable operation IDs `bookingId`, `reservationId`;
  Workflow start is protected by the durable start-outbox
  and a stable Workflow ID), §2.5 (critical-path
  separation; the purchase path does not depend on
  non-critical projections).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the inventory authority; `reservationId` durably saved
  before the first Inventory call; at-least-once + idempotent
  processing with stable operation IDs and request hashes;
  same key + same hash returns the original result, same key
  + different hash is a conflict), §4 (local transaction
  boundaries; business change and Outbox event in the same
  local transaction; no transaction across a network call),
  §5 (Temporal determinism; side effects in Activities).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-03 in `tools/risks_task_map.json` (unmapped).
  Related entries are cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

One `sequenceDiagram` block, declaring exactly 5
participants, in order: `Client`, `API`, `Booking`,
`Dispatcher`, `Workflow`. No other participant is declared
or auto-created. The diagram uses an enlarged 18px font via
the top-level `fontSize` in the `%%{init}%%` directive.
Every message that carries an operation ID carries that ID
in its text. Commit boundary (a) is marked with a `Note`
and an `activate`/`deactivate` pair at message 2; the
Dispatcher-side commit boundary (b) is marked with the
`Note` over `Dispatcher` at message 7. The Dispatcher
reads the outbox record by `Note`, not by a message, and
there is no direct Signal or Workflow start from the REST
handler after commit (§3.5.1: forbidden). Booking status
shown: `HOLD_PENDING`. The diagram ends at Workflow start.

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Client
    participant API
    participant Booking
    participant Dispatcher
    participant Workflow

    Client->>API: POST /bookings (event, ticket type, quantity, Idempotency-Key)
    API->>Booking: create booking (event, ticket type, quantity, Idempotency-Key)
    activate Booking
    Note over Booking: Commit boundary (a) - ONE local transaction - HOLD_PENDING, bookingId, reservationId created and saved BEFORE any Inventory call, request hash, START in workflow_command_outbox (command_id, booking_id, workflow_id=bookingId, command_type=START, seq, input reference, status, attempt_count, next_attempt_at, lease_until, dispatched_at, last_error) (for GA the same transaction also creates N booking_item_units in PENDING)
    Booking-->>API: 202 (bookingId, reservationId, statusUrl)
    deactivate Booking
    Note over Booking: Duplicate Idempotency-Key - same request hash returns the original result, different hash is a conflict, no extra message
    API-->>Client: 202 (bookingId, statusUrl)

    Note over Dispatcher: Reads START (command_id, bookingId, seq) from workflow_command_outbox under lease/conditional update, checks Booking is not terminal before starting
    Dispatcher->>Workflow: start WorkflowId=bookingId, WorkflowIdReusePolicy=REJECT_DUPLICATE (command_id, bookingId)
    Note over Dispatcher: Commit boundary (b) - marks the command dispatched/processed only after Temporal confirms, on AlreadyStarted verify the existing Workflow and mark processed - a repeated START with the same Workflow ID creates no second business process
    Note over Dispatcher: Lease expiry: a record with an expired lease_until is taken over by another Dispatcher instance / after restart - no recovery messages drawn here
```

## Message order

One row per step of the diagram above, in execution order.
Steps 5 and 7 are `Note`s over `Dispatcher` (not messages);
the Dispatcher reads the outbox record by `Note`, not by a
message. Operation IDs shown in a step are the IDs labelled
on that message or `Note`.

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | Client → API | `POST /bookings` with event, ticket type, quantity and `Idempotency-Key` | No operation ID yet. |
| 2 | API → Booking | Create booking (same payload + `Idempotency-Key`) | Commit boundary (a): `HOLD_PENDING`, `bookingId`, `reservationId` (created and saved before any Inventory call), request hash, `START` in `workflow_command_outbox` (`command_id`, `booking_id`, `workflow_id = bookingId`, `command_type = START`, `seq`, input reference, `status`, `attempt_count`, `next_attempt_at`, `lease_until`, `dispatched_at`, `last_error`). For GA the same transaction also creates `N` `booking_item_units` in `PENDING`. |
| 3 | Booking → API | `202` with `bookingId`, `reservationId`, `statusUrl` | Async; the client polls `GET /bookings/{id}`. |
| 4 | API → Client | `202` with `bookingId`, `statusUrl` | — |
| 5 | — (`Note` over Dispatcher) | Reads `START` from `workflow_command_outbox` under lease/conditional update; checks Booking is not terminal before starting | `command_id`, `bookingId`, `seq`. |
| 6 | Dispatcher → Workflow | Start with `WorkflowId = bookingId`, `WorkflowIdReusePolicy = REJECT_DUPLICATE` | `command_id`, `bookingId`. |
| 7 | — (`Note` over Dispatcher) | Commit boundary (b): marks the command dispatched/processed only after Temporal confirms; on `AlreadyStarted`, verify the existing Workflow and mark processed | `command_id`, `bookingId`. A repeated `START` with the same Workflow ID creates no second business process. |

## Commit boundaries

Each boundary is a local transaction in the owning module
or a local record update. No transaction spans a PSP,
network or cross-module call. Exactly two boundaries are
drawn.

| Boundary | Owner | Committed atomically | Diagram mark |
|---|---|---|---|
| (a) Booking create | Booking | ONE local transaction: `HOLD_PENDING`, `bookingId`, stable `reservationId` (created and saved BEFORE any Inventory call), request hash, and `START` command in `workflow_command_outbox` (`command_id`, `booking_id`, `workflow_id = bookingId`, `command_type = START`, `seq`, input reference, `status`, `attempt_count`, `next_attempt_at`, `lease_until`, `dispatched_at`, `last_error`). For GA the same transaction also creates `N` `booking_item_units` in `PENDING` (detail belongs to task 1.5-02). | `Note` + `activate`/`deactivate` at message 2. |
| (b) Dispatch confirmation | Booking (command-record update) | Booking-owned command-record update, NOT a transaction spanning Temporal: the `START` record is marked dispatched/processed only after Temporal confirms (or after `AlreadyStarted` verification); lease/conditional update, per-Booking creation order. No transaction spans the Dispatcher → Temporal call. | `Note` over `Dispatcher` at message 7. |

Recovery paths are documented in [Recovery paths](#recovery-paths) below; no recovery path is drawn in the diagram.

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.5.1, §3.5.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Booking create | After the Booking commit, before the Dispatcher reads `START` (step 5). | Command Dispatcher reads `workflow_command_outbox` under lease/conditional update; an expired `lease_until` is taken over after restart; the record is marked processed only after Temporal confirms, or after `AlreadyStarted` verification for `WorkflowId = bookingId`. | `reservationId` is durable before any Inventory call; no second `START` and no second business process (`REJECT_DUPLICATE`). A crash before this commit leaves no durable intent, so the client retries `POST /bookings` with the same `Idempotency-Key` and request hash. |
| (b) Dispatch confirmation | After Temporal starts the Workflow but before the command record is marked dispatched/processed (step 7). | Command Dispatcher re-reads the unmarked record under lease/conditional update and, on `AlreadyStarted`, verifies the existing Workflow and marks the record processed instead of starting a second one. | One Workflow per `bookingId`; the dispatch mark is written only after Temporal confirmation. |
## Invariants preserved

- `reservationId` is durably saved in boundary (a) before
  the first Inventory call and is unchanged on every retry
  (§3.5.1, §3.5.5, coding-rules §1–§2).
- The `START` command is recorded in `workflow_command_outbox`
  in the same transaction as the Booking change (§3.5.1,
  coding-rules §4).
- No direct Signal or Workflow start is sent from the REST
  handler after commit; the Dispatcher starts the Workflow
  from the durable outbox record (§3.5.1).
- A duplicate `START` with the same Workflow ID creates no
  second business process: `WorkflowId = bookingId` with
  `WorkflowIdReusePolicy = REJECT_DUPLICATE`, and a
  terminal Booking is not started again (§3.5.1).
- The command record is marked processed only after
  Temporal confirms (or after `AlreadyStarted`
  verification), under lease/conditional update (§3.5.1).
- Workflow start is what closes the crash window between
  Booking creation and Inventory reservation (§3.5.1).
- A duplicate `Idempotency-Key` with the same request hash
  returns the original result; a different hash is a
  conflict (coding-rules §2) — stated as a `Note` only.

## Unresolved / deferred

This diagram decides nothing that is still open. The
following are cited only, marked `OPEN — OQ-<nn>`; their
owners and closing gates are in `docs/architecture/risks.md`.
No register entry is mapped for 1.5-03 in
`tools/risks_task_map.json`.

- `OPEN — OQ-11` — guard for `HOLD_PENDING → FAILED`: which
  definitive hold/fraud refusals terminate the booking
  versus retry/reconcile by `reservationId`. Not reached:
  this diagram ends at Workflow start, before Fraud Check
  and `hold` (§3.5.1 steps 4–6).
- `OPEN — OQ-12` — terminal state after completed
  compensation. Not reached on this path.
- `OPEN — OQ-13` — race precedence for pay / cancel /
  expiry / confirmation. No competing command is drawn.
- Fraud Check and Inventory `hold` (§3.5.1 steps 4–6):
  tasks 1.5-01 / 1.5-02, deferred and not drawn here.
- `PAY_REQUESTED` / `PAYMENT_RESULT` and the payment
  result return path: task 1.5-04, deferred and not drawn
  here.
- GA `booking_item_units` creation detail: task 1.5-02;
  only the parenthetical in boundary (a) is shown here.
- Recovery after a crash at each commit boundary: see [Recovery paths](#recovery-paths).

## Verification

Verification was run in the `wt/1.5-03` worktree for this
task (1.5-03, new file only). The exact commands and observed
results are recorded below.

1. Kroki render of every fenced `mermaid` block (1), POST to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/booking-creation-workflow-start.md
   ```

   Observed: `mermaid blocks: 1`; the block's first line is
   the exact init directive `%%{init: {"fontSize": 18}}%%`
   and its second line is `sequenceDiagram`. `block 1: HTTP
   200, bytes=30873, has <svg: True`, `RESULT: PASS`, exit
   `0`. (First run returned HTTP 400: a `;` inside `Note`
   text breaks the Mermaid parser; the three affected
   `Note` lines were reworded without `;` and the block then
   rendered.)

2. Structural check (scratch script, not committed):

   ```bash
   python3 <scratch>/verify_1503.py docs/diagrams/booking-creation-workflow-start.md
   ```

   Observed: `declared (5): ['Client', 'API', 'Booking',
   'Dispatcher', 'Workflow'], declared==expected: True`,
   `edges (5)` in order `Client -> API` (`POST /bookings`),
   `API -> Booking` (`create booking`), `Booking -> API`
   (`202`), `API -> Client` (`202`), `Dispatcher ->
   Workflow` (`start WorkflowId=bookingId`,
   `WorkflowIdReusePolicy=REJECT_DUPLICATE`);
   `used==declared set: True`, `forbidden edges: []` (no
   `API -> Workflow`, `API -> Dispatcher`, `Client ->
   Booking`, `Dispatcher -> Booking`, `Workflow ->
   Booking`); all order checks `True`; `command_id`,
   `bookingId`, `reservationId`, `REJECT_DUPLICATE`,
   `WorkflowId=bookingId`, `lease` and `AlreadyStarted`
   present; `boundary (a) Note present: True`; `Note over
   Dispatcher count: 3`; `commit boundary table rows
   (a)/(b): 2`; `RESULT: PASS`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

No other tests were run: there is no Booking/outbox code in
this task (diagram only, block 1.5), so unit/integration/
ArchUnit suites are not applicable and none is claimed as
passed.
