# ADR-001: Source of truth, module ownership and PostgreSQL schema on MVP

- **Status:** `ACCEPTED`
- **Date:** 2027-01-01
- **Owner:** `01-domain-system-architect`
- **Decision owner:** project owner (line-by-line review, 🔍 gate, task 1.6-01)
- **Related task:** 1.6-01
- **Specification references:** [Specification §2.1](../spec/v2_14.md), [Specification §2.2](../spec/v2_14.md), [Specification §2.3](../spec/v2_14.md), [Specification §2.4](../spec/v2_14.md), [Specification §2.5](../spec/v2_14.md), [Specification §3.8](../spec/v2_14.md), [Specification §3.12](../spec/v2_14.md), [Specification §6.1](../spec/v2_14.md), [Specification §6.2](../spec/v2_14.md), [Specification §6.3](../spec/v2_14.md), [Specification §6.4](../spec/v2_14.md), [Specification §6.5](../spec/v2_14.md), [Specification §6.6](../spec/v2_14.md), [Specification §6.7](../spec/v2_14.md), [Specification §6.7.1](../spec/v2_14.md), [Specification §7.1](../spec/v2_14.md), [Specification §16](../spec/v2_14.md)
- **Supersedes:** None
- **Superseded by:** None

## Context

This ADR ratifies, for the MVP, the source-of-truth, module-ownership and
PostgreSQL schema decisions already fixed in the approved specification
v2.14 and consolidated in
[Architecture modules](../architecture/modules.md) and
[Coding rules](../architecture/coding-rules.md) §1–§3. It is the
Stage 0 ADR listed for this decision in
[Specification §16](../spec/v2_14.md) (ADR-001: source of truth,
module ownership and PostgreSQL schema on MVP). It is written for
sprint-plan block 1.6, task 1.6-01, which depends on blocks 1.3, 1.4
and 1.5.

**Facts** (from the sources above):

- The initial implementation is a Modular Monolith: one deployable API
  application and a separate Temporal Worker runtime process from the
  same monorepo and module set
  ([Specification §2.1](../spec/v2_14.md)).
- For local development one PostgreSQL cluster and one physical
  database are allowed, but each module owns a separate schema.
  Physical database separation in production is allowed without
  changing domain contracts
  ([Specification §2.1](../spec/v2_14.md)).
- [Specification §2.2](../spec/v2_14.md) fixes exactly one
  authoritative owner per data set (see Decision).
- [Specification §6.1](../spec/v2_14.md)–[§6.6](../spec/v2_14.md)
  fix the minimal logical table list per module schema; concrete
  columns, indexes and types are to be refined in ADRs and migrations.
- `fraud` is an internal module of `booking` with its own schema and
  a separate typed interface/port
  ([Specification §3.8](../spec/v2_14.md),
  [Specification §2.5](../spec/v2_14.md)).
- `operations` (`modules/operations`) is a read/admin orchestrator
  only; reconciliation has no separate deployable service on the MVP
  and no schema of its own in §6
  ([Specification §3.12](../spec/v2_14.md),
  [Specification §6.7.1](../spec/v2_14.md)).
- The §6.7 AI database is an extension/Advanced item, not an MVP
  schema decision.

**Assumptions** (marked, not facts):

- **Assumption:** the MVP runs on a single PostgreSQL cluster with
  one physical database; this is a deployment convenience allowed by
  §2.1, not a relaxation of logical schema ownership.
- **Assumption:** column-level DDL, index forms and retention values
  will be fixed in the module migrations and in the follow-up ADRs
  (ADR-007, ADR-012, ADR-016), not invented in this ADR.

## Decision drivers

- Inventory and all transactional state must have exactly one
  authoritative, durable owner; PostgreSQL is that owner for the
  transactional domains
  ([Specification §2.2](../spec/v2_14.md),
  [Coding rules §2](../architecture/coding-rules.md)).
- No overselling and no duplicate business effects under contention,
  retries, duplicate delivery and restarts
  ([Coding rules §2](../architecture/coding-rules.md)).
