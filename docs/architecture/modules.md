# Module Interfaces — Ticket & Event Platform

> Status: design-phase artifact for sprint plan block **1.3**
> (tasks **1.3-04**, **1.3-05**, **1.3-06**, and **1.3-07**). This file describes the approved baseline in
> Technical Specification v2.14. No module shown here has been
> implemented yet; this file is not evidence of implementation.

## Purpose

Transfer, without omission, duplication, or alteration, the
caller → owner → operations table from
[specification §7.1](../spec/v2_14.md) (synchronous interfaces and
internal contracts). Rows are kept in the §7.1 order. Where §7.1
names discrete operations, the *Operations* column lists them
separately; where §7.1 gives a purpose in prose, the *Operations*
column restates that purpose as operations without adding new
callers, owners, or operations.

The `fraud` section (task 1.3-06) is written in
[Fraud](#fraud) below. The `operations` section (task 1.3-07)
is written in [Operations](#operations) below.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.3, tasks 1.3-04, 1.3-05,
  1.3-06, and 1.3-07 (dependency on block 1.2 satisfied: all 1.2 tasks are marked
  done).
- [Specification §2.2](../spec/v2_14.md) — sources of truth: the
  data-ownership table and the logical schema-ownership constraint
  preserved in [Data ownership](#data-ownership).
- [Specification §7.1](../spec/v2_14.md) — synchronous interfaces
  and internal contracts: the caller → owner table, the
  REST/OpenAPI and typed-interface rules, and the constraints
  preserved in [Constraints](#constraints-from-71).
- [Specification §3.8](../spec/v2_14.md) and
  [Specification §6.6](../spec/v2_14.md) — the Fraud Module
  (responsibility, Rule Engine placement, signals, decisions,
  unavailability policy, Redis blocklist) and the Fraud DB
  tables, preserved in [Fraud](#fraud); §2.5 states that the
  Fraud Rule Engine in the MVP is part of Booking with a hard
  timeout and an explicit `ALLOW`/`REVIEW`/`DENY` error policy.
- [Specification §3.12](../spec/v2_14.md) and
  [Specification §6.7.1](../spec/v2_14.md) — Reconciliation:
  the Must Have priority, workers inside owner modules with a
  single reconciliation-case model and no separate deployable
  service, `modules/operations` as a read/admin orchestrator
  issuing owner-module commands through their public APIs, the
  mandatory checks, the `reconciliation_cases` model, statuses,
  lease/optimistic lock, protected Admin API access, and the
  rule that an open case does not free `ALLOCATED` while the
  financial outcome is unknown, preserved in
  [Operations](#operations); §6.7.1 also states that
  reconciliation cases are physically stored by the owner of the
  detected aggregate or in a separate operational schema, with
  actions only through the owner's API.
- [Module dependencies diagram](../diagrams/module-dependencies.md)
  — task 1.3-03 (module-to-module dependency graph; this table
  additionally covers the REST, PSP webhook, and Admin API
  callers, which are adapters, not modules).

## Caller → owner → operations

| # | Caller → Owner | Operations |
|---|---|---|
| 1 | REST adapter → Catalog | Search and manage events |
| 2 | REST adapter → Booking | Checkout, status, cancel |
| 3 | REST adapter → Inventory | Permitted read / organizer operations only; `reserve` is executed by Booking Workflow |
| 4 | REST adapter → Ticketing | Ticket validation (check a ticket) |
| 5 | PSP webhook adapter → Payment | Verify and durably save the webhook |
| 6 | Booking Workflow → Inventory | `hold`, `allocate`, `sold`, `release`, availability |
| 7 | Booking Workflow → Payment | `authorize`, `capture`, `void`, `refund`, status |
| 8 | Booking Workflow → Ticketing | `issue`, `cancel`, `lookup` |
| 9 | Catalog → Inventory | Publication, quotas, prices, close sales |
| 10 | Admin API → Reconciliation | View a case and permitted commands through the data owners |

## Constraints from §7.1

- On the MVP the external API is REST/OpenAPI. Internal calls
  between modules of the Modular Monolith use typed application
  interfaces/ports; they do not perform direct reads of other
  modules' tables.
- The REST adapter → Inventory row is read/organizer-only:
  `reserve` is executed by Booking Workflow, not by the REST
  adapter.
- The PSP webhook adapter durably saves the webhook before
  acknowledging it.
- For every external call and any future inter-service call:
  timeout/deadline, concurrency limit, trace context, and correct
  classification of an unknown outcome are mandatory.

## Data ownership

Transfer, without omission, duplication, or alteration, the
sources-of-truth table from [specification §2.2](../spec/v2_14.md).
Rows are kept in the §2.2 order; every row has exactly one
authoritative owner.

| # | Data | Authoritative owner |
|---|---|---|
| 1 | Events, venues, publication prices | Catalog module / Catalog schema |
| 2 | Seat status and quota | Inventory module / Inventory schema |
| 3 | Active offers and sales status | Inventory module (versioned projection of Catalog) |
| 4 | Order state and customer checkout | Booking module / Booking schema |
| 5 | Payment attempts, PSP operations and financial postings | Payment module / Payment schema |
| 6 | Issued tickets and use fact | Ticketing module / Ticketing schema |
| 7 | Operational cache / rate limit / lease | Redis, only when the corresponding stage is enabled; not a source of truth |
| 8 | Execution of long-running processes | Temporal |
| 9 | Domain history for integrations | Transactional Outbox of the corresponding module |
| 10 | Streaming analytics | ClickHouse, as a recoverable projection (extension) |
| 11 | Semantic index | AI module + pgvector, as a recoverable projection (extension) |

Constraint from §2.2:

- One PostgreSQL cluster at an early stage does not cancel logical
  schema ownership. Cache, Temporal History, events, the analytics
  database, and the vector store do not replace transactional
  sources of truth.

## Fraud

Transfer, without omission, duplication, or alteration, the
Fraud Module description from
[specification §3.8](../spec/v2_14.md), the Fraud DB from
[specification §6.6](../spec/v2_14.md), and the §2.5 statement
on the Fraud Rule Engine in the MVP.

**Placement.** `fraud` is not a seventh module. In the MVP it is
a Rule Engine without ML, an internal module of `booking`, behind
a separate interface and a separate data schema. Extraction into
a separate service is performed only when needed; external
extraction is not required until independent load or an
organizational reason appears.

**Responsibility.** Assessing the risk of user/buyer activity
and issuing decisions.

**Separate interface.** Callers use `fraud` only through a typed
application interface/port, as with other internal module calls.
`fraud` performs no direct reads of other modules' tables, and
other modules perform no direct reads of `fraud` tables.

**Own schema.** The `fraud` schema owns, in §6.6 order:

- `fraud_decisions`;
- `fraud_rules`;
- `user_restrictions`;
- `audit_events`.

**Signals.** Examples of signals given in §3.8:

- frequency of requests and reservation attempts;
- share of unsuccessful reservations;
- anomalous IP/user/device activity;
- a large number of different seats or events in a short period;
- suspicious temporal patterns.

**Decisions and bounded time.** A Fraud Check answer must be
bounded in time — a hard timeout in the MVP — and have clear
decisions:

- `ALLOW`;
- `REVIEW`;
- `DENY`.

**Unavailability policy.** When Fraud is unavailable, a
pre-defined policy by operation type and risk applies. All
operations must not be unconditionally allowed, and the whole
checkout must not be blocked on any failure, without an explicit
business decision.

**Redis blocklist.** Blocking decisions may be recorded in a
Redis blocklist with TTL and audit. The Redis blocklist is an
operational mechanism — an operational projection of sanctions,
not the sole long-term store of sanctions.

## Operations

Transfer, without omission, duplication, or alteration, the
Reconciliation description from
[specification §3.12](../spec/v2_14.md), the reconciliation-case
storage statement from
[specification §6.7.1](../spec/v2_14.md), and the §7.1 row 10
and typed-interface rule preserved above.

**Read/admin orchestrator only.** `operations` is only a
read/admin orchestrator — authorization, audit, and four-eyes
control — for reconciliation cases. It owns no Catalog,
Inventory, Booking, Payment, or Ticketing data. It performs no
direct reads or writes of other modules' tables and does no
direct SQL repair: reconciliation does not rewrite other
modules' tables and does not fix data by direct SQL.

**No separate deployable service on the MVP.** Reconciliation
is Must Have. On the MVP it is a set of workers inside the
owner modules and a single reconciliation-case model; a
separate deployable service is not created.

**Commands through the owning module's public API.** All
corrective and manual commands go through the owning module's
public API — a typed application interface/port, as with other
internal module calls (§7.1). The Admin API → Reconciliation
row is: view a case and permitted commands through the data
owners. `operations` issues owner-module commands through
their public APIs, never changing other modules' tables
directly.

**Mandatory checks.** The §3.12 mandatory checks are:

- Booking created, but the hold is not completed / not found;
- Inventory hold exists, but Booking does not confirm its state;
- Payment captured, but Booking is not finished;
- Payment/operation has an unknown status;
- Inventory `ALLOCATED` longer than the permitted time;
- an expired `HELD` is not released;
- `SOLD` inventory without an issued Ticket;
- Ticket issued with a mismatched Booking/Payment;
- webhook saved, but not processed;
- Ledger or PSP settlement discrepancy;
- stuck Saga compensation;
- unfulfilled `VOID`/`REFUND` intent;
- an event stuck in `PUBLISHING` or cancellation.

For each case, the data owner, detecting worker, maximum age,
alert, safe automatic action, and criterion for moving to the
manual queue are specified.

**Case model.** The minimal `reconciliation_cases` model (§3.12)
is:

- `id`, `case_type`, `aggregate_type`, `aggregate_id`;
- `status`, `severity`, `detected_at`, `last_attempt_at`;
- `owner`, `attempt_count`, `next_attempt_at`;
- `resolution_type`, `resolution_reference`, `resolved_at`;
- `operator_id`, `reason`, `audit_reference` for manual decisions.

Statuses: `OPEN`, `PROCESSING`, `RETRY_SCHEDULED`,
`MANUAL_REVIEW`, `QUARANTINED`, `RESOLVED`. Processing one
case is protected by a lease/optimistic lock, so a repeated
worker does not execute one action twice; one case action
executes once. Cases are physically stored by the owner of the
detected aggregate or in a separate operational schema (§6.7.1);
actions are executed only through the owner's API.

**Operator access.** The operator works through the protected
Admin API / operational panel, not through direct SQL. Access
is limited to `admin:operations`; actions require a reason and
an audit trail. Manual financial adjustments in production
require four-eyes control — separation of the initiator and
the approving person. Any manual retry uses the original
operation ID.

**Open case.** An open case does not cancel automatic checks.
`ALLOCATED` must not be freed while the result of the financial
operation is unknown.

## Verification

Row-by-row completeness against §7.1 (10 rows, §7.1 order, no
rows omitted, duplicated, or altered) and the Markdown link check
are recorded in the task handoff for 1.3-04 (exact commands and
observed results). Row-by-row completeness against §2.2 (11 rows,
§2.2 order, Data → Authoritative owner pairs identical, exactly
one owner per row) and the Markdown link check are recorded in the
task handoff for 1.3-05 (exact commands and observed results).
Completeness of the Fraud section against §3.8, §6.6, and §2.5
(placement inside `booking`, the four §6.6 tables, separate
interface, `ALLOW`/`REVIEW`/`DENY` decisions with bounded time,
pre-defined unavailability policy, and the Redis blocklist as an
operational projection) and the Markdown link check are recorded
in the task handoff for 1.3-06 (exact commands and observed
results). Completeness of the Operations section against
§3.12, §6.7.1, and §7.1 row 10 (read/admin orchestrator only
with no direct access to other modules' tables, workers inside
owner modules and no separate deployable service on the MVP,
commands through the owning module's public API, the 13
mandatory checks, the `reconciliation_cases` fields and
`OPEN`/`PROCESSING`/`RETRY_SCHEDULED`/`MANUAL_REVIEW`/
`QUARANTINED`/`RESOLVED` statuses with lease/optimistic lock,
storage by aggregate owner or separate operational schema,
protected Admin API with `admin:operations`, reason and audit
trail, four-eyes control, original operation ID on manual
retry, and no freeing of `ALLOCATED` while the financial
outcome is unknown) and the Markdown link check are recorded
in the task handoff for 1.3-07 (exact commands and observed
results).
