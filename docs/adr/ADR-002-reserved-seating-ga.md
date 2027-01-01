# ADR-002: Reserved Seating and General Admission, quantity/unit model

- **Status:** `ACCEPTED`
- **Date:** 2027-01-01
- **Owner:** `01-domain-system-architect`
- **Decision owner:** project owner (line-by-line review, 🔍 gate, task 1.6-02)
- **Related task:** 1.6-02
- **Specification references:** [Specification §1.3](../spec/v2_14.md), [Specification §2.2](../spec/v2_14.md), [Specification §3.4.1](../spec/v2_14.md), [Specification §3.4.2](../spec/v2_14.md), [Specification §3.4.3](../spec/v2_14.md), [Specification §3.4.4](../spec/v2_14.md), [Specification §3.4.4.1](../spec/v2_14.md), [Specification §3.4.6](../spec/v2_14.md), [Specification §3.5.1](../spec/v2_14.md), [Specification §4.2](../spec/v2_14.md), [Specification §4.3](../spec/v2_14.md), [Specification §5.5](../spec/v2_14.md), [Specification §6.2](../spec/v2_14.md), [Specification §6.3](../spec/v2_14.md), [Specification §6.5](../spec/v2_14.md), [Specification §7.1](../spec/v2_14.md), [Specification §16](../spec/v2_14.md)
- **Supersedes:** None
- **Superseded by:** None

## Context

This ADR fixes, for the MVP, the Reserved Seating and General
Admission (GA) quantity/unit model already specified in
[Specification §3.4.1](../spec/v2_14.md)–
[§3.4.4.1](../spec/v2_14.md) and
[§4.2](../spec/v2_14.md)–[§4.3](../spec/v2_14.md), and the
schema lists in [Specification §6.2](../spec/v2_14.md),
[§6.3](../spec/v2_14.md) and
[§6.5](../spec/v2_14.md). It is the Stage 0 ADR listed for this
decision in [Specification §16](../spec/v2_14.md) (ADR-002:
Reserved Seating and General Admission, quantity/unit model).
It is written for sprint-plan block 1.6, task 1.6-02, which
depends on blocks 1.3, 1.4 and 1.5. It builds on
[ADR-001](ADR-001-source-of-truth.md) (source of truth, module
ownership, PostgreSQL schemas): Inventory owns seat status and
quota, Booking owns order state, Ticketing owns issued tickets
and the use fact.

**Facts** (from the sources above):

- The platform supports exactly two sale types
  ([Specification §1.3](../spec/v2_14.md)): **Reserved Seating**
  — a ticket is bound to a specific seat (section, row, seat) —
  and **General Admission** — a ticket is sold from a ticket-type
  quota, the pair `(eventId, ticketTypeId)`, with no fixed seat.
  Both models support the same external Booking scenario but
  have different internal availability mechanisms.
- Reserved Seating is keyed by a per-seat row: minimal entity
  `event_id`, `seat_id`, `status`, `reservation_id`,
  `hold_expires_at`, `version`; primary key
  `(event_id, seat_id)`; reservation atomically moves selected
  available seats `AVAILABLE → HELD`
  ([Specification §3.4.1](../spec/v2_14.md)).
- GA availability is an authoritative Inventory counter per
  `(eventId, ticketTypeId)`; each ticket type has its own quota
  and a single type is a special case of the same model. The
  base reserve is a conditional atomic SQL update checking
  `available_quantity >= requested_quantity`, fixing a separate
  reservation with a quantity
  ([Specification §3.4.2](../spec/v2_14.md)).
- Both models share the five inventory states `AVAILABLE`,
  `HELD`, `ALLOCATED`, `SOLD`, `BLOCKED` and the main chain
  `AVAILABLE → HELD → ALLOCATED → SOLD`
  ([Specification §3.4.3](../spec/v2_14.md)).
