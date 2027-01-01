# Payment Result via Relay → Booking Inbox → Command Outbox → Signal — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-04**). The diagram below is derived primarily from
> Technical Specification v2.14 §2.5 (payment result return path,
> steps 1–4), with supporting rules from §3.5.1, §7.5, §2.4 and
> `docs/architecture/coding-rules.md` §1–§2, §4. No
> implementation code exists; this file is not evidence of
> implementation. Only the return path `outbox_events` → polling
> relay → Booking inbox → `workflow_command_outbox` →
> `PAYMENT_RESULT` Signal is drawn. The diagram ends at the
> Signal; what the Workflow does with `PAYMENT_RESULT` (confirm
> `SOLD`, issuance, `CONFIRMED`) belongs to other block 1.5
> tasks and is not drawn (see
> [Unresolved / deferred](#unresolved--deferred)).

## Purpose

Show, in order, the messages of the payment result return path
from Payment's local state change to the `PAYMENT_RESULT`
Signal, with every operation ID labelled on the message or
`Note` that carries it, and with each local commit boundary
marked. The central done criterion is shown in commit
boundaries (a) and (b): a **single local transaction** in
Payment writes the state change and the event in Payment's
own-schema `outbox_events`, and a **single local transaction**
in Booking writes the inbox record by `eventId` and the
`PAYMENT_RESULT` command in `workflow_command_outbox`. The
Command Dispatcher then reads that durable command under a
lease and sends the Signal to the Workflow, marking the
record processed only after Temporal confirms. This makes the
return path with no `Payment → Booking` dependency, and the
three commit boundaries, unambiguous for implementation and
architecture review.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4, both closed), task 1.5-04: payment result via
  relay → booking inbox → command outbox → Signal; done
  criterion: matches §2.5.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §2.5 (primary:
  payment result returns to Booking without a
  `Payment → Booking` dependency — 1. Payment changes state
  and writes the event in its own-schema `outbox_events` in
  one transaction; 2. polling relay in the Worker reads the
  event and passes it to the Booking entry adapter; 3.
  Booking idempotently, by inbox on `eventId`, writes the
  `PAYMENT_RESULT` command in `workflow_command_outbox`; 4.
  Command Dispatcher sends the Signal to the Workflow. The
  relay binds modules at Worker wiring level, is mandatory in
  MVP, and is not moved to Kafka after CDC is connected),
  §3.5.1 (`workflow_command_outbox` is the single durable
  channel to Temporal; a command is written in the same
  transaction as the Booking change; direct Signal sending
  from a handler after commit is forbidden; minimal fields
  `command_id`, `booking_id`, `workflow_id`, `command_type`,
  per-Booking sequence number, input reference, `status`,
  `attempt_count`, `next_attempt_at`, `lease_until`,
  `dispatched_at`, `last_error`; Dispatcher uses
  lease/conditional update, sends one Booking's commands in
  creation order, marks a record processed only after
  Temporal confirms, and the Workflow drops a duplicate
  Signal by `command_id`), §7.5 (inbox: insert `eventId`
  with a unique constraint in a transaction, a duplicate
  finishes without a repeated effect, the business change in
  the same transaction), §2.4 (at-least-once delivery for
  the Outbox relay; every consumer must be idempotent; no
  end-to-end exactly-once guarantee is claimed), §12 line
  1217 (polling relay with `FOR UPDATE SKIP LOCKED` is
  mandatory already in MVP for Payment events; relay
  progress is stored separately from the CDC position).
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the authoritative source; at-least-once + idempotent
  processing with stable operation IDs and request hashes),
  §4 (local transaction boundaries; business change and
  Outbox event in the same local transaction; no
  transaction across a network call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-04 in `tools/risks_task_map.json` (unmapped).
  Related entries are cited, not decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

One `sequenceDiagram` block, declaring exactly 5
participants, in order: `Payment`, `Relay`, `Booking`,
`Dispatcher`, `Workflow`. No other participant is declared
or auto-created. The diagram uses an enlarged 18px font via
the top-level `fontSize` in the `%%{init}%%` directive.
Every external-effect message carries its IDs in its text:
message 3 carries `eventId`, message 6 carries `command_id`
and `bookingId`. Commit boundaries (a) and (b) are marked
with `Note`s; commit boundary (b) is paired with an
`activate`/`deactivate` at message 4. The Relay and the
Dispatcher read their durable records by `Note`, not by a
message. `Note` texts carry only the boundary/owner and the
key fact; the full field lists stay in the Message order and
Commit boundaries tables below. The diagram ends at the Signal; no Booking status
transition is drawn.

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Payment
    participant Relay
    participant Booking
    participant Dispatcher
    participant Workflow

    Note over Payment: Commit boundary (a) - ONE local transaction in Payment: state change + event in own-schema outbox_events
    Note over Relay: Polling relay in Worker wiring - reads Payment outbox_events with FOR UPDATE SKIP LOCKED
    Relay->>Booking: deliver payment result event (eventId, eventType, payload)
    activate Booking
    Note over Booking: Commit boundary (b) - ONE local transaction: inbox by eventId + PAYMENT_RESULT in workflow_command_outbox
    deactivate Booking
    Note over Dispatcher: Reads PAYMENT_RESULT from workflow_command_outbox under lease, per-Booking creation order
    Dispatcher->>Workflow: Signal PAYMENT_RESULT (command_id, booking_id, workflow_id=bookingId)
    Note over Dispatcher: Commit boundary (c) - mark processed only after Temporal confirms, duplicate Signal dropped by command_id
```

## Message order

One row per step of the diagram above, in execution order.
Steps 1, 2, 4, 5 and 7 are `Note`s (not messages); the
Relay and the Dispatcher read their durable records by
`Note`, not by a message. Operation IDs shown in a step are
the IDs labelled on that message or `Note`.

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Payment) | Commit boundary (a): Payment state change plus event in Payment's own-schema `outbox_events` in ONE local transaction | `eventId`, `eventType`, `schemaVersion`, aggregate fields, `occurredAt`. |
| 2 | — (`Note` over Relay) | Polling relay in Worker wiring reads the event from Payment `outbox_events` with `FOR UPDATE SKIP LOCKED` | `eventId`, `eventType`. |
| 3 | Relay → Booking | Deliver payment result event | `eventId`, `eventType`, payload. |
| 4 | — (`Note` over Booking) | Commit boundary (b): inbox insert by `eventId` with unique constraint (duplicate `eventId` = no repeated effect) plus `PAYMENT_RESULT` command in `workflow_command_outbox` in ONE local transaction | `command_id`, `booking_id`, `workflow_id = bookingId`, `command_type = PAYMENT_RESULT`, per-Booking sequence number, input reference, `status`, `attempt_count`, `next_attempt_at`, `lease_until`, `dispatched_at`, `last_error`. |
| 5 | — (`Note` over Dispatcher) | Reads `PAYMENT_RESULT` from `workflow_command_outbox` under lease/conditional update, in per-Booking creation order | `command_id`, `bookingId`. |
| 6 | Dispatcher → Workflow | Signal `PAYMENT_RESULT` | `command_id`, `booking_id`, `workflow_id = bookingId`. |
| 7 | — (`Note` over Dispatcher) | Commit boundary (c): record marked dispatched/processed only after Temporal confirms; Workflow drops a duplicate Signal by `command_id` | `command_id`, `bookingId`. No transaction spans the Dispatcher → Temporal call. |

## Commit boundaries

Each boundary is a local transaction in the owning module
or a local record update. No transaction spans a PSP,
network or cross-module call. Exactly three boundaries are
drawn.

| Boundary | Owner | Committed atomically | Diagram mark |
|---|---|---|---|
| (a) Payment state change + outbox event | Payment | ONE local transaction: state change plus event in Payment's own-schema `outbox_events` (`eventId`, `eventType`, `schemaVersion`, aggregate fields, `occurredAt`). | `Note` over `Payment` at message 1. |
| (b) Booking inbox + command outbox | Booking | ONE local transaction: inbox insert by `eventId` with unique constraint (duplicate `eventId` = no repeated effect) plus the `PAYMENT_RESULT` command in `workflow_command_outbox` (`command_id`, `booking_id`, `workflow_id = bookingId`, `command_type = PAYMENT_RESULT`, per-Booking sequence number, input reference, `status`, `attempt_count`, `next_attempt_at`, `lease_until`, `dispatched_at`, `last_error`). | `Note` + `activate`/`deactivate` at message 4. |
| (c) Dispatch confirmation | Booking (command-record update) | Booking-owned command-record update, NOT a transaction spanning Temporal: the `PAYMENT_RESULT` record is marked dispatched/processed only after Temporal confirms; the Workflow drops a duplicate Signal by `command_id`; lease/conditional update, per-Booking creation order. No transaction spans the Dispatcher → Temporal call. | `Note` over `Dispatcher` at message 7. |

Recovery paths are documented in [Recovery paths](#recovery-paths) below; no recovery path is drawn in the diagram.

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §3.5.1, §3.5.5, §2.5.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Payment state change + outbox event | After the Payment commit, before the Relay polls `outbox_events` (step 2). | Relay re-polls Payment `outbox_events` with `FOR UPDATE SKIP LOCKED` until it delivers the event by `eventId`. | The state change and its outbox event survive together; the event is not lost and is not duplicated by re-polling. |
| (b) Booking inbox + command outbox | After the Booking commit, before the Dispatcher reads `PAYMENT_RESULT` (step 5). | Command Dispatcher lease/conditional update with expired-`lease_until` takeover after restart; the Booking inbox unique constraint on `eventId` rejects a duplicate delivery before any second command is created. | One inbox record and one `PAYMENT_RESULT` command per `eventId`; no repeated effect. |
| (c) Dispatch confirmation | After the Dispatcher signals the Workflow but before the record is marked dispatched/processed (step 7). | Command Dispatcher re-reads the unmarked record under lease/conditional update and re-signals; the Workflow drops a repeated Signal by `command_id`. | The record is marked processed only after Temporal confirms; no second `PAYMENT_RESULT` effect. |
## Invariants preserved

- No `Payment → Booking` dependency: the return path is
  `outbox_events` → relay → Booking inbox →
  `workflow_command_outbox` → Signal only (§2.5).
- The `PAYMENT_RESULT` command is written in
  `workflow_command_outbox` in the same transaction as the
  Booking change (§3.5.1, coding-rules §4).
- At-least-once + idempotent, never exactly-once: the
  inbox insert by `eventId` with a unique constraint makes
  a duplicate delivery finish without a repeated effect
  (§7.5), and the Workflow drops a duplicate Signal by
  `command_id` (§3.5.1, §2.4).
- Each boundary is a local transaction in the owning
  module; no transaction spans a network call
  (coding-rules §4).
- The relay is mandatory in MVP and is not moved to Kafka
  after CDC (§2.5).
- The command record is marked processed only after
  Temporal confirms, under lease/conditional update, in
  per-Booking creation order (§3.5.1).
- No direct Signal is sent from a handler after commit;
  the Dispatcher sends the Signal from the durable
  `workflow_command_outbox` record (§3.5.1).

## Unresolved / deferred

This diagram decides nothing that is still open. The
following are cited only, marked `OPEN — OQ-<nn>` or `R-<nn>`;
their owners and closing gates are in
`docs/architecture/risks.md`. No register entry is mapped
for 1.5-04 in `tools/risks_task_map.json`.

- `OPEN — OQ-05` — real PSP behaviour (authorize/capture,
  3-D Secure, idempotency, status inquiry, webhook signing,
  refund, settlement files, spec §20.5). The payment
  result event itself is abstracted here; its production
  by a real PSP is not decided by this diagram.
- `R-06` — silent stall of the Payment relay or command
  dispatcher (process alive but not progressing). Lag/age
  metrics and alerts are owned by sprints 5.9 / 4.10; no
  metrics or alerts are drawn here.
- Fenced to sibling tasks, not drawn here: happy path
  (1.5-01 / 1.5-02), `START` (1.5-03), races / unknown
  outcomes / 3-D Secure (1.5-05 … 1.5-09). Recovery paths are
  documented in [Recovery paths](#recovery-paths). What the Workflow does with `PAYMENT_RESULT`
  belongs to the sibling tasks.
- Beyond those fences, **none deferred**: no new
  deferral is introduced by this diagram.

## Verification

Verification was run in the `wt/1.5-04` worktree for this
task (1.5-04, new file only). The exact commands and observed
results are recorded below.

1. Kroki render of every fenced `mermaid` block (1), POST to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/payment-result-relay.md
   ```

   Observed: `mermaid blocks: 1`; the block's first line is
   the exact init directive `%%{init: {"fontSize": 18}}%%`
   and its second line is `sequenceDiagram`. `block 1: HTTP
   200, bytes=29423, has <svg: True`, `RESULT: PASS`, exit
   `0`.

2. Structural check (scratch script, not committed):

   ```bash
   python3 <scratch>/verify_1504.py docs/diagrams/payment-result-relay.md
   ```

   Observed: `declared (5): ['Payment', 'Relay', 'Booking',
   'Dispatcher', 'Workflow'], declared==expected: True`,
   `edges (2)` in order `Relay -> Booking` (`deliver payment
   result event (eventId, eventType, payload)`) and
   `Dispatcher -> Workflow` (`Signal PAYMENT_RESULT
   (command_id, booking_id, workflow_id=bookingId)`);
   `used==declared set: True` (Payment is used via its
   `Note over Payment`, per the contract that durable
   records are read by `Note`, not by a message);
   `forbidden edges: []` (no `Payment -> Booking`,
   `Payment -> Dispatcher`, `Payment -> Workflow`,
   `Booking -> Workflow`, `Booking -> Dispatcher`,
   `Relay -> Workflow`, `Relay -> Dispatcher`, or
   `Workflow -> *`); `eventId`, `command_id`, `bookingId`,
   `PAYMENT_RESULT`, `outbox_events`,
   `workflow_command_outbox` and `FOR UPDATE SKIP LOCKED`
   present; boundary Notes (a), (b) and (c) present;
   `activate Booking: True`, `deactivate Booking: True`;
   no `;` in the mermaid block; `commit boundaries table
   rows (3): (a), (b), (c)`; `RESULT: PASS`, exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

4. Readability pass (this task, `wt/1.5-04-readability`): the
   five `Note` texts were shortened to boundary/owner + key
   fact only (lengths 123, 105, 124, 111, 127 — all
   `<= 140`), dropping the exhaustive field enumerations
   from the diagram, which stay unchanged in the Message
   order and Commit boundaries tables. Re-verified with
   the same Kroki render (HTTP 200, bytes=28872, has
   `<svg: True`, exit `0`) and structural check
   (`declared==expected: True`, `edges (2)` in order,
   `forbidden edges: []`, boundary Notes (a)/(b)/(c)
   present, `RESULT: PASS`, exit `0`), and the markdown
   link check above.

No other tests were run: there is no Payment/Booking/
Dispatcher code in this task (diagram only, block 1.5), so
unit/integration/ArchUnit suites are not applicable and
none is claimed as passed.
