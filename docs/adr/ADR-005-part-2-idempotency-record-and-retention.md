# ADR-005 (part 2): Idempotency record fields, `(scope, idempotency_key)` uniqueness, and retention

- **Status:** `PROPOSED`
- **Date:** 2027-01-01
- **Owner:** `01-domain-system-architect`
- **Decision owner:** project owner (line-by-line review, 🔍 gate, task 1.6-06)
- **Related task:** 1.6-06
- **Specification references:** [Specification §3.4](../spec/v2_14.md), [Specification §3.4.4](../spec/v2_14.md), [Specification §3.5.5](../spec/v2_14.md), [Specification §3.6.1](../spec/v2_14.md), [Specification §3.6.3](../spec/v2_14.md), [Specification §3.13](../spec/v2_14.md), [Specification §6.2](../spec/v2_14.md), [Specification §6.3](../spec/v2_14.md), [Specification §6.4](../spec/v2_14.md), [Specification §6.5](../spec/v2_14.md), [Specification §6.7.1](../spec/v2_14.md), [Specification §7.2](../spec/v2_14.md), [Specification §7.5](../spec/v2_14.md), [Specification §16](../spec/v2_14.md), [Coding rules §1–2](../architecture/coding-rules.md), [Coding rules §4](../architecture/coding-rules.md), [Coding rules §8](../architecture/coding-rules.md), [ADR-005 part 1](ADR-005-idempotency-contract.md)
- **Supersedes:** None
- **Superseded by:** None

## Context

[ADR-005 part 1](ADR-005-idempotency-contract.md) (task 1.6-05,
`ACCEPTED`) fixes the unified idempotency contract: three levels
(HTTP API, Workflow commands, external effects), per-module storage,
and the same-key rules — same key + same hash returns the recorded
result, same key + different hash is a conflict with no effect. Part 1
explicitly defers the physical record shape, the uniqueness definition
and retention periods to this task (1.6-06). This part 2 is a companion
file: it adds no new invariant and changes no level rule, same-key rule
or conflict rule. It only fixes the physical record, uniqueness and
retention that implementers need before writing migrations.

**Facts** (from the sources above):

- [Specification §6.7.1](../spec/v2_14.md) is authoritative for the
  minimum record: `scope` (user/tenant + operation type),
  `idempotency_key`, `request_hash`, `operation_id`, `status`,
  `response_snapshot` or a reference to the operation, `created_at`,
  `expires_at`; uniqueness is `(scope, idempotency_key)`; concurrent
  requests with one key are serialised by the database constraint /
  transaction; same hash returns the previously recorded result and
  different hash returns a conflict; financial and inventory
  operations are kept at least as long as needed for retries and
  reconciliation, with exact retention decided per operation type.
- Physical idempotency tables belong to the owning modules; a shared
  library defines the contract only, with no shared database or table
  across domains
  ([Specification §6.7.1](../spec/v2_14.md),
  [ADR-001](ADR-001-source-of-truth.md),
  [ADR-005 part 1](ADR-005-idempotency-contract.md)).
  The named tables are `booking_idempotency` and
  `workflow_command_outbox` in Booking
  ([Specification §6.3](../spec/v2_14.md)), `inventory_commands`
  (idempotency / request hash / result) in Inventory
  ([Specification §6.2](../spec/v2_14.md)),
  `payment_idempotency` and `payment_operations` in Payment
  ([Specification §6.4](../spec/v2_14.md)), and
  `ticket_issuance_requests` in Ticketing
  ([Specification §6.5](../spec/v2_14.md)).
  `payment_operations` carries, per external operation, a stable
  `operation_id`, idempotency key, request hash, provider reference,
  amount/currency, status and timestamps, with unique constraints
  excluding a repeated capture/refund by one operation ID
  ([Specification §6.4](../spec/v2_14.md),
  [Specification §3.6.1](../spec/v2_14.md)).
- Hold commands are idempotent: same ID + same payload returns the
  same result, different payload is a conflict; a `release` that wins
  before a late `hold` creates a `CANCELLED` reservation and prevents
  that `reservationId` from creating a new hold
  ([Specification §3.4](../spec/v2_14.md),
  [Specification §3.4.4](../spec/v2_14.md)).
  `reservationId` is durably saved before the first Inventory call and
  is unchanged on retries; `workflow_command_outbox` is the durable
  channel for `START`, `PAY_REQUESTED`, `CANCEL_REQUESTED`,
  `PAYMENT_RESULT` and `START_REFUND`, written in the same transaction
  as the Booking change, with `command_id`, `booking_id`,
  `workflow_id`, `command_type`, sequence within the booking, input
  reference, `status`, `attempt_count`, `next_attempt_at`,
  `lease_until`, `dispatched_at` and `last_error`
  ([Specification §3.5](../spec/v2_14.md)).