- The GA counter invariant, separately for each
  `(eventId, ticketTypeId)`, is
  `AVAILABLE + HELD + ALLOCATED + SOLD + BLOCKED = TOTAL_CAPACITY`,
  with all counters non-negative; `HELD` includes expired but
  not yet released reservations, so TTL alone changes no
  counter ([Specification §3.4.6](../spec/v2_14.md),
  [Specification §4.3](../spec/v2_14.md),
  [Specification §5.5](../spec/v2_14.md)).
- For a GA Booking item with `quantity = N`, exactly `N`
  independent `booking_item_units` are created in Booking in
  state `PENDING` in the same transaction as Booking creation
  (`HOLD_PENDING`); on `EXPIRED`/`CANCELLED` they are marked
  cancelled/inactive and are not passed to Ticketing; after a
  confirmed sale Ticketing issues one ticket per active unit
  ([Specification §3.4.2](../spec/v2_14.md),
  [Specification §4.3](../spec/v2_14.md),
  [Specification §5.5](../spec/v2_14.md)).
- `booking_item_units` are ticket/order-unit identity, not an
  additional capacity counter: they do not turn GA into
  Reserved Seating — availability stays governed by the
  ticket-type quota ([Specification §4.3](../spec/v2_14.md)).
- Caller → owner contract ([Specification §7.1](../spec/v2_14.md),
  [Architecture modules](../architecture/modules.md)):
  Booking Workflow → Inventory (`hold`, `allocate`, `sold`,
  `release`, availability); Catalog → Inventory (publication,
  quotas, prices, close sales); REST adapter → Inventory is
  read/organizer-only, `reserve` is executed by Booking
  Workflow.
- The risks register records `R-01` (overselling under
  contention: same `(eventId, seatId)` or GA capacity above
  `TOTAL_CAPACITY`) and `R-04` (duplicate active ticket for one
  unit/seat) as `Open`, with no evidence yet — no Inventory or
  Ticketing code exists
  ([Risks register](../architecture/risks.md)).

**Assumptions** (marked, not facts):

- **Assumption:** the MVP uses a single transactional GA
  counter row per `(eventId, ticketTypeId)`; buckets/shards are
  not introduced unless a load test proves contention and a
  measurable gain. This is a measurement-gated deferral, not a
  pre-decided sharding design
  ([Specification §3.4.2](../spec/v2_14.md)).
- **Assumption:** column-level DDL, index forms, partial unique
  index forms and locking mechanics will be fixed in the module
  migrations and in ADR-007/ADR-009, not invented in this ADR
  ([Specification §6.2](../spec/v2_14.md),
  [Specification §6.5](../spec/v2_14.md)).

## Decision drivers

- No overselling: one `(eventId, seatId)` has at most one
  active owner; per-`(eventId, ticketTypeId)` capacity never
  exceeds `TOTAL_CAPACITY`
  ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §5.5](../spec/v2_14.md)).
- PostgreSQL is the authoritative source for inventory; caches,
  Temporal history, Kafka and analytics projections never
  decide availability
  ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §2.2](../spec/v2_14.md)).
- One seat / one GA position must produce at most one active
  ticket; GA quantity `N` must produce exactly `N` units and,
  after a confirmed sale, `N` tickets
  ([Specification §5.5](../spec/v2_14.md),
  [Specification §6.5](../spec/v2_14.md)).
- The two sale types must share one external Booking flow
  (same `POST /bookings`, `reservationId`, hold/allocate/sold/
  release lifecycle) while keeping different internal
  availability accounting
  ([Specification §1.3](../spec/v2_14.md),
  [Specification §4.2](../spec/v2_14.md),
  [Specification §4.3](../spec/v2_14.md)).
- A hold expiry timestamp does not itself release inventory;
  release is committed by an Inventory transaction, and unknown
  capture outcome keeps the resource `ALLOCATED`
  ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §3.4.4](../spec/v2_14.md)).
