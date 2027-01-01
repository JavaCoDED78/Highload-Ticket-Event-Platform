# ADR-005: Unified idempotency contract — HTTP, Workflow commands, and external effects

- **Status:** `PROPOSED`
- **Date:** 2027-01-01
- **Owner:** `01-domain-system-architect`
- **Decision owner:** project owner (line-by-line review, 🔍 gate, task 1.6-05)
- **Related task:** 1.6-05
- **Specification references:** [Specification §1.4](../spec/v2_14.md), [Specification §2.4](../spec/v2_14.md), [Specification §3.4](../spec/v2_14.md), [Specification §3.4.4](../spec/v2_14.md), [Specification §3.5.5](../spec/v2_14.md), [Specification §3.6](../spec/v2_14.md), [Specification §3.6.1](../spec/v2_14.md), [Specification §3.6.3](../spec/v2_14.md), [Specification §6.7.1](../spec/v2_14.md), [Specification §7.2](../spec/v2_14.md), [Specification §7.5](../spec/v2_14.md), [Specification §16](../spec/v2_14.md), [Coding rules §1–2](../architecture/coding-rules.md), [Coding rules §8](../architecture/coding-rules.md)
- **Supersedes:** None
- **Superseded by:** None

## Context

This ADR fixes the unified idempotency contract for the MVP: one
contract, three levels, per-module storage. It is the Stage 0 ADR
listed for this decision in [Specification §16](../spec/v2_14.md)
(ADR-005: Единый idempotency contract), and it is the authoritative
definition of the three levels in
[Specification §6.7.1](../spec/v2_14.md): (a) HTTP API
(`Idempotency-Key` + `request_hash`), (b) Workflow commands
(`command_id` and ordering within `booking_id`), and (c) external
effects (PSP/Ledger/Ticket operation IDs). It is written for
sprint-plan block 1.6, task 1.6-05, which depends on blocks 1.3,
1.4 and 1.5. It builds on
[ADR-001](ADR-001-source-of-truth.md) (source of truth, module
ownership and PostgreSQL schemas),
[ADR-002](ADR-002-reserved-seating-ga.md) (Reserved Seating and GA
availability model),
[ADR-003](ADR-003-modular-monolith-extraction.md) (Modular Monolith,
API/Worker runtime roles) and
[ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)
(Payment authorize/capture, 3-D Secure and unknown operation
outcome).

**Facts** (from the sources above):

- Delivery is at-least-once plus idempotent processing. No
  end-to-end exactly-once guarantee is claimed between PostgreSQL,
  the PSP, Ticketing and other systems; a timeout, connection
  reset, crash or lost response after an operation may have been
  sent means **unknown outcome, not failure**
  ([Specification §2.4](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)).
- Every Activity or command that changes state or causes an
  external effect uses a stable business operation ID:
  `bookingId`, `reservationId`, `paymentId`,
  `paymentOperationId` (separate for authorize/capture/void/
  refund), `ticketIssuanceId` and `bookingItemUnitId`. A repeated
  Activity must not create a new hold, a new charge, a new
  compensation or a duplicate ticket. Workflow start is protected
  by a durable start-outbox and a stable Workflow ID
  ([Specification §3.5.5](../spec/v2_14.md)).
- Hold commands are idempotent: the same ID with the same payload
  returns the same result and a different payload is a conflict;
  `release`, `allocate`, `confirm` and `cancel` are idempotent
  commands, and a release that wins before a late hold prevents
  that same `reservationId` from creating a new hold
  ([Specification §3.4](../spec/v2_14.md),
  [Specification §3.4.4](../spec/v2_14.md)).
- Each Payment operation has its own stable ID, idempotency key,
  request hash, status and provider reference. A repeat with the
  same key and identical request hash returns the previously
  saved result; the same key with different content is a
  conflict; a transport timeout must not create a new operation
  ID ([Specification §3.6.1](../spec/v2_14.md)). Webhooks are
  durably saved to `provider_webhook_inbox` under a unique
  `provider_event_id` before `2xx` is returned, and repeats and
  out-of-order webhooks must not regress status or create a
  second posting ([Specification §3.6.3](../spec/v2_14.md)).