- Webhooks are durably saved to `provider_webhook_inbox` under a
  unique `provider_event_id` before `2xx` is returned; repeats and
  out-of-order webhooks must not regress status or create a second
  posting
  ([Specification §3.6.3](../spec/v2_14.md)).
  A consumer that changes its own database inserts the unique
  `eventId` into its inbox and performs the business change in the
  same transaction; a duplicate insert ends processing with no
  repeated effect
  ([Specification §7.5](../spec/v2_14.md)).
- [Specification §3.13](../spec/v2_14.md) fixes the retry and
  reconciliation windows retention must cover: hold TTL 10 minutes
  (no extension in MVP), minimum remaining TTL for payment 5 minutes,
  `REQUIRES_ACTION` deadline no later than `hold_expires_at`, sweeper
  period 5 seconds, Inventory/Ticketing call deadline 2 seconds,
  PSP call timeout 30 seconds, Payment deadline for
  `authorize`/`capture`/`void`/`refund` 35 seconds; unknown-result
  status checks at 10 s, 30 s, 1, 2 and 5 minutes and then every
  15 minutes; manual-queue thresholds from 30 minutes (webhook
  unprocessed, capture passed but ticket not issued) through 1 hour
  (`authorize`/`capture` `UNKNOWN`, `COMPENSATION_PENDING`) to
  24 hours (`VOID` not completed, `refund` not completed, event
  cancellation not completed); card authorization usually lasts
  several days (often about 7), so `capture` and `void` must be
  allowed before it expires; reconciliation covers at least 3 days of
  webhook redeliveries. All values are configuration defaults,
  reviewed by metrics.
- Risks `R-03` (duplicate capture effect), `R-04` (duplicate active
  ticket / double use) and `R-10` (unreviewed 🔍-marked changes) are
  open in [Risks register](../architecture/risks.md); no code
  implementing this contract exists yet. Retention periods for PII,
  orders, financial and audit records are `OPEN — OQ-03`
  (owner `08-security-engineer`, privacy/retention matrix, task
  1.7-13); PSP-specific idempotency and retention are
  `OPEN — OQ-05` (owner `02-backend-engineer`).

**Assumptions** (marked, not facts):

- **Assumption:** the canonical `request_hash` computation and key
  generation are fixed by the implementing tasks (sprint 4.9,
  task 4.9-02, per [ADR-005 part 1](ADR-005-idempotency-contract.md)),
  not by this ADR. This ADR assumes only that a hash exists, is
  comparable for equality, and is stored with the record.
- **Assumption:** engineering-minimum periods below are configuration
  defaults in the same sense as [Specification §3.13](../spec/v2_14.md)
  values — they may be raised by metrics or by a legal floor, and
  must never be shortened below the stated floor. They are not legal
  advice.

## Decision drivers

- §6.7.1 minimum fields, `(scope, idempotency_key)` uniqueness and
  serialisation of concurrent requests
  ([Specification §6.7.1](../spec/v2_14.md)).
- No overselling, no duplicate business effects, and no Inventory
  release while a capture outcome is unknown
  ([Coding rules §1–2](../architecture/coding-rules.md)).
- Module ownership: each module owns its record in its own schema;
  the business change, idempotency record and Outbox event are
  written in one local transaction
  ([Coding rules §3–4](../architecture/coding-rules.md),
  [ADR-001](ADR-001-source-of-truth.md)).
- Retention must cover the §3.13 retry, unknown-result and
  reconciliation windows, and must not silently turn a replay into a
  new effect after expiry.
- Legal retention floors are undecided (`OPEN — OQ-03`); this ADR
  must state engineering minima separately and never present them as
  legal floors.

## Options

### Option 1 — One canonical logical record, per-module physical tables, retention per operation type (chosen)

- Advantages:
  - Every owning module implements the same §6.7.1 field list and
    uniqueness rule, so replay and conflict behaviour is uniform
    across HTTP, Workflow commands and external effects, while
    storage stays atomic with the owner's business change and Outbox
    event.
  - Retention is set per operation type from the §3.13 window that
    operation actually faces (hold TTL, unknown-result checks,
    3-day webhook reconciliation, ~7-day authorization lifetime),
    instead of one global period that is too short for payments and
    too long for holds.
  - Legal floors, when decided under `OQ-03`, raise only the
    affected rows; the record shape and uniqueness rule do not change.