- Delivery is at-least-once plus idempotent processing: a
  repeated command with the same `reservationId` and payload
  returns the previously fixed result; a different payload is a
  conflict ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §3.4.2](../spec/v2_14.md)).

## Options

### Option 1 — Dual model: per-seat rows for Reserved Seating, per-`(eventId, ticketTypeId)` counter for GA, `booking_item_units` as ticket identity only (chosen)

- Advantages:
  - Matches the specification exactly: seat identity where a
    seat exists, quota accounting where none does
    ([Specification §3.4.1](../spec/v2_14.md),
    [Specification §3.4.2](../spec/v2_14.md)).
  - The conditional atomic update on one counter row gives a
    simple, auditable no-overselling proof for GA, and the
    per-seat conditional `AVAILABLE → HELD` transition gives the
    same proof for Reserved Seating.
  - `booking_item_units` give Ticketing a stable, unique unit
    identity (`unit_id`, unique `(booking_item_id, unit_number)`)
    without pretending that GA units are seats or a second
    capacity source ([Specification §6.3](../spec/v2_14.md),
    [Specification §4.3](../spec/v2_14.md)).
- Disadvantages / risks:
  - Two availability mechanisms must be implemented and tested
    separately (per-seat lock ordering vs. counter conditional
    update); a shared abstraction must not blur their guards.
  - The single GA counter row is a potential hot spot under
    extreme contention; the mitigation is measurement-gated
    (buckets only on proven contention), not speculative
    sharding ([Specification §3.4.2](../spec/v2_14.md)).
- Consequences for modules, data, operations and delivery:
  - Inventory owns `event_seats` (Reserved Seating) and
    `event_inventory` (GA counter per
    `(event_id, ticket_type_id)`) plus the shared reservation
    header/items and command idempotency records
    ([Specification §6.2](../spec/v2_14.md)); Booking owns
    `booking_item_units` ([Specification §6.3](../spec/v2_14.md));
    Ticketing enforces one active ticket per `event_id + seat_id`
    or per `booking_item_unit_id`
    ([Specification §6.5](../spec/v2_14.md)).
  - Both models use the same five inventory states and the same
    hold/allocate/sold/release commands, so the Booking
    Workflow and the sweeper stay model-agnostic apart from the
    availability guard.

### Option 2 — Materialise every GA unit as a pseudo-seat row

- Advantages:
  - One row-based availability mechanism for both sale types.
- Disadvantages / risks:
  - Directly contradicts the specification: `booking_item_units`
    are not a capacity counter and do not turn GA into Reserved
    Seating; availability is by quota
    ([Specification §4.3](../spec/v2_14.md),
    [Specification §3.4.2](../spec/v2_14.md)).
  - Creates `TOTAL_CAPACITY` rows per ticket type and turns
    every GA hold into a multi-row lock-ordering problem
    identical to a full-venue hold.
  - Breaks the quota-change rule, which is addressed by
    `(eventId, ticketTypeId)` and touches only `AVAILABLE`
    ([Specification §3.4.4.1](../spec/v2_14.md)).
- Consequences for modules, data, operations and delivery:
  - Rejected. GA stays counter-based; units stay in Booking as
    ticket identity.

### Option 3 — Single global counter (or cache/Redis authority) for all availability

- Advantages:
  - Simplest aggregate accounting.
- Disadvantages / risks:
  - Cannot distinguish ticket types or seats: GA quotas are per
    `(eventId, ticketTypeId)` and Reserved Seating is per
    `(eventId, seatId)`; a global counter would oversell one
    type/seat while another is empty.
  - A cache/Redis authority violates the inventory source of
    truth: PostgreSQL is authoritative, and Redis (not required
    for MVP) never decides availability
    ([Coding rules §2](../architecture/coding-rules.md),
    [Specification §3.4.5](../spec/v2_14.md)).