- A consumer that changes its own database inserts the `eventId`
  into its inbox with a unique constraint and performs the
  business change in the same transaction; a duplicate insert
  ends processing with no repeated effect. External effects use
  their own idempotency keys and reconciliation
  ([Specification §7.5](../spec/v2_14.md)). The business change
  and its Outbox event are written in the same local transaction
  ([Specification §7.2](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- Physical idempotency tables belong to the owning modules; a
  shared library defines the contract only and there is no
  shared database or table across domains
  ([Specification §6.7.1](../spec/v2_14.md)). Every mutating API
  that can change business state or cause an external effect
  must have idempotency semantics
  ([Coding rules §8](../architecture/coding-rules.md)).
- Risks `R-03` (duplicate capture effect from a repeated request,
  webhook or out-of-order webhook), `R-04` (duplicate active
  ticket for one unit/seat, or a ticket used more than once
  under concurrent scans) and `R-10` (unreviewed changes to
  🔍-marked areas, including idempotency) are open in the
  [Risks register](../architecture/risks.md); no code that
  implements this contract exists yet.

**Assumptions** (marked, not facts):

- **Assumption:** the canonical `request_hash` computation
  (stable to field ordering) can be defined once in the shared
  contract library and reused by every owning module. The hash
  algorithm itself is fixed by the implementing task (sprint
  4.9, task 4.9-02), not by this ADR.
- **Assumption:** the PSP adapter can pass a per-operation
  idempotency key where the PSP supports one. PSP-specific
  semantics are `OPEN — OQ-05` (owner `02-backend-engineer`) and
  are not decided here.

## Decision drivers

- No overselling and no duplicate business effects under
  contention, retries, duplicate delivery and restarts
  ([Coding rules §1–2](../architecture/coding-rules.md)).
- Delivery is at-least-once plus idempotent processing; no
  end-to-end exactly-once claim anywhere in the system
  ([Specification §2.4](../spec/v2_14.md)).
- Unknown outcome ≠ failure: a retry reuses the same operation
  ID and key, and Inventory is never released on assumption
  ([Coding rules §1–2](../architecture/coding-rules.md),
  [ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).
- Module ownership: each module owns its data and schema; a
  module may use another only through its public API, and no
  module may write another module's idempotency record
  ([Coding rules §3](../architecture/coding-rules.md),
  [ADR-001](ADR-001-source-of-truth.md),
  [ADR-003](ADR-003-modular-monolith-extraction.md)).
- Every mutating API that changes business state or causes an
  external effect has idempotency semantics
  ([Coding rules §8](../architecture/coding-rules.md)).
- Release boundary: MVP is PostgreSQL, Temporal, Keycloak,
  Outbox/Inbox, PSP emulator, core ticket lifecycle,
  reconciliation, observability and tests; Kafka/CDC consumer
  idempotency beyond [Specification §7.5](../spec/v2_14.md) is
  Release 1 ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).

## Options

### Option 1 — One contract, three levels, per-module storage (chosen)

- Advantages:
  - Each level deduplicates at the boundary where the duplicate
    actually arrives: the HTTP edge, the Workflow command
    stream, and the external effect itself. A replay that slips
    past one level is still stopped by the next.
  - Storage stays inside the owning module, so the contract
    composes with module ownership, local transactions and the
    Outbox/Inbox rules without a shared table
    ([Specification §6.7.1](../spec/v2_14.md),
    [ADR-001](ADR-001-source-of-truth.md)).
  - The same key + same hash / different hash rule and the same
    stable-ID discipline apply at all three levels, so
    implementers learn one contract instead of three ad-hoc
    mechanisms.
- Disadvantages / risks:
  - Three mechanisms must be kept consistent; a level implemented
    with a different conflict or replay behaviour would break
    the contract. The shared library must therefore own the
    shared rules (hash comparison, conflict, replay) and the
    modules own only storage.
  - Per-module records mean retention and record shape are
    decided per operation type, not globally (task 1.6-06).
- Consequences for modules, data, operations and delivery:
  - A shared contract library (technical-only, `libs/*`) defines
    the semantics; each module stores its own records in its own
    schema and writes the record in the same local transaction
    as the business change and its Outbox event.
  - `booking`, `inventory`, `payment`, `ticketing` and
    `operations` each implement the levels that apply to them;
    no cross-module reads or writes of idempotency records.

### Option 2 — One shared idempotency table and database for all domains

- Advantages:
  - A single place to inspect every key; one retention policy.
- Disadvantages / risks:
  - Directly violates module ownership and the explicit
    [Specification §6.7.1](../spec/v2_14.md) rule that physical
    idempotency tables belong to the owning modules and there is
    no shared database or table across domains. It would couple
    every module's transaction to a shared store and create a
    cross-domain write path.
  - A shared record cannot be written atomically with each
    owner's business change and Outbox event.
- Consequences for modules, data, operations and delivery:
  - Rejected. It contradicts
    [ADR-001](ADR-001-source-of-truth.md) and
    [ADR-003](ADR-003-modular-monolith-extraction.md).

### Option 3 — Rely on Temporal history and PSP keys only; no HTTP-level dedup

- Advantages:
  - Fewer moving parts at the API edge; Workflow replay already
    returns recorded Activity results.
- Disadvantages / risks:
  - A client retry of a mutating request after a lost response
    would re-enter the system as a new operation before any
    Workflow or PSP dedup could help, violating
    [Coding rules §8](../architecture/coding-rules.md) and the
    HTTP level required by
    [Specification §6.7.1](../spec/v2_14.md). Temporal history
    is not the authoritative source for inventory or payment
    state.
  - PSP keys cover only the PSP boundary; Ledger postings and
    Ticket issuance would have no uniform dedup rule.
- Consequences for modules, data, operations and delivery:
  - Rejected. All three levels are required; the levels are
    complementary, not substitutes.

## Decision

**Chosen: Option 1.** One idempotency contract, three levels,
per-module storage. This ADR adds no new invariant: it
operationalises the existing invariants in
[Specification §2.4](../spec/v2_14.md),
[Specification §3.5.5](../spec/v2_14.md),
[Specification §3.6.1](../spec/v2_14.md),
[Specification §6.7.1](../spec/v2_14.md) and
[Specification §7.5](../spec/v2_14.md), and the outcome handling
of [ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md).
Options 2 and 3 are rejected. The physical record shape,
uniqueness definition and retention periods are **not** decided
here — they belong to task 1.6-06 (ADR-005 part 2).

### Cross-cutting rules (all three levels)

- **One contract, per-module storage.** The shared library
  defines only the contract: key and hash semantics, the
  same-key rules below, replay behaviour and conflict
  behaviour. Each owning module stores its own records in its
  own schema and writes the record in the same local
  transaction as the business change and its Outbox event.
  There is no shared idempotency database or table.
- **Same key + same hash → original result.** A replay returns
  the previously recorded result; the business effect is not
  executed again.
- **Same key + different hash → conflict (4xx, no effect).** The
  request is rejected as a conflict; no new business effect,
  no new operation and no state change is produced.
- **A new business decision must never reuse a key.** Reusing a
  key for a different operation, a different payload, a
  different owner or a new attempt is a contract violation.
  Each new business decision gets a fresh key and a fresh
  stable operation ID. A conflict is the signal that the key
  was misused, not a retry hint.
- **Unknown outcome ≠ failure.** Where an outcome is unknown,
  the retry reuses the same key and the same stable operation
  ID; no new ID is minted because of a transport timeout. The
  result is obtained by status inquiry or a verified webhook,
  and reconciliation is the backstop
  ([ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).
- **No exactly-once claim.** All three levels implement
  at-least-once delivery with idempotent processing. Temporal
  history, the Outbox, the Inbox and provider keys are dedup
  mechanisms, not exactly-once guarantees.
- The levels are complementary and ordered by the path of a
  request: the HTTP level guards entry, the Workflow-command
  level guards orchestration, and the external-effects level
  guards effects outside the system. A replay that passes one
  level must still be deduplicated by the next.

### Level 1 — HTTP API idempotency

- **What is deduplicated:** every mutating API operation that
  changes business state or causes an external effect. Read-only
  (safe) endpoints are out of scope.
- **Key:** the client-supplied `Idempotency-Key` header, stable
  across retries of the same logical request. The client must
  send the same key on every retry of the same request and a
  fresh key for a new request. This ADR records the
  requirement only; the key generator (UUIDv4, server-issued or
  otherwise) is not fixed here.
- **Hash:** `request_hash` computed over the canonical request
  (method, path, and the request payload as canonicalised by
  the shared contract). The hash distinguishes "the same
  request retried" from "the same key reused for a different
  request".
- **Where the record lives:** in the owning module's schema,
  written in the same local transaction as the business change
  and its Outbox event. The API application never writes
  another module's record.
- **Same key + same hash → original result.** The stored
  result is replayed with the same status and body semantics
  as the original response. The business effect is **not**
  re-executed: the handler returns the recorded result, it
  does not run the operation again.
- **Same key + different hash → conflict (4xx, no effect).** The
  request is rejected, no new effect is produced, and the
  original record is left untouched.
- **Replay behaviour:** concurrent requests with the same key
  are serialised by the database constraint / transaction in
  the owning module, so at most one execution produces the
  effect; the other request(s) observe the recorded result or
  wait for it. A replay after completion returns the stored
  result immediately.
- **What must never be deduplicated into a wrong result:** a
  new business decision (a new booking, a new payment attempt,
  a new cancel) must not reuse a key from an earlier request.
  The conflict rule exists to surface exactly that misuse.
- **Key lifetime is not decided here.** Retention of HTTP
  records is fixed per operation type in task 1.6-06.

### Level 2 — Workflow command idempotency

- **What is deduplicated:** every Workflow command and Activity
  that changes state or causes an external effect — hold,
  release, allocate, confirm, cancel, authorize, capture,
  void, refund and ticket issuance.
- **Key:** `command_id` together with the stable business
  operation IDs of [Specification §3.5.5](../spec/v2_14.md)
  (`bookingId`, `reservationId`, `paymentId`,
  `paymentOperationId`, `ticketIssuanceId`,
  `bookingItemUnitId`). Commands are ordered within
  `booking_id`: a command is applied in its position in the
  booking's command sequence, and a duplicate or out-of-order
  command must not apply its effect twice or out of sequence.
- **Where the record lives:** in the owning module's schema
  (the module that owns the aggregate being changed), via its
  public application contract. The Worker invokes the same
  module interfaces as the API application; the Workflow
  itself never writes module data directly.
- **Start protection:** Workflow start is protected by a
  durable start-outbox and a stable Workflow ID, so a retried
  start does not create a second Workflow for the same
  booking ([Specification §3.5.5](../spec/v2_14.md)).
- **Same command + same payload → recorded result.** Replay of
  an Activity returns the recorded result from Workflow
  history / the owning module; the effect is never
  re-executed. A repeated Activity must not create a new hold,
  charge, compensation or duplicate ticket.
- **Same command ID + different payload → conflict.** The
  command is rejected as a conflict; no effect is produced and
  the recorded result is left untouched. Hold commands follow
  the same rule: same ID + same payload returns the same
  result, different payload is a conflict
  ([Specification §3.4](../spec/v2_14.md)).
- **Signals:** `PAYMENT_RESULT` and other result signals are
  delivered through the Inbox / owner-module transaction, so a
  duplicate signal applies its effect once. A signal is a
  notification, not the authoritative result path: status
  inquiry (`getPaymentStatus` / `getOperationStatus`) remains
  mandatory and independent of any messaging
  ([Specification §3.6.1](../spec/v2_14.md),
  [Specification §7.5](../spec/v2_14.md)).
- **What must never be deduplicated into a wrong result:** a
  command that is a new business decision (a new hold, a new
  capture, a new compensation) must not reuse a `command_id`
  or a stable operation ID from an earlier command. A late
  authorize after hold expiry or confirmed release is voided,
  never re-held under the old `reservationId`
  ([Specification §3.4.4](../spec/v2_14.md),
  [ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).

### Level 3 — External-effects idempotency

- **What is deduplicated:** every effect outside the owning
  module's transaction — PSP calls, Ledger postings, Ticket
  issuance, and inbound provider webhooks.
- **Key:** a per-operation stable operation ID and idempotency
  key. `paymentOperationId` is separate for authorize, capture,
  void and refund; issuance is keyed by `ticketIssuanceId` and
  `bookingItemUnitId`; Ledger postings are append-only and
  corrections are compensating entries, never mutations of
  posted history ([Specification §3.5.5](../spec/v2_14.md),
  [Specification §3.6.1](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)). Where
  the PSP supports idempotency keys, the adapter passes the
  per-operation key; PSP-specific semantics are
  `OPEN — OQ-05`.
- **Where the record lives:** in the owning module's schema
  (Payment for PSP operations and the webhook inbox, Ticketing
  for issuance, the Ledger owner for postings), written in the
  same local transaction as the business change and its Outbox
  event. The external call itself happens only after durable
  intent exists and outside any database transaction.
- **Same key + same hash → original result.** A retry reuses
  the same operation ID and key and returns the recorded
  result; no second charge, posting or ticket is created.
- **Same key + different hash → conflict (4xx, no effect).**
  The operation is rejected; no external effect is sent and
  the recorded operation is left untouched.
- **Replay behaviour:** a repeated Activity, a repeated
  command or a repeated webhook re-enters the owning module,
  which returns the recorded result or skips the duplicate.
  The webhook inbox deduplicates on the unique
  `provider_event_id`; `2xx` is returned only after the
  durable inbox insert, and out-of-order webhooks must not
  regress status or create a second posting
  ([Specification §3.6.3](../spec/v2_14.md)).
- **Reconciliation as backstop:** when an external outcome is
  unknown, the owning module keeps the operation in
  `UNKNOWN` / `RECONCILIATION_REQUIRED`, resolves it by status
  inquiry or a verified webhook, and escalates to a
  reconciliation case. Inventory stays `ALLOCATED` while
  capture is unknown; no release happens on assumption
  ([ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).
- **What must never be deduplicated into a wrong result:** a
  new external effect (a new charge, a new refund, a new
  ticket) must not reuse an operation ID or key from an
  earlier effect. A refund is a new operation with its own
  key, linked to its capture; it is never a replay of the
  capture.

### Deferred (not decided by this ADR)

- **Physical record fields, `(scope, idempotency_key)`
  uniqueness definition and retention periods** per operation
  type — task 1.6-06 (ADR-005 part 2). This ADR invents no
  field list and no retention numbers.
- **Key generation** (client-side UUIDv4 vs server-issued) —
  the requirement is recorded (client-supplied, stable across
  retries); the generator is not fixed here.
- **PSP-specific idempotency semantics** — `OPEN — OQ-05`
  (owner `02-backend-engineer`); the adapter implements them
  behind the vendor-neutral contract.
- **Kafka/CDC consumer idempotency beyond
  [Specification §7.5](../spec/v2_14.md)** — Release 1.
- **Booking state-transition table and Workflow versioning
  rules** — ADR-010; this ADR uses the §5.1 public statuses
  and the §3.5.5 stable-ID discipline without re-canonicalising
  them.
- **Ledger accounts, currency and fees** — ADR-012; this ADR
  decides only that postings are append-only and corrected by
  compensating entries.
- **Webhook inbox / PSP operation-state mechanics** — ADR-014;
  this ADR decides only the duplicate-filter and no-regression
  rules already specified in
  [Specification §3.6.3](../spec/v2_14.md).

## Consequences

### Positive

- A duplicate at any boundary — client retry, Workflow retry,
  signal redelivery, webhook redelivery, PSP timeout — is
  stopped by a level that owns that boundary, instead of
  relying on a single mechanism.
- The same key + same hash / different hash rule and the same
  stable-ID discipline apply everywhere, so a conflict always
  means the same thing: key misuse, no effect.
- Per-module storage keeps every record atomic with the
  business change and Outbox event that produced it, and keeps
  module ownership intact.
- The contract is testable level by level: HTTP replay tests,
  Workflow replay tests and external-effect dedup tests each
  prove one level without depending on the others.

### Negative / trade-offs

- Three mechanisms must stay consistent; the shared contract
  library must own the shared rules or the levels will drift.
- Unknown outcomes deliberately keep state locked (e.g.
  `ALLOCATED` while capture is unknown) until a trustworthy
  result or reconciliation resolves them, reducing sellable
  capacity during incidents.
- Per-module records mean retention and record shape are
  decided per operation type in task 1.6-06, not once globally;
  until then no implementation may invent its own retention.

### Neutral / follow-up

- Task 1.6-06 (ADR-005 part 2) fixes the physical record,
  uniqueness definition and retention table.
- Sprints 4.9 (HTTP idempotency), 5.4 (Payment operations),
  5.6 (webhook inbox), 5.13 (Booking Workflow activities),
  6.2–6.3 (Ticket issuance) and the Inbox/Outbox work
  implement the levels and verify them (see Verification
  tests).
- ADR-010 (Booking Workflow), ADR-012 (Ledger) and ADR-014
  (webhook inbox / PSP protection) build on this ADR without
  re-deciding its levels or its conflict rule.

## Constraints

- Delivery is at-least-once plus idempotent processing; no
  end-to-end exactly-once claim
  ([Specification §2.4](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)).
- Unknown outcome ≠ failure: retry reuses the same operation
  ID and key; while capture is unknown, Inventory stays
  `ALLOCATED` until a trustworthy result
  ([Coding rules §1–2](../architecture/coding-rules.md),
  [ADR-004](ADR-004-payment-authorize-capture-unknown-outcome.md)).
- Physical idempotency tables belong to the owning modules; a
  shared library defines the contract only — no shared
  database or table across domains
  ([Specification §6.7.1](../spec/v2_14.md),
  [ADR-001](ADR-001-source-of-truth.md),
  [ADR-003](ADR-003-modular-monolith-extraction.md)).
- Every mutating API that can change business state or cause
  an external effect must have idempotency semantics
  ([Coding rules §8](../architecture/coding-rules.md)).
- The business change and its Outbox event are written in one
  local transaction; external calls happen only after durable
  intent exists and outside any database transaction
  ([Specification §7.2](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- Webhook handling verifies the original request bytes /
  signature, timestamp/replay window and merchant account, and
  durably saves to the inbox before acknowledging `2xx`
  ([Specification §3.6.3](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- A hold expiry timestamp does not release inventory; a late
  successful authorize is `VOID`ed, never re-held
  ([Specification §3.4.4](../spec/v2_14.md)).
- Money is integer minor units; no `float`/`double`; the
  Ledger is append-only and corrected by compensating entries
  ([Coding rules §1–2, §4](../architecture/coding-rules.md)).
- Release boundary: Kafka/CDC consumer idempotency beyond
  [Specification §7.5](../spec/v2_14.md) is Release 1; Kafka
  is not required to complete an MVP purchase
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).
- This ADR must be accepted before implementation of behaviour
  that depends on it; do not edit an accepted ADR to change
  its decision — record a superseding ADR instead
  ([Specification §16](../spec/v2_14.md)).
- Risks `R-03`, `R-04` and `R-10` stay open until the
  implementing sprints produce evidence; this ADR does not
  close them.

## Invariant and compatibility impact

This ADR **ratifies existing invariants** from the approved
specification and [Coding rules §1–2](../architecture/coding-rules.md);
it does not change them. Explicitly: **no business invariant,
state machine, API, event, delivery semantics or idempotency
rule changes** with this ADR. It introduces no new table,
column, DDL, endpoint, status value or configuration key, and
it does not fix the physical idempotency record or any
retention period — those are task 1.6-06. The stable operation
IDs, operation statuses, Payment flow states and Inventory
states are exactly as specified in
[Specification §3.4](../spec/v2_14.md),
[Specification §3.5.5](../spec/v2_14.md),
[Specification §3.6.1](../spec/v2_14.md) and
[Specification §6.7.1](../spec/v2_14.md). The three levels
add a normative decision gate only: they change no runtime
behaviour. Refund, Ledger and PSP-protection decisions remain
with ADR-012 and ADR-014 and must not re-decide the levels or
the conflict rule.

## Migration

Greenfield: no existing production data migrates. The contract
is implemented module by module in the sprints that build the
owning code — HTTP idempotency in sprint 4.9, Payment
operations in sprint 5.4, the webhook inbox in sprint 5.6,
Booking Workflow activities in sprint 5.13, and Ticket
issuance in sprints 6.2–6.3. Each step is a new module
implementation with its own schema migration (expand/contract),
not a migration of existing behaviour. No data backfill,
dual-write or cutover is needed for this decision. When a real
PSP is later chosen under `OPEN — OQ-05`, its adapter is added
behind the vendor-neutral contract; the three levels, the
conflict rule and the stable-ID discipline do not change.

## Rollback

This is a decision-level record, not a deployable change, so
there is no runtime rollback. If the decision proves wrong,
the forward-fix path is a superseding ADR that records the new
decision, its evidence and its migration; this ADR is then
marked `SUPERSEDED`, never edited in place. Once code exists,
committed inventory transitions, confirmed captures, posted
Ledger entries and issued tickets are **never rolled back** —
any correction is made by compensating entries and
owner-module commands through public APIs, under
reconciliation where applicable
([Coding rules §1–2](../architecture/coding-rules.md),
[Specification §3.12](../spec/v2_14.md)).

## Verification tests

No code implementing this contract exists yet; the tests below
are the required evidence before this decision is considered
implemented. **No test is recorded as passed in this ADR** —
each must be run and its observed result recorded in the
implementing task's handoff. The table names, for each claim,
the concrete test, the sprint/task that will write it and the
CI job that will enforce it. CI jobs are the sprint 2.8 jobs
established for the repository (2.8-01 build and unit tests on
PR, 2.8-02 ArchUnit, 2.8-03 Testcontainers integration and
migration tests, 2.8-07 Markdown check) unless a row states
otherwise.

| Claim | Concrete test | Sprint / task | CI job |
|---|---|---|---|
| HTTP: canonical `request_hash` is stable to field ordering | Canonical-hash unit tests | Sprint 4.9, task 4.9-02 | Job 2.8-01 |
| HTTP: same `Idempotency-Key` + same hash → same response, no second effect | `POST /bookings` idempotency tests via `ON CONFLICT` | Sprint 4.9, task 4.9-03 | Job 2.8-01, 2.8-03 |
| HTTP: concurrent requests with the same key → one operation | Concurrent same-key test (scenario 21) | Sprint 4.9, task 4.9-04 | Job 2.8-03 |
| HTTP: same key + different hash → conflict, no new effect | Conflict test (scenario 22) | Sprint 4.9, task 4.9-05 | Job 2.8-01, 2.8-03 |
| HTTP: one transaction — `HOLD_PENDING`, `reservationId`, items, idempotency, `START` command; failure rolls back all | Atomicity integration test | Sprint 4.9, task 4.9-06 | Job 2.8-03 |
| HTTP: `booking_idempotency` migration — unique `(scope, key)`, hash, status, response, `expires_at` per ADR-005 part 2 (task 1.6-06) | Migration tests on empty DB and previous-release schema | Sprint 4.8, task 4.8-08 | Job 2.8-03 |
| Workflow: durable start-outbox + stable Workflow ID; retried start creates no second Workflow | Start-outbox integration test | Sprint 4.9, task 4.9-06; sprint 5.12, task 5.12-03 | Job 2.8-03 |
| Workflow: Activity retry with stable `paymentOperationId` creates no new operation | `authorize` Activity test with fault injection | Sprint 5.13, task 5.13-01 | Job 2.8-03 |
| Workflow: `PAYMENT_RESULT` signal plus inquiry works without a webhook; duplicate signal applies once | Signal / inquiry tests | Sprint 5.13, task 5.13-02 | Job 2.8-03 |
| Workflow: hold commands — same ID + same payload → same result; different payload → conflict; release winning before a late hold blocks a new hold for that `reservationId` | Hold idempotency tests | Sprint 3.6 (GA release) and sprint 5.13, tasks 5.13-04–5.13-06 | Job 2.8-01, 2.8-03 |
| Workflow: `UNKNOWN` capture holds `ALLOCATED` (release not called); successful capture → `confirmSold`, repeat idempotent | Workflow capture tests | Sprint 5.13, tasks 5.13-08, 5.13-09 | Job 2.8-03 |
| External effects: idempotent operation creation — same key + same hash → previous result; different hash → conflict | Payment operation idempotency unit tests | Sprint 5.4, task 5.4-04 | Job 2.8-01 |
| External effects: transport timeout/reset after send → `UNKNOWN`, not `FAILED`; no new operation ID | Timeout/reset unit tests | Sprint 5.4, task 5.4-12 | Job 2.8-01 |
| External effects: `refund` ≤ captured minus refunded, with its own idempotency key linked to the capture | Refund unit tests | Sprint 5.4, task 5.4-11 | Job 2.8-01 |
| External effects: repeated webhook → one operation; out-of-order webhook does not regress status | Webhook duplicate / out-of-order tests (scenarios 5, 6) | Sprint 5.6, tasks 5.6-08, 5.6-09 | Job 2.8-01, 2.8-03 |
| External effects: durable inbox insert before `2xx`; Payment change and Outbox event in one transaction | Webhook inbox durability / rollback tests | Sprint 5.6, tasks 5.6-04, 5.6-07 | Job 2.8-03 |
| External effects: idempotent `issueTickets` — RS repeat without duplicate; GA N units → N tickets; partial failure continues with unissued units | Issuance idempotency tests (scenario 27) | Sprint 6.2, tasks 6.2-05–6.2-07 | Job 2.8-01, 2.8-03 |
| External effects: `issueTickets` Activity with stable `ticketIssuanceId`; retry without cancelling the capture | `issueTickets` Activity tests (scenario 8) | Sprint 6.3, tasks 6.3-01, 6.3-02 | Job 2.8-03 |
| Inbox/Outbox: inbox insert + business change in one transaction; duplicate insert ends with no repeated effect; external effects use their own keys and reconciliation | Inbox/Outbox consumer tests | Sprint 2.6 (Outbox protobuf) and sprint 9.5 (Inbox, DLQ, replay) | Job 2.8-03 |
| Cross-cutting: no module imports another module's persistence; `domain` free of Spring/JPA/Temporal; shared library defines contract only, no shared idempotency table | ArchUnit boundary tests | Sprint 2, block 2.3; re-run per implementing sprint | Job 2.8-02 |

Commands, once the implementing code exists:

```bash
./gradlew test
```

Documentation verification for this ADR itself:

```bash
python tools/check_markdown_links.py
```

Observed results of these checks for this draft are recorded
in the task handoff, not claimed here.

## Approval record

`PROPOSED` — not yet approved. Acceptance requires the
project owner's line-by-line review (🔍 gate, task 1.6-05)
recorded on Kanban card `t_e6bf1cc0`. The flip from
`PROPOSED` to `ACCEPTED` is made in a separate Orchestrator
integration commit after that approval; this draft must not be
treated as accepted before then.