- Disadvantages / risks:
  - Per-type retention must be kept in one table here and in the
    implementing migrations; drift between the two would re-open
    `R-03`/`R-04`. The Verification tests section pins the table to
    the migration tasks.
  - A canonical shape with per-module tables means field
    nullability is interpreted per module (e.g. payment-only fields
    live in `payment_operations`, not in the generic record).
- Consequences for modules, data, operations and delivery:
  - `booking`, `inventory`, `payment` and `ticketing` each create
    their own table from the canonical field list in the Decision
    below; no shared table, no cross-module reads or writes of
    idempotency records.
  - Cleanup is a per-module job that only removes safely expired
    records (see Expiry behaviour).

### Option 2 — One global retention period for every idempotency record

- Advantages:
  - A single number to configure and to explain.
- Disadvantages / risks:
  - Any period short enough to be cheap for holds (10-minute TTL)
    would delete payment records before the 3-day reconciliation
    window and the ~7-day authorization window close, allowing a
    late replay to become a new effect; any period long enough for
    payments would retain every hold and booking record far beyond
    any retry need. §6.7.1 explicitly requires retention "per
    operation type".
- Consequences for modules, data, operations and delivery:
  - Rejected. It contradicts the §6.7.1 per-type rule and the §3.13
    windows.

### Option 3 — No stored record after the operation completes; rely on the operation row alone

- Advantages:
  - Fewer tables; the operation row already has a stable ID.
- Disadvantages / risks:
  - The HTTP level has no operation row before the business
    transaction commits, and §6.7.1 requires `response_snapshot` or
    a reference plus `expires_at` — i.e. a record that outlives the
    in-flight state. Without it, a retry after a lost response
    cannot be answered from durable state, and concurrent requests
    cannot be serialised on `(scope, idempotency_key)`.
  - Deleting on completion would make expiry behaviour identical to
    "record never existed", which is exactly the silent-new-effect
    failure §6.7.1 forbids by requiring a retention period.
- Consequences for modules, data, operations and delivery:
  - Rejected. The operation row complements the record (see
    `operation_id` / `response_snapshot` below); it does not replace
    it.

## Decision

**Chosen: Option 1.** One canonical logical record (the §6.7.1
minimum, completed only where a field is needed to implement the
part-1 rules), per-module physical tables, uniqueness on
`(scope, idempotency_key)`, and the retention table below. Options 2
and 3 are rejected. This part adds no new invariant and changes no
level rule, same-key rule or conflict rule of
[ADR-005 part 1](ADR-005-idempotency-contract.md).

### Canonical record fields

One logical record shape for every owning module. Types are stated
at the level of "UUID / hash / integer minor units / timestamp" —
no DDL is decided here; physical column types, indexes beyond the
uniqueness constraint and migrations belong to the implementing
sprints (e.g. task 4.8-08).

| Field | Required | Type / meaning | Notes |
|---|---|---|---|
| `scope` | Required | Composite of tenant/user + operation type (see Uniqueness and scope) | Part of the uniqueness key; never empty. |
| `idempotency_key` | Required | Client- or operation-supplied key, stored verbatim | Part of the uniqueness key. Generation is not fixed here (part 1). |
| `request_hash` | Required | Hash of the canonical request | Compared by equality only; algorithm not fixed here (task 4.9-02). |
| `operation_id` | Required | Stable business operation ID (UUID) | `bookingId`, `reservationId`, `paymentOperationId`, `ticketIssuanceId` or `command_id` as applicable (§3.5.5). Minted before the first external call and unchanged on retries. |
| `status` | Required | Record lifecycle state: `IN_FLIGHT` or `COMPLETED` | See Lifecycle. This is the dedup-record state only; Payment operation states (`CREATED`, `SENT`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, `RECONCILIATION_REQUIRED`) live in `payment_operations`, not here. |
| `response_snapshot` | Nullable while `IN_FLIGHT`; required once `COMPLETED` | Stored response, or a reference to the operation | Stores the replayable result (status/body semantics of the original response). Where the full result is already durably stored on the operation row, the record stores a reference to that `operation_id` instead of duplicating the payload. Never stores secrets, PSP credentials or payment data. |
| `created_at` | Required | Timestamp (database time) | Set at insert. |
| `expires_at` | Required | Timestamp (database time) | Set at insert as `created_at + retention` for the operation type (see Retention table). Expiry of the record never by itself releases inventory or closes an operation (see Expiry behaviour). |
| `completed_at` | Nullable while `IN_FLIGHT`; set on completion | Timestamp (database time) | Needed to prove the operation reached a terminal state before the record may expire; not part of the §6.7.1 minimum but required to implement the safe-expiry rule. |