- Consequences for modules, data, operations and delivery:
  - Rejected outright. Availability is decided only by the
    owning Inventory rows in PostgreSQL.

## Decision

**Chosen: Option 1.** The MVP uses a dual availability model
under one shared inventory lifecycle:

### Reserved Seating — identity is the seat

- The inventory unit is the seat row keyed by
  `(event_id, seat_id)` with fields `event_id`, `seat_id`,
  `status`, `reservation_id`, `hold_expires_at`, `version`
  ([Specification §3.4.1](../spec/v2_14.md),
  [Specification §6.2](../spec/v2_14.md) `event_seats`).
- Reservation atomically moves the selected available seats
  `AVAILABLE → HELD` in one local transaction. For multiple
  seats, rows are locked/updated in a stable order; if any
  seat is unavailable, the whole operation rolls back when the
  business request requires all-or-nothing. The command uses
  an idempotency key and `reservationId`
  ([Specification §3.4.1](../spec/v2_14.md)).
- Invariant: one `(eventId, seatId)` has at most one active
  owner; one seat cannot belong to two reservations
  ([Specification §5.5](../spec/v2_14.md)).
- Ticketing uniqueness: one active ticket per
  `event_id + seat_id`
  ([Specification §6.5](../spec/v2_14.md)).

### General Admission — identity is the quota; units are ticket identity only

- The inventory unit is the authoritative counter per
  `(eventId, ticketTypeId)` (PK `(event_id, ticket_type_id)`
  for `event_inventory`), each ticket type having its own
  quota; a single type is a special case of the same model
  ([Specification §3.4.2](../spec/v2_14.md),
  [Specification §6.2](../spec/v2_14.md)).
- Reserve is one conditional atomic update checking
  `available_quantity >= requested_quantity`, fixing a
  separate reservation with a quantity. The counter update is
  the last action of the transaction, after the reservation,
  command and Outbox inserts have been flushed to the database
  ([Specification §3.4.2](../spec/v2_14.md)). Concrete locking
  mechanics, `fillfactor` and index forms are deferred to
  ADR-007/ADR-009 (see Deferred).
- The MVP uses the transactional counter. Buckets/shards
  (`event_inventory_buckets`) are introduced only if a load
  test confirms contention and a measurable gain
  ([Specification §3.4.2](../spec/v2_14.md),
  [Specification §6.2](../spec/v2_14.md)). The trigger is
  measurement evidence, not a pre-decided design (see
  Deferred).
- For a GA Booking item with `quantity = N`, exactly `N`
  independent `booking_item_units` are created in Booking in
  state `PENDING` in the same transaction as Booking creation
  (`HOLD_PENDING`). Unique `(booking_item_id, unit_number)`
  and a stable `unit_id` are mandatory; Ticketing uses
  `unit_id` as the idempotency/business reference
  ([Specification §3.4.2](../spec/v2_14.md),
  [Specification §6.3](../spec/v2_14.md)).
- On Booking `EXPIRED`/`CANCELLED`, the units are marked
  cancelled/inactive and are not passed to Ticketing. After a
  confirmed sale, Ticketing issues one separate ticket per
  active unit; issuance idempotency applies per unit, and
  uniqueness of `ticketing.tickets.booking_item_unit_id` is
  mandatory ([Specification §3.4.2](../spec/v2_14.md),
  [Specification §6.5](../spec/v2_14.md)).
- `booking_item_units` are **not** an additional capacity
  counter and do **not** turn GA into Reserved Seating:
  availability is governed only by the ticket-type quota
  ([Specification §4.3](../spec/v2_14.md)).

### Shared lifecycle, reservation identity and quota rules

- Both models use the five states `AVAILABLE`, `HELD`,
  `ALLOCATED`, `SOLD`, `BLOCKED` and the main chain
  `AVAILABLE → HELD → ALLOCATED → SOLD`; transitions are
  conditional updates checking current status, `version` and
  `reservationId`
  ([Specification §3.4.3](../spec/v2_14.md)).