- Module boundaries must be enforceable mechanically (no cross-module
  persistence access, no cycles)
  ([Specification §2.1](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- Strong consistency inside a local module transaction; eventual
  consistency only where the specification allows it
  ([Specification §2.3](../spec/v2_14.md)).
- The purchase critical path must not depend synchronously on AI,
  analytics, notifications, search projections or Kafka
  ([Specification §2.5](../spec/v2_14.md)).
- Delivery is at-least-once plus idempotent processing; no
  end-to-end exactly-once claim
  ([Specification §2.4](../spec/v2_14.md)).
- Reconciliation and manual correction must be possible without
  direct SQL against another module's tables
  ([Specification §3.12](../spec/v2_14.md)).

## Options

### Option 1 — One PostgreSQL cluster, one schema per owning module, public APIs only (chosen)

- Advantages:
  - Preserves logical ownership on one cluster: each module owns its
    schema and persistence layer; cross-module access only through
    typed application facades/ports with DTO/command/result
    ([Specification §2.1](../spec/v2_14.md)).
  - Local transactions stay local; no global ACID transaction across
    modules is needed
    ([Specification §2.3](../spec/v2_14.md)).
  - Physical separation later (per-module database or service
    extraction) is allowed without changing domain contracts.
- Disadvantages / risks:
  - Discipline is required: the shared cluster makes accidental
    cross-schema SQL easy, so ArchUnit and review gates must enforce
    the boundary.
  - A single cluster is a shared failure domain until a later,
    measurement-gated decision (ADR-022) changes topology.
- Consequences for modules, data, operations and delivery:
  - Six owning schemas on the MVP (`catalog`, `inventory`,
    `booking`, `payment`, `ticketing`, `fraud`) plus owner-held or
    operational-schema `reconciliation_cases` (see Decision).
  - `operations` owns no business data; operators act only through
    owner public APIs.

### Option 2 — Separate database per module / early service extraction

- Advantages:
  - Strongest physical isolation of data and deployment.
- Disadvantages / risks:
  - Premature for the MVP: no measurement evidence yet justifies
    extraction cost, distributed-transaction and operational
    complexity; the specification requires extraction to be justified
    by proven need and recorded in an ADR
    ([Specification §2.1](../spec/v2_14.md),
    [Specification §16](../spec/v2_14.md)).
  - Cross-module consistency and recovery would be harder before the
    domain contracts are stable.
- Consequences for modules, data, operations and delivery:
  - Rejected for the MVP. Revisit only by a measurement-gated ADR
    (ADR-003 extraction criteria, ADR-019+, ADR-022); service
    extraction is `OPEN — OQ-10` in
    [Risks register](../architecture/risks.md) (sprint 12) and is
    not decided by this ADR.

### Option 3 — Shared schema / shared entities across modules

- Advantages:
  - Simpler joins in the short term.
- Disadvantages / risks:
  - Directly violates data ownership: no cross-module SQL joins, no
    shared JPA entities, no foreign keys between module schemas
    ([Specification §2.1](../spec/v2_14.md),
    [Coding rules §3](../architecture/coding-rules.md)).
  - Destroys the ability to separate databases or extract a service
    without rewriting domain code.
- Consequences for modules, data, operations and delivery:
  - Rejected outright; inter-module references are stored as IDs and
    checked through the owning module's public contract.

## Decision

**Chosen: Option 1.** On the MVP there is one PostgreSQL cluster
with one schema per owning module, PostgreSQL is the authoritative
source for inventory and all transactional state, and cross-module
access happens only through public application APIs (no shared
entities, no cross-module SQL/JPA, no foreign keys between module
schemas). `fraud` is an internal module of `booking` with its own
schema and typed interface/port. `operations` is a read/admin
orchestrator with no business data of its own. Option 2 is rejected
for the MVP (revisit only by measurement-gated ADR; `OPEN — OQ-10`).
Option 3 is rejected outright.

### Authoritative owners (Specification §2.2, in order)

| # | Data | Authoritative owner |
|---|---|---|
| 1 | Events, venues, publication prices | Catalog module / Catalog schema |
| 2 | Seat status and quota | Inventory module / Inventory schema |
| 3 | Active offers and sales status | Inventory module (versioned projection of Catalog) |
| 4 | Order state and customer checkout | Booking module / Booking schema |
| 5 | Payment attempts, PSP operations and financial postings | Payment module / Payment schema |
| 6 | Issued tickets and use fact | Ticketing module / Ticketing schema |
| 7 | Operational cache / rate limit / lease | Redis, only when the corresponding stage is enabled; **not a source of truth** |
| 8 | Execution of long-running processes | Temporal |
| 9 | Domain history for integrations | Transactional Outbox of the corresponding module |
| 10 | Streaming analytics | ClickHouse, as a recoverable projection (extension) |
| 11 | Semantic index | AI module + pgvector, as a recoverable projection (extension) |

One PostgreSQL cluster at an early stage does not cancel logical
schema ownership. Cache, Temporal History, events, the analytics
database and the vector store never replace transactional sources
of truth. Redis, Kafka, ClickHouse and pgvector are projections or
operational mechanisms, never sources of truth.

Consistency and delivery follow
[Specification §2.3](../spec/v2_14.md) (strong consistency inside a
local module transaction for reservation/inventory status, quota
protection, payment attempt and Ledger posting fixation, idempotent
webhook handling, unique ticket issuance and one-time ticket
validation; eventual consistency only for catalog read models and
caches, ClickHouse analytics, fraud aggregations and behavioural
signals, AI index, notifications, search hints and recommendation
projections; distributed business processes run as Saga, no global
ACID transaction) and
[Specification §2.4](../spec/v2_14.md) (at-least-once for Outbox
relay, Kafka and CDC; idempotent consumers; no end-to-end
exactly-once claim; idempotency keys, unique operation identifiers,
inbox/outbox and reconciliation for external side effects).
Critical-path isolation follows
[Specification §2.5](../spec/v2_14.md): the critical path is
`Client → API Application → Booking Workflow → Inventory → Payment
→ Inventory confirmation → Ticketing`; Kafka is not required to
complete a purchase; AI, ClickHouse, notifications and extended
analytics are not synchronous purchase dependencies; Redis does not
decide final ticket availability.

### PostgreSQL schemas and table lists (Specification §6.1–§6.6)

The lists below are the minimal logical composition from the
specification, transferred without inventing tables or columns.
Where the specification names uniqueness rules, they are recorded
here as constraints; concrete DDL, columns, indexes and partial
unique-index forms are fixed in migrations.

#### Catalog — `catalog` schema (Specification §6.1)

- `events`
- `venues`
- `event_venue_config`
- `seating_sections`
- `seating_rows`
- `seats_catalog`
- `event_prices`
- `organizer_event_permissions`
- `outbox_events`

Catalog stores the seat layout and event description; actual seat
occupancy state lives in Inventory.

#### Inventory — `inventory` schema (Specification §6.2)

- `event_inventory` — GA counter per `(event_id, ticket_type_id)`
- `event_inventory_buckets` — only on proven contention
- `event_sales_state` — sales status and publication version
- `event_offers` — price-offer versions
- `event_seats` — Reserved Seating
- `inventory_reservations` — reservation header: `booking_id`,
  `reservation_id`, status, `hold_expires_at`, offer version
- `inventory_reservation_items` — seat IDs or GA quantity/units
- `inventory_commands` — idempotency / request hash / result
- `outbox_events`

Constraints named in the specification: uniqueness of
`reservation_id` is mandatory; conditional updates must check
`event_sales_state`, status, version and remaining quota in one
transaction. Recommended constraints: PK `(event_id, seat_id)` for
`event_seats` and PK `(event_id, ticket_type_id)` for
`event_inventory`; uniqueness of `reservation_id` and of the
corresponding operation; indexes on `status`, `hold_expires_at`,
`event_id`; conditional state transitions in transactions; audit of
releases and compensations.

#### Booking — `booking` schema (Specification §6.3)

- `bookings`
- `booking_items`
- `booking_item_units` — one record per quantity unit, used for
  unique Ticket issuance
- `booking_status_history`
- `booking_idempotency`
- `workflow_command_outbox` — durable Temporal Workflow start and
  Signal delivery
- `outbox_events`

`bookings` stores the stable `reservation_id` before the first
Inventory call. `booking_items` holds the immutable snapshot of
ticket name/type, quantity, unit price, currency, fees, offer
version and total; the price in an already created hold does not
change. For `booking_item_units`, unique `(booking_item_id,
unit_number)` and a stable `unit_id` are mandatory; Ticketing uses
`unit_id` as the idempotency/business reference.

#### Payment — `payment` schema (Specification §6.4)

- `payment_attempts`
- `payment_operations` — separate authorize / capture / void /
  refund operations
- `provider_webhook_inbox`
- `ledger_accounts`
- `ledger_transactions`
- `ledger_entries`
- `payment_idempotency`
- `payment_cancel_intents`
- `outbox_events`

Each external operation has a stable `operation_id`, idempotency
key, request hash, provider reference, amount/currency, status and
timestamps. Unique constraints must exclude a repeated capture or
refund for one operation ID. Ledger entries have a unique operation
reference/entry type; UPDATE/DELETE on ledger entries are forbidden
at the application level and, where possible, by database rights.

#### Ticketing — `ticketing` schema (Specification §6.5)

- `tickets`
- `ticket_validation_log`
- `ticket_issuance_requests`
- `ticket_status_history`
- `outbox_events`

Mandatory uniqueness: `ticket_id`;
`ticket_issuance_id + booking_item_unit_id`; one active ticket per
`event_id + seat_id` for Reserved Seating; one active ticket per
`booking_item_unit_id` for GA. The concrete form of partial unique
indexes is determined in the PostgreSQL migration.

#### Fraud — `fraud` schema (Specification §6.6)

`fraud` is an internal module of `booking` — **not a seventh
module** — implemented in the MVP as a Rule Engine without ML,
behind a separate typed interface/port and its own schema
([Specification §3.8](../spec/v2_14.md),
[Specification §2.5](../spec/v2_14.md)):

- `fraud_decisions`
- `fraud_rules`
- `user_restrictions`
- `audit_events`

Decisions are `ALLOW` / `REVIEW` / `DENY`, bounded by a hard
timeout. On Fraud unavailability a pre-defined policy by operation
type and risk applies — never unconditional allow-all and never a
checkout-wide block on any failure without an explicit business
decision. The Redis blocklist (with TTL and audit) is an
operational projection of sanctions, not the sole long-term store
of sanctions. Service extraction of Fraud is performed only when
needed (independent load or organizational reason). Fraud-refusal
guards, the terminal state after refusal and race precedence are
`OPEN — OQ-11`, `OPEN — OQ-12` and `OPEN — OQ-13` in
[Risks register](../architecture/risks.md) (closing ADR-010) and
are not decided by this ADR.

#### Operations — no schema of its own

`operations` has **no §6.x schema of its own** and owns no
Catalog, Inventory, Booking, Payment or Ticketing data. It is a
read/admin orchestrator only (authorization, audit, four-eyes
control) over reconciliation
([Specification §3.12](../spec/v2_14.md),
[Specification §7.1](../spec/v2_14.md) row 10). It performs no
direct reads or writes of other modules' tables and no direct SQL
repair. All corrective and manual commands go through the owning
module's public API (typed application interface/port). Operator
access is via the protected Admin API with the `admin:operations`
scope, a required reason and an audit trail; manual financial
adjustments require four-eyes control; any manual retry uses the
original operation ID. On the MVP reconciliation is a set of
workers inside the owner modules with a single reconciliation-case
model; no separate deployable service is created.

Reconciliation cases use the minimal `reconciliation_cases` model
from [Specification §3.12](../spec/v2_14.md), stored by the owner
of the detected aggregate or in a separate operational schema
([Specification §6.7.1](../spec/v2_14.md)), with actions only
through the owner's API:

- fields: `id`, `case_type`, `aggregate_type`, `aggregate_id`,
  `status`, `severity`, `detected_at`, `last_attempt_at`, `owner`,
  `attempt_count`, `next_attempt_at`, `resolution_type`,
  `resolution_reference`, `resolved_at`, `operator_id`, `reason`,
  `audit_reference`
- statuses: `OPEN`, `PROCESSING`, `RETRY_SCHEDULED`,
  `MANUAL_REVIEW`, `QUARANTINED`, `RESOLVED`
- processing one case is protected by lease / optimistic lock so a
  repeated worker does not execute one action twice

No `operations` schema or additional tables are invented here.

### Deferred: AI database

[Specification §6.7](../spec/v2_14.md) (`event_documents`,
`event_chunks`, `vector_embeddings` or pgvector columns,
`tool_call_audit`, `conversation_metadata` if needed) is an
extension/Advanced item, not an MVP schema decision. User secrets
and payment data are not passed into AI context. AI, ClickHouse
and pgvector remain recoverable projections, never sources of
truth.

## Consequences

### Positive

- Exactly one authoritative owner per data set, including the
  non-PostgreSQL rows explicitly marked as projections or process
  execution (Redis, Temporal, Outbox, ClickHouse, pgvector).
- Module boundaries are enforceable and testable (ArchUnit, no
  cross-module persistence imports), which keeps later extraction
  possible without rewriting domain contracts.
- Fraud and operations boundaries are unambiguous: fraud has its
  own schema and port inside booking; operations has no data of
  its own and cannot repair data by direct SQL.
- Reconciliation has a single minimal case model with a defined
  owner, lease protection and API-only actions.

### Negative / trade-offs

- One shared PostgreSQL cluster makes accidental cross-schema
  access technically possible; the boundary is a discipline and
  tooling obligation, not a physical guarantee, until extraction.
- Per-module schemas and public-API-only access add indirection
  compared with shared-schema joins.
- The single cluster is a shared failure domain for the MVP;
  topology, failover and extraction are deferred to ADR-022 /
  `OPEN — OQ-10`.

### Neutral / follow-up

- Column-level DDL, index forms, retention and the
  `reconciliation_cases` physical placement (owner schema vs.
  separate operational schema) are fixed in migrations and in
  ADR-007 / ADR-012 / ADR-016, not in this ADR.
- Idempotency record fields and retention are consolidated in
  ADR-005 (see
  [Specification §6.7.1](../spec/v2_14.md)).
- Fraud unavailability policy values by operation type and risk
  remain a business decision recorded with the Fraud implementation;
  this ADR fixes only that the policy must be pre-defined and must
  not be unconditional allow-all or checkout-wide block.

## Constraints

- A module accesses only its own tables through its own
  persistence layer; direct reading/changing of another module's
  tables and cross-module SQL JOINs are forbidden; no foreign keys
  between module schemas — inter-module references are IDs checked
  through the owner's public contract; no shared JPA entities or
  shared business services
  ([Specification §2.1](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- Module interaction is through application facade/port with
  DTO/command/result, not through another module's repository;
  dependencies point at public module APIs; cycles are forbidden
  and checked by ArchUnit
  ([Specification §2.1](../spec/v2_14.md)).
- A module transaction must not span a network call, PSP call or
  long-running work of another module; transaction boundaries stay
  local even in one process and one PostgreSQL cluster
  ([Specification §2.1](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- PostgreSQL is the authoritative source for inventory and all
  transactional state; cache, Temporal History, events, analytics
  DB and vector store never replace transactional sources of truth
  ([Specification §2.2](../spec/v2_14.md)).
- No overselling: one `(eventId, seatId)` has at most one active
  owner and per-`(eventId, ticketTypeId)` capacity never exceeds
  `TOTAL_CAPACITY`; `Booking.CONFIRMED` only after confirmed
  capture, Inventory `SOLD` and successful issuance for every
  order unit; no Inventory release while capture outcome is
  unknown
  ([Coding rules §2](../architecture/coding-rules.md)).
- Ledger is append-only double-entry; posted entries are never
  mutated — correct mistakes with compensating entries
  ([Coding rules §2](../architecture/coding-rules.md)).
- Release boundary: MVP is PostgreSQL, Temporal, Keycloak,
  Outbox/Inbox, PSP emulator, core ticket lifecycle, reconciliation,
  observability and tests. Kafka, Debezium, Redis, ClickHouse,
  Spring AI and pgvector are Release 1 / Advanced and are
  projections or operational mechanisms only; do not introduce
  future-stage infrastructure early
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).
- Money is integer minor units, never `float`/`double`; schema
  changes are versioned migrations (expand/contract);
  `ddl-auto=validate`, `open-in-view=false`
  ([Coding rules §4](../architecture/coding-rules.md)).
- `fraud` calls go only through its typed port under a hard
  timeout; unavailability uses a pre-defined per-operation-type /
  per-risk policy
  ([Specification §3.8](../spec/v2_14.md)).
- `operations` access requires `admin:operations`, a reason and an
  audit trail; manual financial adjustments require four-eyes
  control; manual retry uses the original operation ID; no direct
  SQL repair
  ([Specification §3.12](../spec/v2_14.md)).
- This ADR must be accepted before implementation of behaviour
  that depends on it; do not edit an accepted ADR to change its
  decision — record a superseding ADR instead
  ([Specification §16](../spec/v2_14.md)).

## Invariant and compatibility impact

This ADR **ratifies existing invariants** from the approved
specification and
[Coding rules](../architecture/coding-rules.md) §1–§2; it does not
change them. Explicitly: **no business invariant, state machine,
API, event, delivery semantics or idempotency rule changes** with
this ADR. It introduces no new table, column or DDL beyond the
minimal logical lists in
[Specification §6.1](../spec/v2_14.md)–[§6.6](../spec/v2_14.md)
and the `reconciliation_cases` model in
[Specification §3.12](../spec/v2_14.md). Schema, state and
contract changes land only in the module migrations and follow-up
ADRs (ADR-002, ADR-003, ADR-005, ADR-007, ADR-010, ADR-012,
ADR-016), each gated by its own acceptance.

## Migration

Greenfield: no existing production data migrates. Schemas are
created with their owning modules by versioned migrations
(expand/contract). Rollout order: create the owning schema and its
persistence layer together with the module; never create a schema
for a module that does not yet exist, and never create an
`operations` schema. Future changes to any schema go through
expand/contract migrations with backward compatibility; no
Hibernate DDL generation in deployed environments
([Coding rules §4](../architecture/coding-rules.md)). No data
backfill, dual-write or cutover is needed for this decision.

## Rollback

This is a decision-level record, not a deployable change, so there
is no runtime rollback. If the decision proves wrong, the
forward-fix path is a superseding ADR that records the new
decision, its evidence and its migration; this ADR is then marked
`SUPERSEDED`, never edited in place. Posted Ledger entries and
committed inventory transitions are **never rolled back**: any
correction is made by compensating entries and owner-module
commands through public APIs, under reconciliation where
applicable
([Coding rules §2](../architecture/coding-rules.md),
[Specification §3.12](../spec/v2_14.md)).

## Verification tests

No code or migration exists yet for this decision; the tests below
are the required evidence before the decision is considered
implemented. **No test is recorded as passed in this ADR** — each
must be run and its observed result recorded in the implementing
task's handoff.

- ArchUnit boundary tests — prove: no module imports another
  module's persistence package, repository or JPA entity; no
  dependency cycles; `domain` does not depend on Spring, JPA, REST,
  Temporal or messaging frameworks; `fraud` is reached only through
  its typed port. Command: `./gradlew test` (ArchUnit test task in
  the affected module build).
- PostgreSQL Testcontainers schema/ownership tests — prove: each
  §6.1–§6.6 table exists only in its owning schema; uniqueness
  constraints hold (Inventory `reservation_id`, Booking
  `(booking_item_id, unit_number)`, Ticketing issuance and active
  ticket uniqueness, Payment operation capture/refund uniqueness);
  no foreign keys exist between module schemas; conditional
  Inventory updates check sales state, status, version and quota in
  one transaction. Command: the module integration-test task run
  against PostgreSQL Testcontainers (H2 is not a substitute).
- Ownership/operations tests — prove: `operations` issues no
  direct reads/writes against other modules' tables and every
  corrective command goes through the owner's public API; a
  `reconciliation_cases` row is processed once under lease /
  optimistic lock. Command: `./gradlew test` (operations and
  owner-module integration tests).
- Documentation verification for this ADR itself: relative
  Markdown links resolve (`python tools/check_markdown_links.py`)
  and a grep completeness probe confirms every §2.2 row and every
  §6.1–§6.6 table name appears in this ADR.

## Approval record

Accepted by the project owner on 2027-01-01 after line-by-line review of
the diff (🔍 gate, task 1.6-01, Kanban card `t_0b27dd4a`). The
Orchestrator verified the diff and evidence independently before the
owner review; the `ACCEPTED` flip was recorded as a separate
integration commit after the approval was recorded on the card.