Payment-specific fields from §6.4 — provider reference,
`amount` in integer minor units, currency, and the operation status
— belong to `payment_operations`, referenced by `operation_id` from
the `payment_idempotency` record. They are not duplicated into the
generic record. Likewise, `workflow_command_outbox` rows keep their
own §3.5 fields (`command_id`, sequence, `attempt_count`,
`lease_until`, `dispatched_at`, `last_error`); the canonical record
applies to them through `operation_id` = `command_id` and the
retention row for workflow commands, not by merging the two tables.

**Physical tables (per-module, no shared table):**

- `booking_idempotency` — Booking, HTTP booking creation (§6.3).
- `inventory_commands` — Inventory, hold commands (§6.2).
- `payment_idempotency` — Payment, authorize/capture/void/refund
  and the webhook-inbox dedup keyed by `provider_event_id` (§6.4,
  §3.6.3).
- `ticket_issuance_requests` — Ticketing, issuance keyed by
  `ticketIssuanceId` / `booking_item_unit_id` (§6.5).
- `workflow_command_outbox` — Booking, durable Workflow commands
  and start protection (§6.3, §3.5).

### Uniqueness and scope

**`scope` definition.** `scope` is the composite
`(tenant_id, principal_id, operation_type)`:

- `tenant_id` — the tenant the request belongs to (single-tenant
  MVP: the platform tenant; the field is kept so a key can never
  collide across tenants).
- `principal_id` — the authenticated user ID for HTTP requests; for
  Workflow commands and external effects, the owning aggregate ID
  (`bookingId` / `reservationId` / `paymentId`) that the command
  acts on. A system actor that has no user (e.g. a dispatcher
  replay) uses the owning aggregate ID, never a shared constant.
- `operation_type` — a stable, module-owned discriminator, e.g.
  `booking.create`, `inventory.hold`, `inventory.release`,
  `payment.authorize`, `payment.capture`, `payment.void`,
  `payment.refund`, `ticketing.issue`. The same client key used for
  two different operation types is therefore two different scopes.

**Why a key alone is not enough.** Idempotency keys are
client-supplied strings; the same UUID can be generated by two
different users, and the same user can reuse a key across operation
types by mistake. Key-only uniqueness would either return user A's
recorded result to user B (a confidentiality and correctness
failure) or block a legitimate different operation. Scoping by
tenant + principal + operation type makes the recorded result
visible only to the principal and operation that produced it, and
keeps the conflict rule (same key + different hash) meaningful
within one scope.

**Uniqueness rule.** Uniqueness is `(scope, idempotency_key)` —
exactly as in §6.7.1 — enforced by a unique constraint in the
owning module's table. No other pair is unique: the same key under
a different scope, and the same `operation_id` under a different
key, are different records (the latter is a contract violation if
it is a retry, and is caught by the stable-ID rules, not by this
constraint).

**Concurrent requests.** Two requests with the same
`(scope, idempotency_key)` are serialised by the unique constraint
and the local transaction: at most one insert wins and executes the
business effect; the other waits for the transaction to commit and
then observes the record — returning the recorded result if the
hash matches, or a conflict if it does not. An implementation may
use `INSERT ... ON CONFLICT` handling or blocking insert as
specified in §6.8, but must not execute the effect twice and must
not return success before the winning transaction commits. This is
the §6.7.1 serialisation rule restated for the record; it adds no
new behaviour to part 1.

**Conflict semantics unchanged.** Same key + same hash → recorded
result, no re-execution. Same key + different hash → conflict (4xx,
no effect, original record untouched). A new business decision
never reuses a key (part 1, Cross-cutting rules).

### Retention table (per operation type)

`expires_at` is set at insert as `created_at + retention`. The
periods below are **engineering minima**: they are justified by the
retry, unknown-result and reconciliation windows in
[Specification §3.13](../spec/v2_14.md), not by law. Where a row is
legally driven, the legal floor is `OPEN — OQ-03` (task 1.7-13) and
the engineering minimum is stated separately. A period must never
be shortened below its floor; it may be raised (by metrics, by
`OQ-03`, or by `OQ-05` for PSP records).