- `hold_expires_at` is authoritative in PostgreSQL; default
  TTL is 10 minutes with no extension in the MVP. Expiry
  releases only via a committed Inventory transaction while
  the resource is still `HELD`, the `reservationId` matches
  and `hold_expires_at <= database_now()`; an expired but
  unreleased GA reservation still counts in `HELD`
  ([Specification §3.4.4](../spec/v2_14.md)).
- `reservationId` is durably saved in Booking before the first
  Inventory call; every retry uses the same ID. The Inventory
  reservation header stores `booking_id`, `reservation_id`,
  status, `hold_expires_at` and offer version; reservation
  items store seat IDs or GA quantity/units
  ([Specification §3.5.1](../spec/v2_14.md),
  [Specification §6.2](../spec/v2_14.md)). A repeated command
  with the same `reservationId` and payload returns the
  previously fixed result; a different payload is a conflict
  ([Specification §3.4.2](../spec/v2_14.md)).
- Release-before-hold: a `release` for an unknown
  `reservationId` creates a reservation in status `CANCELLED`
  without changing seats or counters; a later `hold` with that
  ID is rejected with `RESERVATION_CANCELLED`
  ([Specification §3.4.3](../spec/v2_14.md)).
- GA quota change addresses a specific
  `(eventId, ticketTypeId)`. A reduction touches only
  `AVAILABLE` and is rejected if the new quota is below
  `HELD + ALLOCATED + SOLD + BLOCKED` for that type; an
  increase adds available remainder
  ([Specification §3.4.4.1](../spec/v2_14.md)).
- Sales closure first atomically changes `event_sales_state`,
  after which new hold/allocate are rejected; active `HELD`
  are released by separate idempotent commands; `ALLOCATED`
  is not released automatically on unknown payment result
  ([Specification §3.4.4.1](../spec/v2_14.md)).
- Purchase flows are otherwise identical
  ([Specification §4.2](../spec/v2_14.md) Reserved Seating,
  [Specification §4.3](../spec/v2_14.md) GA): Booking creates
  the order `HOLD_PENDING` with a stable `reservationId`,
  Inventory holds, Payment authorizes, Inventory allocates,
  Payment captures, Inventory sells, Ticketing issues and
  Booking becomes `CONFIRMED` only after confirmed capture,
  Inventory `SOLD` and successful issuance for every order
  unit ([Coding rules §2](../architecture/coding-rules.md)).

### Deferred (not decided by this ADR)

- **GA buckets/shards** — measurement-gated only: introduce
  only if a load test confirms contention and a measurable
  gain (ADR-009; sprint 3.9 k6 benchmark, sprint 10.5). No
  bucket layout, shard key or threshold is pre-decided here.
- **`fillfactor`, index forms and locking details** — ADR-007
  (JPA boundaries, conditional updates, locking, migrations)
  and ADR-009; column-level DDL and partial unique index
  forms are fixed in the module migrations.
- **`AVAILABLE → BLOCKED` / `BLOCKED → AVAILABLE` business
  rules** — `OPEN — OQ-14` in
  [Risks register](../architecture/risks.md), owner
  `01-domain-system-architect`. This ADR fixes only that the
  transitions are administrative-command-only; it does not
  decide who may block/unblock, when, or side effects.
- **Partial refunds of individual GA units / seats** — future
  extension, out of MVP; whether partial refunds are needed
  at all is `OPEN — OQ-07`
  ([Risks register](../architecture/risks.md)).
- **Peak load profile** (`OPEN — OQ-01`, owner
  `09-performance-engineer`) — the load evidence that would
  gate any future bucket decision does not exist yet.

## Consequences

### Positive

- Availability accounting is provably per seat and per
  ticket-type quota, so overselling can be tested as a
  single invariant per model (`R-01`).
