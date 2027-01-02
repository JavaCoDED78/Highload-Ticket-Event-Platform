# Event Envelope

Status: DRAFT

This document is the draft event envelope for domain events. Nothing
implements this envelope yet: there is no `.proto` definition, no
Outbox migration, and no producer or consumer using it. Do not treat
this draft as evidence that the envelope is in use.

This document defines the envelope shape only. It does not list event
types, topics, or partition keys.

Sources of truth (section numbers refer to
[docs/spec/v2_14.md](../spec/v2_14.md) unless a task is named):

- §7.2 — Transactional Outbox: minimal Outbox fields, including the
  `id` (UUID event), `bytea` Protobuf wire `payload`, and
  `traceparent`.
- §7.3 — Event Envelope: every domain event must contain the nine
  fields listed in §1 below.
- §7.3.1 — event format and contract evolution: Protobuf as the
  target contract format, MVP Outbox storage, and the Kafka/CDC-stage
  Apicurio Registry rules.
- §7.4, last-but-one paragraph — consumers check the aggregate
  version.
- [docs/plan/sprints_v2_14.md](../plan/sprints_v2_14.md) — task
  1.7-07 (this draft); task 1.7-08 owns the catalog of future event
  types per module; task 2.6-02 owns the `.proto` envelope
  description.

No register entries are mapped for task 1.7-07 in
`tools/risks_task_map.json`. The only deferred decision in this
document is ADR-017, which the specification itself assigns to a
future ADR (§7.3.1); it is recorded as `OPEN — ADR-017` in §3.

## 1. Envelope fields

Every domain event must contain exactly these nine fields, in this
order. All nine are required. No field is optional and no tenth field
is defined by this draft.

| # | Field | Required | Meaning |
|---|---|---|---|
| 1 | `eventId` | yes | Unique event identifier. UUID (§7.2: `id` — UUID event). |
| 2 | `eventType` | yes | Identifier of the event type. The catalog of event types is owned by task 1.7-08, not by this document. |
| 3 | `schemaVersion` | yes | Version of the event contract for this event type. |
| 4 | `aggregateType` | yes | Type of the aggregate the event belongs to. |
| 5 | `aggregateId` | yes | Identifier of the aggregate the event belongs to. |
| 6 | `aggregateVersion` | yes | Version of the aggregate at the time of the event. Consumers check the aggregate version (§7.4). No increment rule is defined in §7.3; none is invented here. |
| 7 | `occurredAt` | yes | Event time. No other timestamp field is defined. |
| 8 | `traceparent` | yes | W3C trace context propagated from the Outbox (§7.2 minimal Outbox fields). |
| 9 | `payload` | yes | Protobuf wire payload (§7.2: `bytea` with Protobuf wire payload; §7.3.1: Protobuf is the target contract format). Payloads are not JSON. |

### Mapping note: Outbox columns vs envelope fields

The §7.2 Outbox columns are snake_case (`aggregate_type`,
`aggregate_id`, `aggregate_version`, `event_type`, `schema_version`,
`occurred_at`) while the §7.3 envelope uses camelCase
(`aggregateType`, `aggregateId`, `aggregateVersion`, `eventType`,
`schemaVersion`, `occurredAt`). These are the same values in
different representations — not two different field sets. The Outbox
`id` corresponds to the envelope `eventId`; `payload` and
`traceparent` keep the same names in both lists.

### What this draft deliberately does not specify

- **Event types.** Task 1.7-08 owns the catalog of future event
  types per module (producer, aggregate, key per type). This
  document defines only the envelope shape.
- **Topics and keys.** §7.4 topics and partition keys are not
  defined here: no topic names and no partition keys.
- **Inbox and DLQ/Replay.** §7.5 Inbox and §7.6 DLQ/Replay
  mechanisms are not designed here. Only two consequences are
  noted: `eventId` enables inbox deduplication, and
  `schemaVersion` enables unknown/incompatible-schema quarantine.
  No such flow is specified in this document.
- **Field numbers, reserved ranges, subject names, and
  compatibility modes.** None are invented here; see §3.

## 2. Contract format (specification §7.3.1)

- The target contract format for domain events is Protobuf.
  Contracts live in `contracts/events/<context>/v1/*.proto`.
- `buf lint` and `buf breaking` apply after that pipeline exists.
  The pipeline does not exist yet, and no lint or breaking-change
  check is claimed to run.

## 3. MVP and Kafka/CDC stage

### MVP

- The Outbox stores event metadata (`eventId`, `eventType`,
  `schemaVersion`, the aggregate fields, `occurredAt`,
  `traceparent`) and the `payload`.
- Schema Registry is **not** an MVP infrastructure dependency.
  Early consumers use versioned generated Protobuf contracts
  bundled in the application.
- Kafka, Debezium/CDC, and Schema Registry are not MVP
  dependencies (§7.2).

### Kafka/CDC stage only

When the Kafka/CDC stage is reached, Apicurio Registry applies:

- subject/version policy is defined per topic;
- auto-registration in production is OFF;
- compatibility is checked in CI before producer rollout;
- incompatible changes get a new contract version and never reuse
  field numbers;
- replay uses the original bytes plus a schema/version reference;
- producers and consumers use a local schema cache and never call
  the registry inside a domain transaction.

### Deferred decision

The final subject-naming and compatibility-mode strategy is fixed
by **ADR-017 — OPEN decision** (§7.3.1, after the Apicurio version
and serializer format are chosen). This draft marks it
`OPEN — ADR-017` only and does not decide naming or compatibility
mode. No root `oneof` schema per topic is required; a separate
message type per event type is acceptable if the registry subject
strategy is clear. No field numbers, reserved ranges, subject
names, or compatibility modes are defined here.

## 4. Scope boundary

This task is a DRAFT document only. It introduces no code, no
migrations, no `.proto` files, and no infrastructure. Nothing in
this document changes a contract, schema, or state machine; the
`.proto` envelope description is task 2.6-02.