| Operation type / owning module | What must be covered | Retention period (engineering minimum) | Basis |
|---|---|---|---|
| HTTP booking creation — `booking_idempotency` (Booking) | Client retries of `POST /bookings` after a lost response; the 10-minute hold TTL and the full hold → authorize → capture path started from it; unknown-result status checks (10 s … 5 min, then every 15 min) and the 1-hour manual queue for `authorize`/`capture` `UNKNOWN` | At least **24 hours** from `created_at`; expiry only after the Booking is terminal (see Expiry behaviour) | §3.13 windows (10-min hold TTL, 15-min alert, 1-h manual queue); 24 h is the longest manual-queue window in §3.13, so it covers every retry path started by one booking creation. Legal floor: `OPEN — OQ-03`. |
| Hold commands: hold / release / allocate / confirm / cancel — `inventory_commands` (Inventory) | Concurrent hold vs release serialisation on `reservation_id`; sweeper release after the 10-minute TTL; late authorize → `VOID` after expiry; unknown-result checks | At least **24 hours** from `created_at`, and never before `hold_expires_at` + 1 hour | §3.4.4 (10-min TTL, sweeper); §3.13 (1-h manual queue for `authorize` `UNKNOWN`). Legal/audit floor: `OPEN — OQ-03`. |
| Authorize — `payment_idempotency` / `payment_operations` (Payment) | PSP timeout (30 s) / Payment deadline (35 s); unknown-result checks up to every 15 min; 1-hour manual queue for `UNKNOWN`; 3-D Secure challenge bounded by `hold_expires_at` | At least **7 days** from `created_at` | §3.13: card authorization usually lasts several days (often about 7), so `capture`/`void` must be allowed before it expires; the dedup record must outlive the authorization it guards. Legal (financial record) floor: `OPEN — OQ-03`. PSP-specific retention: `OPEN — OQ-05`. |
| Capture — `payment_idempotency` / `payment_operations` (Payment) | Unknown-result checks; `ALLOCATED` held while capture is `UNKNOWN` (15-min alert, 1-h manual queue); late capture resolution before the authorization expires | At least **7 days** from `created_at` | §3.13 authorization-lifetime rule and `capture` `UNKNOWN` windows. Legal floor: `OPEN — OQ-03`. PSP-specific: `OPEN — OQ-05`. |
| Void — `payment_idempotency` / `payment_operations` (Payment) | `VOID` not completed: 1-hour alert, 24-hour manual queue; late authorize after hold expiry must still be voidable | At least **7 days** from `created_at`, and never before the 24-hour manual queue for the related authorize has closed | §3.13 (`VOID` not completed: 24-h manual queue; authorization ~7 days). Legal floor: `OPEN — OQ-03`. PSP-specific: `OPEN — OQ-05`. |
| Refund — `payment_idempotency` / `payment_operations` (Payment) | `refund` not completed: 1-hour alert, 24-hour manual queue; refund is a new operation linked to its capture, so its dedup record must outlive the capture's resolution window | At least **7 days** from `created_at` | §3.13 (`refund` not completed: 24-h manual queue; 3-day reconciliation). Legal (financial record) floor: `OPEN — OQ-03`. PSP-specific: `OPEN — OQ-05`. |
| Ticket issuance — `ticket_issuance_requests` (Ticketing) | Issuance retries after a confirmed capture (5-min alert, 30-min manual queue); duplicate-issuance protection for the whole active life of the ticket | No fixed clock period: retained **at least as long as the ticket is active**, and at least **24 hours after the ticket reaches a terminal state** (`USED` / `VOIDED` / cancelled) | §3.13 (capture passed, ticket not issued: 30-min manual queue); §6.5 uniqueness (`ticket_issuance_id + booking_item_unit_id`, one active ticket per unit). Legal/audit floor: `OPEN — OQ-03`. |
| Webhook inbox — `provider_webhook_inbox` (Payment) | PSP redelivery and out-of-order delivery; unprocessed webhook: 5-min alert, 30-min manual queue; `2xx` only after durable insert | At least **3 days** from receipt | §3.13: reconciliation covers at least 3 days of webhook redeliveries. Legal/audit floor: `OPEN — OQ-03`. PSP-specific replay window: `OPEN — OQ-05`. |
| Workflow commands / start-outbox — `workflow_command_outbox` (Booking) | Dispatcher retries after worker crash; lease expiry and re-dispatch; `START` protection (`REJECT_DUPLICATE` only within Temporal retention, so Booking status is re-checked before restart); Payment relay lag (1-min alert, 10-min manual queue for unpublished Outbox) | No expiry before the command is dispatched and acknowledged by Temporal; after the Booking reaches a terminal state, retain at least **24 hours** | §3.5 (durable command channel, lease, re-check of Booking status); §3.13 (Outbox unpublished: 10-min manual queue; longest manual queue 24 h). |
| Inbox dedup (`eventId`) — owning consumer module | Duplicate consumer delivery; the §7.5 rule that a duplicate insert ends processing with no repeated effect | At least **3 days** from first receipt (same floor as webhook redelivery reconciliation) | §7.5; §3.13 (3-day redelivery reconciliation). Kafka/CDC consumer retention beyond §7.5 is Release 1. |