- GA quantity `N` has an exact, testable mapping to `N`
  units and `N` tickets, closing the duplicate-ticket risk
  (`R-04`) by unit identity rather than by seat identity.
- One shared state machine, reservation identity and
  hold/allocate/sold/release command set keep the Booking
  Workflow and sweeper uniform across both sale types.
- The counter-first GA design keeps the hot path to one
  conditional update per hold, with the expensive multi-row
  lock ordering confined to Reserved Seating.

### Negative / trade-offs

- Two availability mechanisms must be implemented, reviewed
  and load-tested separately; a common abstraction that
  hides the different guards would be a correctness risk.
- A single GA counter row per `(eventId, ticketTypeId)` can
  become a hot spot; the accepted mitigation is
  measurement-gated buckets, so MVP throughput for one hot
  ticket type is bounded until evidence justifies sharding.
- `booking_item_units` add a Booking write of `N` rows per
  GA item; this is deliberate ticket-identity work, not
  availability work, and must not be "optimised" away by
  collapsing units into a bare quantity.

### Neutral / follow-up

- `fillfactor`, secondary-index prohibitions on the counter
  table, locking mechanics and partial unique index forms are
  fixed in ADR-007/ADR-009 and the migrations.
- Hold-expiry ownership, sweeper and release-before-hold
  mechanics are detailed in ADR-008; this ADR fixes only the
  model they operate on.
- The `AVAILABLE ↔ BLOCKED` admin rules remain
  `OPEN — OQ-14`; no admin command may be implemented on the
  assumption that this ADR decided them.

## Constraints

- Inventory owns seat status and quota; Booking owns order
  state and `booking_item_units`; Ticketing owns issued
  tickets and the use fact. A module accesses only its own
  tables; no cross-module SQL joins, shared entities or
  foreign keys between schemas
  ([Specification §2.2](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- `hold`, `allocate`, `sold`, `release` and availability are
  called by Booking Workflow through Inventory's public
  contract; the REST adapter → Inventory row is
  read/organizer-only and `reserve` is not exposed to the REST
  adapter ([Specification §7.1](../spec/v2_14.md),
  [Architecture modules](../architecture/modules.md)).
- Publication, quotas, prices and sales closure go
  Catalog → Inventory; a quota change addresses exactly one
  `(eventId, ticketTypeId)` pair
  ([Specification §7.1](../spec/v2_14.md),
  [Specification §3.4.4.1](../spec/v2_14.md)).
- PostgreSQL is the authoritative source for inventory; Redis,
  caches, Temporal history, Kafka and analytics projections
  never decide availability or release a hold
  ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §3.4.5](../spec/v2_14.md)).
- `reservationId` is durably saved before the first Inventory
  call; every retry uses the same ID; a release that wins
  before a late hold prevents that ID from creating a new
  hold ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §3.4.3](../spec/v2_14.md)).
- Hold expiry alone changes no state; release is a committed
  Inventory transaction; while capture outcome is unknown the
  resource stays `ALLOCATED` and is never released on
  assumption; a late successful authorize after expiry or
  cancellation is voided, never re-held
  ([Coding rules §2](../architecture/coding-rules.md),
  [Specification §3.4.4](../spec/v2_14.md)).
- `Booking.CONFIRMED` only after confirmed capture, Inventory
  `SOLD` and successful issuance for every order unit
  ([Coding rules §2](../architecture/coding-rules.md)).
- Transaction boundaries stay local to one owning module;
  Inventory persists the business change and its Outbox event
  in the same local transaction; schema changes are versioned
  migrations (expand/contract), `ddl-auto=validate`,
  `open-in-view=false`
  ([Coding rules §4](../architecture/coding-rules.md)).
- Release boundary: Reserved Seating and GA are MVP; Redis,
  Kafka, Admission Control and buckets are Release 1 /
  measurement-gated only. Do not introduce future-stage
  infrastructure early
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).
- This ADR must be accepted before implementation of
  behaviour that depends on it; do not edit an accepted ADR
  to change its decision — record a superseding ADR instead
  ([Specification §16](../spec/v2_14.md)).

