# Future Event Types Catalog

Status: DRAFT

This document is a future-only catalog of event types per module.
Nothing is implemented yet: there is no producer, consumer, contract
file, Outbox migration, or Kafka topic for any event type listed here.
Do not treat this catalog as evidence that any event is published.

The envelope shape is owned by task 1.7-07
([`docs/events/envelope.md`](envelope.md), specification §7.3); this
catalog defines only event types, producers, aggregates, and keys.
Kafka, Debezium/CDC, and Schema Registry are NOT MVP dependencies
(§7.2). The §7.4 topics are *recommended* Kafka topics
(«Рекомендуемые Kafka topics»), not mandatory MVP topics.

## Sources

Section numbers refer to
[`docs/spec/v2_14.md`](../spec/v2_14.md) unless a task is named:

- §2.4 — delivery semantics: at-least-once, idempotent consumers, no
  end-to-end exactly-once claim.
- §3.3 — Catalog & Event Management (sales lifecycle
  `DRAFT → PUBLISHING → ON_SALE → SALES_CLOSED` or `CANCELLED`;
  `ON_SALE` only after Inventory confirmation).
- §3.4 — Inventory & Reservation; §3.5 — Booking & Workflow;
  §3.6 / §3.6.1 — Payment & Ledger and its operations; §3.7 —
  Ticketing; §3.8 — Fraud (internal module of Booking in MVP);
  §3.9 — Stream Analytics (consumer only); §3.11 — Notification
  (Release 1 consumer only).
- §5.1 — Booking states; §5.2 — Payment flow; §5.3 — Inventory
  states; §5.4 — Ticket states.
- §7.2 — Transactional Outbox: the owning module writes the state
  change and the Outbox event in one local ACID transaction.
- §7.3 / §7.3.1 — envelope and Protobuf target format.
- §7.4 — recommended topics, keys, one event per reservation
  position, consumers check the aggregate version, and no single key
  for all topics.
- [`docs/plan/sprints_v2_14.md`](../plan/sprints_v2_14.md) — task
  1.7-08 (this catalog); task 1.7-07 owns the envelope draft.

No register entries are mapped for task 1.7-08 in
`tools/risks_task_map.json`.

## Naming convention (PIN DECISION)

The specification does NOT name individual event types. Every
event-type name in this catalog is a DRAFT PROPOSAL derived from the
§5 state sets, the §3.3 sales lifecycle, and the §7.4 topic purposes.
It is not a quotation from the specification.

Naming convention (PIN DECISION):
`<context>.<aggregate>.<past-tense>.v1`, where `<context>` is the §7.4
topic prefix (`catalog`, `booking`, `inventory`, `payment`, `ticket`,
`fraud`), e.g. `booking.confirmed.v1`.

## General rules

- **Producer = owning module only.** Only the module that owns the
  aggregate may produce its events; no module produces events from
  another module's data (§2.1, §3 module ownership).
- **Outbox in the same local transaction.** The producer writes the
  state change and the Outbox event in one local ACID transaction
  (§7.2). No transaction is held across a network call.
- **Key = ordering key from §7.4.** The key orders events of one
  aggregate only; there is no single key for all topics (§7.4).
- **One event per reservation position.** A multi-seat reservation
  publishes one event per position (§7.4).
- **Consumers check `aggregateVersion`** (§7.4, envelope field 6).
- **At-least-once + idempotent processing** (§2.4). No exactly-once
  claim is made.

## Catalog

Topic: `catalog.event.v1` — key `eventId` (§7.4).

| Event type | Producer | Aggregate | Key | Trigger | Source |
|---|---|---|---|---|---|
| `catalog.event.published.v1` | Catalog | Event (`eventId`) | `eventId` | Entry to `ON_SALE`, only after Inventory confirmation | §3.3; §7.4 |
| `catalog.event.sales_closed.v1` | Catalog | Event (`eventId`) | `eventId` | Entry to `SALES_CLOSED` | §3.3; §7.4 |
| `catalog.event.cancelled.v1` | Catalog | Event (`eventId`) | `eventId` | Entry to `CANCELLED` | §3.3; §7.4 |

## Inventory

Topic: `inventory.reservation.v1` — key `(eventId, seatId)` for
Reserved Seating; `(eventId, ticketTypeId)` for General Admission
(§7.4).

| Event type | Producer | Aggregate | Key | Trigger | Source |
|---|---|---|---|---|---|
| `inventory.reservation.held.v1` | Inventory | Reservation (`reservationId`) | `(eventId, seatId)` — Reserved Seating; `(eventId, ticketTypeId)` — General Admission | Entry to `HELD` | §5.3; §7.4 |
| `inventory.reservation.released.v1` | Inventory | Reservation (`reservationId`) | `(eventId, seatId)` — Reserved Seating; `(eventId, ticketTypeId)` — General Admission | Release from `HELD` back to `AVAILABLE` | §5.3; §7.4 |
| `inventory.reservation.allocated.v1` | Inventory | Reservation (`reservationId`) | `(eventId, seatId)` — Reserved Seating; `(eventId, ticketTypeId)` — General Admission | Entry to `ALLOCATED` | §5.3; §7.4 |
| `inventory.reservation.sold.v1` | Inventory | Reservation (`reservationId`) | `(eventId, seatId)` — Reserved Seating; `(eventId, ticketTypeId)` — General Admission | Entry to `SOLD` | §5.3; §7.4 |