### Expiry behaviour

- `expires_at` is a cleanup horizon, not a business deadline. It
  never releases inventory, expires a hold, closes an operation or
  changes a status by itself; the hold TTL remains
  `hold_expires_at` in Inventory (§3.4.4) and Payment deadlines
  remain as specified.
- A record may be removed (or marked expired) only when **all** of
  the following hold: `status = COMPLETED`, the underlying
  operation is terminal, the reconciliation window for its type in
  the Retention table has closed, and `now > expires_at`. Cleanup
  is a per-module job; `IN_FLIGHT` records are never removed by
  cleanup — a stuck `IN_FLIGHT` record is escalated to
  reconciliation, not deleted.
- A replay that arrives before cleanup still observes the record
  and gets the recorded result or a conflict, exactly as part 1
  requires. After safe removal, a replay of the same key must not
  silently create a second business effect: the owning module
  checks the stable `operation_id` uniqueness (e.g. `reservation_id`,
  `paymentOperationId`, `ticket_issuance_id + booking_item_unit_id`)
  before executing, so a removed record cannot resurrect a second
  hold, charge or ticket. A client that needs a new business
  decision uses a fresh key and a fresh operation ID (part 1).
- Shortening a period below the table floor, or deleting
  `IN_FLIGHT` records, is a contract violation and must be caught
  by the Verification tests below.

### Lifecycle

- **Insert.** The record is inserted with `status = IN_FLIGHT` in
  the same local transaction as the business intent/change and its
  Outbox event (or, for `workflow_command_outbox`, the Booking
  change that creates the command). The external call (PSP,
  Inventory, Ticketing) happens only after this transaction commits
  and outside any database transaction.
- **Completion.** When the operation reaches a durable result, the
  record is transitioned `IN_FLIGHT → COMPLETED` in the same local
  transaction as the final business change, setting
  `response_snapshot` (or the operation reference) and
  `completed_at`. This is the **only** permitted `UPDATE` of a
  record.
- **No update after completion.** A `COMPLETED` record is
  immutable: a replay never rewrites `response_snapshot`,
  `request_hash`, `expires_at` or `completed_at`. Corrections to
  business state are made by new operations / compensating entries
  through the owning module, never by editing the record.