## Invariant and compatibility impact

This ADR **ratifies existing invariants** from the approved
specification and
[Coding rules](../architecture/coding-rules.md) §2; it does
not change them. Explicitly: **no business invariant, state
machine, API, event, delivery semantics or idempotency rule
changes** with this ADR. The five inventory states, the main
chain `AVAILABLE → HELD → ALLOCATED → SOLD`, the
`reservationId` protocol and the
`AVAILABLE + HELD + ALLOCATED + SOLD + BLOCKED = TOTAL_CAPACITY`
GA invariant are exactly as specified in
[Specification §3.4.3](../spec/v2_14.md)–
[§3.4.4](../spec/v2_14.md),
[§4.3](../spec/v2_14.md) and
[§5.5](../spec/v2_14.md). It introduces no new table, column
or DDL beyond the minimal logical lists in
[Specification §6.2](../spec/v2_14.md)–
[§6.5](../spec/v2_14.md); the concrete DDL, index forms and
partial unique indexes land only in the module migrations and
ADR-007/ADR-009. `booking_item_units` semantics (one record
per quantity unit, unique `(booking_item_id, unit_number)`,
stable `unit_id`) are as in
[Specification §6.3](../spec/v2_14.md).

## Migration

Greenfield: no existing production data migrates. The model
is created with its owning modules by versioned migrations
(expand/contract): Inventory schema tables `event_seats`,
`event_inventory`, `event_inventory_buckets` (only on proven
contention), `event_sales_state`, `event_offers`,
`inventory_reservations`, `inventory_reservation_items`,
`inventory_commands`, `outbox_events`
([Specification §6.2](../spec/v2_14.md)); Booking schema
`booking_item_units` alongside `bookings` and `booking_items`
([Specification §6.3](../spec/v2_14.md)); Ticketing schema
`tickets` with the §6.5 uniqueness rules
([Specification §6.5](../spec/v2_14.md)). Publication
initialises inventory idempotently by `(eventId, version)`,
including per-type quotas; a repeated publication command
must not duplicate seats or quotas
([Specification §3.4.6](../spec/v2_14.md)). No data backfill,
dual-write or cutover is needed. Rollout order: create the
owning schema and its persistence layer together with the
module; never create a schema for a module that does not yet
exist; no Hibernate DDL generation in deployed environments
([Coding rules §4](../architecture/coding-rules.md)).

## Rollback

This is a decision-level record, not a deployable change, so
there is no runtime rollback. If the decision proves wrong,
the forward-fix path is a superseding ADR that records the
new decision, its evidence and its migration; this ADR is
then marked `SUPERSEDED`, never edited in place. Committed
inventory transitions are **never rolled back**: any
correction is made by compensating owner-module commands
through public APIs (release, refund, `VOID`), under
reconciliation where applicable, and a `SOLD` seat or GA
position is returned only through the specified
`SOLD → AVAILABLE` / `SOLD → BLOCKED` paths after successful
refund/compensation and annulment of all active tickets
([Specification §3.4.3](../spec/v2_14.md),
[Coding rules §2](../architecture/coding-rules.md)).

## Verification tests

No code or migration exists yet for this decision; the tests
below are the required evidence before the decision is
considered implemented. **No test is recorded as passed in
this ADR** — each must be run and its observed result
recorded in the implementing task's handoff. The table names,
for each claim, the concrete test, the sprint/task that will
write it and the CI job that will enforce it.