## Booking

Topic: `booking.lifecycle.v1` — key `bookingId` (§7.4).

| Event type | Producer | Aggregate | Key | Trigger | Source |
|---|---|---|---|---|---|
| `booking.created.v1` | Booking | Booking (`bookingId`) | `bookingId` | Entry to `HOLD_PENDING` | §5.1; §7.4 |
| `booking.held.v1` | Booking | Booking (`bookingId`) | `bookingId` | Entry to `HELD` | §5.1; §7.4 |
| `booking.confirmed.v1` | Booking | Booking (`bookingId`) | `bookingId` | Entry to `CONFIRMED` | §5.1; §7.4 |
| `booking.cancelled.v1` | Booking | Booking (`bookingId`) | `bookingId` | Entry to `CANCELLED` | §5.1; §7.4 |
| `booking.expired.v1` | Booking | Booking (`bookingId`) | `bookingId` | Entry to `EXPIRED` | §5.1; §7.4 |
| `booking.failed.v1` | Booking | Booking (`bookingId`) | `bookingId` | Entry to `FAILED` | §5.1; §7.4 |

## Payment

Topic: `payment.lifecycle.v1` — key `paymentId` (§7.4). One row per
§3.6.1 operation outcome. Operation-level statuses (`SENT`,
`SUCCEEDED`, `UNKNOWN`, …) are NOT separate payment events.

| Event type | Producer | Aggregate | Key | Trigger | Source |
|---|---|---|---|---|---|
| `payment.authorized.v1` | Payment | Payment (`paymentId`) | `paymentId` | Entry to `AUTHORIZED` (`authorize` outcome) | §3.6.1; §5.2; §7.4 |
| `payment.captured.v1` | Payment | Payment (`paymentId`) | `paymentId` | Entry to `CAPTURED` (`capture` outcome) | §3.6.1; §5.2; §7.4 |
| `payment.voided.v1` | Payment | Payment (`paymentId`) | `paymentId` | Entry to `VOIDED` (`void` outcome) | §3.6.1; §5.2; §7.4 |
| `payment.refunded.v1` | Payment | Payment (`paymentId`) | `paymentId` | Entry to `REFUNDED` (`refund` outcome) | §3.6.1; §5.2; §7.4 |
| `payment.failed.v1` | Payment | Payment (`paymentId`) | `paymentId` | Entry to `FAILED` | §3.6.1; §5.2; §7.4 |

## Ticketing

Topic: `ticket.lifecycle.v1` — key `ticketId` (§7.4). Exactly the
§5.4 transitions.

| Event type | Producer | Aggregate | Key | Trigger | Source |
|---|---|---|---|---|---|
| `ticket.issued.v1` | Ticketing | Ticket (`ticketId`) | `ticketId` | Entry to `ISSUED` | §5.4; §7.4 |
| `ticket.used.v1` | Ticketing | Ticket (`ticketId`) | `ticketId` | `ISSUED → USED` (one-time) | §5.4; §7.4 |
| `ticket.cancelled.v1` | Ticketing | Ticket (`ticketId`) | `ticketId` | Entry to `CANCELLED` | §5.4; §7.4 |
| `ticket.refunded.v1` | Ticketing | Ticket (`ticketId`) | `ticketId` | Entry to `REFUNDED` | §5.4; §7.4 |

## Fraud

Topic: `fraud.decision.v1` — key `userId` or `requestId` (§7.4).
Producer: Fraud — an internal module of Booking in MVP (§3.8). The
event carries the §3.8 decision (`ALLOW` / `REVIEW` / `DENY`).

| Event type | Producer | Aggregate | Key | Trigger | Source |
|---|---|---|---|---|---|
| `fraud.decision_made.v1` | Fraud | FraudDecision (`userId` or `requestId`) | `userId` or `requestId` | Decision made: `ALLOW` / `REVIEW` / `DENY` | §3.8; §7.4 |

## Unassigned topics

§7.4 lists two further topics, but the specification names no
producer or aggregate owner for either. They are recorded here only,
not placed in any module table. Notification is a Release 1 consumer
(§3.11) and Stream Analytics is a consumer (§3.9); neither is
invented as a producer. This is a specification gap.

| Topic | Key | Purpose (§7.4) | Producer |
|---|---|---|---|
| `user.activity.v1` | `userId` | Behavioral events | not named in spec — open |
| `notification.request.v1` | `notificationId` | Notification delivery commands | not named in spec — open |

## What this draft deliberately does not specify

- **Envelope fields.** Owned by task 1.7-07
  ([`docs/events/envelope.md`](envelope.md)).
- **Payload schemas, contract files, field numbers, subject naming,
  and compatibility modes.** Deferred: `OPEN — ADR-017` (§7.3.1).
  Nothing is decided here beyond that marker.
- **Topics beyond the 8 in §7.4.** None are added.
- **Inbox, DLQ, and Replay design** (§7.5 / §7.6 — other tasks).
- **Commands.** Workflow command names are commands, not events, and
  are not catalogued here.
- **Ledger events.** No specification basis exists for them.
- **Consumers and analytics producers.** §3.9 Stream Analytics and
  §3.11 Notification are consumers; no consumer design is included.
- **Envelope field changes.** None are proposed.

## Scope boundary

This task is a DRAFT document only. It introduces no code, no
migrations, no contract files, and no infrastructure. Nothing in this
document changes a contract, schema, or state machine.