- **Unknown outcome.** While an outcome is unknown, the record
  stays `IN_FLIGHT` (Payment operation state `UNKNOWN` /
  `RECONCILIATION_REQUIRED` lives in `payment_operations`). A retry
  reuses the same key and the same `operation_id`; no new record is
  created because of a timeout
  ([ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).

## Consequences

### Positive

- Implementers have one field list, one uniqueness rule and one
  retention table to code against; no module invents its own shape
  or period (the failure mode part 1 flagged for task 1.6-06).
- Retention floors are traceable to §3.13 windows, so a reviewer can
  check any period against a named retry or reconciliation window
  instead of trusting a round number.
- Safe-expiry rules prevent the most dangerous failure — a replay
  after expiry becoming a second hold, charge or ticket — while
  still allowing cleanup of genuinely dead records.

### Negative / trade-offs

- `IN_FLIGHT` records and terminal-state checks make cleanup more
  work than a simple "delete after N days" job, and a missed
  terminal check can either leak records or (if done wrong) delete
  a live dedup guard. The Verification tests pin this behaviour.
- 7-day payment and 24-hour operational minima retain more rows
  than a short global period would; this is deliberate, and storage
  cost is a Release-1 measurement question, not an MVP correctness
  trade-off.
- Legal floors remain open (`OQ-03`); if a jurisdiction requires a
  longer financial/audit retention, the affected rows must be raised
  by the 1.7-13 matrix task and this table amended by a superseding
  ADR or an accepted amendment — never by silently editing this
  `PROPOSED` text after acceptance.

### Neutral / follow-up

- Task 4.8-08 implements the `booking_idempotency` migration from
  this table; sprints 4.9, 5.4, 5.6, 5.13 and 6.2–6.3 implement the
  remaining tables and verify them (see Verification tests).
- Task 1.7-13 (privacy/retention matrix) decides the legal floors
  for PII, orders, financial and audit records (`OQ-03`); the PSP
  adapter decides PSP-specific retention (`OQ-05`).
- ADR-010 (Booking Workflow), ADR-012 (Ledger) and ADR-014
  (webhook inbox / PSP protection) build on this part without
  re-deciding the record shape, uniqueness or retention floors.

## Constraints

- Delivery is at-least-once plus idempotent processing; no
  end-to-end exactly-once claim
  ([Specification §2.4](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)).
- Unknown outcome ≠ failure: retry reuses the same key and
  operation ID; while capture is unknown, Inventory stays
  `ALLOCATED` until a trustworthy result
  ([Coding rules §1–2](../architecture/coding-rules.md),
  [ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).
- Physical idempotency tables belong to the owning modules; a
  shared library defines the contract only — no shared database or
  table across domains
  ([Specification §6.7.1](../spec/v2_14.md),
  [ADR-001](ADR-001-source-of-truth.md)).
- The business change, idempotency record and Outbox event are
  written in one local transaction; external calls happen only
  after durable intent exists and outside any database transaction
  ([Specification §7.2](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- A hold expiry timestamp does not release inventory; a late
  successful authorize is `VOID`ed, never re-held
  ([Specification §3.4.4](../spec/v2_14.md)).
- Money is integer minor units; no `float`/`double`; the Ledger is
  append-only and corrected by compensating entries
  ([Coding rules §1–2, §4](../architecture/coding-rules.md)).
- Retention periods must not be shortened below the floors in the
  Retention table; legal floors are `OPEN — OQ-03` and PSP-specific
  retention is `OPEN — OQ-05`.
- Release boundary: Kafka/CDC consumer retention beyond
  [Specification §7.5](../spec/v2_14.md) is Release 1; Kafka is not
  required to complete an MVP purchase
  ([Coding rules §3](../architecture/coding-rules.md)).
- This ADR must be accepted before implementation of behaviour that
  depends on it; do not edit an accepted ADR to change its decision
  — record a superseding ADR instead
  ([Specification §16](../spec/v2_14.md)).
- Risks `R-03`, `R-04` and `R-10` stay open until the implementing
  sprints produce evidence; this ADR does not close them.

## Invariant and compatibility impact

This part **ratifies existing invariants** from the approved
specification and [Coding rules §1–2](../architecture/coding-rules.md);
it does not change them. Explicitly: **no business invariant, state
machine, API, event, delivery semantics or idempotency rule changes**
with this part. It introduces no new table, column, DDL, endpoint,
status value or configuration key in code — the field list and
retention table are decisions that the implementing migrations must
follow, and `IN_FLIGHT`/`COMPLETED` are record-lifecycle states, not
business states (Inventory, Booking and Payment operation states are
exactly as specified). The three levels, same-key rules and conflict
rule are those of [ADR-005 part 1](ADR-005-idempotency-contract.md)
and are unchanged here. No accepted ADR is edited by this part.

## Migration

Greenfield: no existing production data migrates. Each owning module
creates its table from the canonical field list in its own sprint
migration (expand/contract, `ddl-auto=validate`): `booking_idempotency`
in sprint 4.8 (task 4.8-08), `inventory_commands` in the Inventory
sprints, `payment_idempotency` / `payment_operations` in sprint 5.4,
`provider_webhook_inbox` in sprint 5.6, `ticket_issuance_requests`
in sprint 6.2, and `workflow_command_outbox` in sprint 4.9. Each
migration sets the unique constraint on `(scope, idempotency_key)`
and `expires_at` from the Retention table. No data backfill,
dual-write or cutover is needed. If `OQ-03` later raises a legal
floor, the affected table's period is raised by a new migration
before any cleanup job uses the shorter period.

## Rollback

This is a decision-level record, not a deployable change, so there
is no runtime rollback. If the decision proves wrong, the forward-fix
path is a superseding ADR that records the new decision, its evidence
and its migration; this ADR is then marked `SUPERSEDED`, never edited
in place. Once code exists, committed inventory transitions,
confirmed captures, posted Ledger entries and issued tickets are
**never rolled back** — any correction is made by compensating
entries and owner-module commands through public APIs, under
reconciliation where applicable
([Coding rules §1–2](../architecture/coding-rules.md),
[Specification §3.12](../spec/v2_14.md)).
Deleting or shortening idempotency records is not a rollback path:
it would remove the guard against duplicate effects.

## Verification tests

No code implementing this part exists yet; the tests below are the
required evidence before this decision is considered implemented.
**No test is recorded as passed in this ADR** — each must be run and
its observed result recorded in the implementing task's handoff. The
table names, for each claim, the concrete test, the sprint/task that
will write it and the CI job that will enforce it. CI jobs are the
sprint 2.8 jobs established for the repository (2.8-01 build and unit
tests on PR, 2.8-02 ArchUnit, 2.8-03 Testcontainers integration and
migration tests, 2.8-07 Markdown check) unless a row states
otherwise.

| Claim | Concrete test | Sprint / task | CI job |
|---|---|---|---|
| `booking_idempotency` migration has exactly the canonical fields, unique `(scope, idempotency_key)`, `request_hash`, `status`, `response_snapshot`, `created_at` / `expires_at` per this ADR | Migration tests on empty DB and previous-release schema | Sprint 4.8, task 4.8-08 | Job 2.8-03 |
| Concurrent inserts with the same `(scope, idempotency_key)` serialise: one execution, the other observes the recorded result | Concurrent same-key test (scenario 21) | Sprint 4.9, task 4.9-04 | Job 2.8-03 |
| Same key + same hash → recorded result; same key + different hash → conflict, no new effect, original record untouched | Conflict test (scenario 22) | Sprint 4.9, task 4.9-05 | Job 2.8-01, 2.8-03 |
| Record, business change and Outbox/`START` command commit atomically; failure rolls back all | Atomicity integration test | Sprint 4.9, task 4.9-06 | Job 2.8-03 |
| `expires_at` is set from the retention table at insert; cleanup removes only `COMPLETED` + terminal + window-closed records and never removes `IN_FLIGHT` records | Expiry / cleanup unit and integration tests | Sprint 4.9, tasks 4.9-03–4.9-06 (HTTP) and sprint 5.13, tasks 5.13-04–5.13-06 (hold commands) | Job 2.8-01, 2.8-03 |
| Hold commands: same ID + same payload → same result; different payload → conflict; release winning before a late hold blocks a new hold for that `reservationId` | Hold idempotency tests | Sprint 3.6 (GA release) and sprint 5.13, tasks 5.13-04–5.13-06 | Job 2.8-01, 2.8-03 |
| Payment operation record: stable `operation_id`, key, hash, provider reference, amount (integer minor units) / currency, status, timestamps; unique constraint excludes repeated capture/refund by one operation ID | Payment operation record / idempotency unit tests | Sprint 5.4, tasks 5.4-04, 5.4-05 | Job 2.8-01 |
| Transport timeout/reset after send → `UNKNOWN`, not `FAILED`; no new operation ID or record | Timeout/reset unit tests | Sprint 5.4, task 5.4-12 | Job 2.8-01 |
| Authorize/capture/void/refund dedup records are retained at least 7 days; `expires_at` is never shortened below the floor | Retention-floor tests (configuration assertions) | Sprint 5.4, tasks 5.4-04, 5.4-11 | Job 2.8-01 |
| Webhook inbox: durable insert under unique `provider_event_id` before `2xx`; repeated webhook → one operation; out-of-order webhook does not regress status | Webhook duplicate / out-of-order tests (scenarios 5, 6) | Sprint 5.6, tasks 5.6-04, 5.6-08, 5.6-09 | Job 2.8-01, 2.8-03 |
| `workflow_command_outbox`: retried `START` creates no second Workflow; dispatcher re-dispatches after lease expiry; no command expires before dispatch acknowledgement | Start-outbox / dispatcher integration tests | Sprint 4.9, task 4.9-06; sprint 5.12, task 5.12-03 | Job 2.8-03 |
| Idempotent `issueTickets`: RS repeat without duplicate; GA N units → N tickets; record retained while the ticket is active | Issuance idempotency tests (scenario 27) | Sprint 6.2, tasks 6.2-05–6.2-07 | Job 2.8-01, 2.8-03 |
| No module imports another module's persistence; no shared idempotency table; `domain` free of Spring/JPA/Temporal | ArchUnit boundary tests | Sprint 2, block 2.3; re-run per implementing sprint | Job 2.8-02 |

Commands, once the implementing code exists:

```bash
./gradlew test
```

Documentation verification for this ADR itself:

```bash
python tools/check_markdown_links.py
```

Observed results of these checks for this draft are recorded in the
task handoff, not claimed here.

## Approval record

`PROPOSED` — drafted 2027-01-01 for task 1.6-06. Not yet approved.
The `ACCEPTED` flip requires the project owner's line-by-line review
(🔍 gate) recorded as a comment on Kanban card `t_035393ba`, followed
by a separate Orchestrator integration commit; this draft must not be
marked `ACCEPTED` by the worker.