| Claim (invariant) | Concrete test | Sprint / task | CI job |
|---|---|---|---|
| Two buyers on one seat: exactly one succeeds | Concurrent hold test, 100 repetitions, barrier harness | Sprint 3, task 3.8-02 (sprint 3.8, scenario 1) | Job 2.8-03 (Testcontainers integration and migrations); unit tests via job 2.8-01 |
| GA: `N` buyers on `M` tickets sell at most `M`; counters reconcile | Concurrent GA hold test with SQL counter assertion | Sprint 3, tasks 3.8-03 and 3.8-08 (`AVAILABLE+HELD+ALLOCATED+SOLD+BLOCKED = TOTAL_CAPACITY` after each GA test) | Job 2.8-03 |
| GA reserve guard: `available_quantity >= requested_quantity` enforced atomically; 0 rows → `SOLD_OUT` and rollback | Conditional-update integration test | Sprint 3, task 3.6-02 | Job 2.8-03 |
| Repeated reserve does not create a second reservation | Idempotency / duplicate reserve test | Sprint 3, task 3.8-04; parallel hold/release serialised by unique `reservation_id` in task 3.6-09 | Job 2.8-03 |
| Release before hold: `CANCELLED` reservation, no seat/counter change; later hold → `RESERVATION_CANCELLED` | Release-before-hold tests (Reserved Seating and GA) | Sprint 3, tasks 3.6-07, 3.6-08, 3.8-07 (scenario 31) | Job 2.8-03 |
| Expired-but-unreleased GA reservation still counts in `HELD`; expiry vs allocate has exactly one outcome | Sweeper / expiry-vs-allocate tests, 100 repetitions | Sprint 3, tasks 3.7-04, 3.8-05 (scenario 4) | Job 2.8-03 |
| GA quantity `N` → exactly `N` `booking_item_units` (`PENDING`, unique `(booking_item_id, unit_number)`, stable `unit_id`); units deactivated on `EXPIRED`/`CANCELLED` and not passed to Ticketing | Booking creation / unit-count integration tests | Sprint 3 (GA model, tasks 3.6) and sprint 4b Booking foundation; unit-count assertions with the sprint 3.8 harness | Job 2.8-03 |
| GA quantity `N` → `N` tickets, idempotent per unit; Reserved Seating issuance idempotent per seat | `issueTickets` idempotency tests | Sprint 6, tasks 6.2-05 (Reserved Seating) and 6.2-06 (GA per unit, scenario 27); partial-failure continuation in task 6.2-07 | Job 2.8-03 |
| One active ticket per `event_id + seat_id` / per `booking_item_unit_id`; `ISSUED → USED` at most once under concurrent scans | Uniqueness and parallel-scan tests, 100 repetitions | Sprint 6, tasks 6.2 (issuance) and 6.4-04, 6.4-07 (scenario 11) | Job 2.8-03 |
| Quota reduction touches only `AVAILABLE` and is rejected below `HELD + ALLOCATED + SOLD + BLOCKED`; increase adds available remainder | Quota-change integration tests addressed by `(eventId, ticketTypeId)` | Sprint 3, block 3.4 (initialisation and management) and ADR-009 (quota change) | Job 2.8-03 |
| Module boundaries: Inventory/Booking/Ticketing access only their own persistence | ArchUnit boundary tests | Sprint 2, block 2.3; job 2.8-02 (ArchUnit) | Job 2.8-02 |

Commands, once the implementing code exists:

```bash
./gradlew test
```

(ArchUnit task via job 2.8-02; PostgreSQL Testcontainers
integration and migration tasks via job 2.8-03. H2 is not a
substitute for PostgreSQL semantics.)

Documentation verification for this ADR itself:

```bash
python tools/check_markdown_links.py
```

Observed results of these checks for this draft are recorded
in the task handoff, not claimed here.

## Approval record

Accepted by the project owner on 2027-01-01 after line-by-line review of
the diff (🔍 gate, task 1.6-02, Kanban card `t_35ee7d68`). The
Orchestrator verified the diff and evidence independently before the
owner review; the `ACCEPTED` flip was recorded as a separate
integration commit after the approval was recorded on the card.
