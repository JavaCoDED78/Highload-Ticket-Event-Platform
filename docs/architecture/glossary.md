# Glossary

This glossary fixes the shared terminology for the domain and
architecture design phase (sprint plan block 1.2). It describes the
**approved baseline** — Technical Specification v2.14 and
`docs/architecture/coding-rules.md` — not code that exists yet. No
domain module has been implemented at the time this entry was written;
terms are added incrementally by the 1.2 tasks and must not be treated
as evidence of implementation.

Rules:

- Use the exact terms below; do not rename a concept in prose, code, or
  diagrams without an approved ADR.
- A definition here does not decide anything new. Decisions belong in
  ADRs; unresolved questions belong in `docs/architecture/risks.md`.
- When a later 1.2 task adds a term, add it under its own heading and
  link the source section; do not rewrite earlier definitions silently.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.2 (Глоссарий), tasks 1.2-01,
  1.2-02, 1.2-03, 1.2-04, and 1.2-05.
- `docs/spec/v2_14.md` — §2.1 (data ownership and module boundaries),
  §3 (Bounded Contexts and modules), §3.4.2 (General Admission),
  §3.4.3 (inventory states), §3.4.4 (Hold and TTL), §3.5 (Booking),
  §3.7 (Ticket Issuance & Validation), §3.12 (Reconciliation),
  §3.13 (deadlines and unknown-result checks), §4.3 (General Admission
  purchase), §4.4 (unknown payment result), §4.5 (cancellation and
  refund), §4.8 (event cancellation), §5.1 (Booking statuses),
  §5.4 (Ticket statuses), §5.5
  (invariants), §6.3 (Booking schema), §6.4 (Payment schema),
  §6.5 (Ticketing schema), §6.7.1 (Idempotency and Reconciliation),
  §13 (repository architecture), §14.1 (runtime roles).
- `docs/architecture/coding-rules.md` — §1 (MVP shape), §2 (Booking,
  payment, Inventory, and ticketing invariants), §3 (module ownership
  and dependency rules).
- `modules/AGENTS.md`, `modules/booking/AGENTS.md`,
  `modules/ticketing/AGENTS.md`, `applications/AGENTS.md` — local
  boundary rules.

## Module

A Gradle module under `modules/<name>` that owns one bounded context's
domain model, application use cases, persistence, PostgreSQL schema,
migrations, and Outbox/Inbox records. A module exposes typed public
application interfaces/ports and stable command/result DTOs; other
modules and applications may use it only through that public contract —
never through its `persistence` package, repository, or JPA entity.
`domain` inside a module must not depend on Spring, JPA, REST, Temporal,
or messaging frameworks.

In the MVP the modules are `catalog`, `inventory`, `booking`, `payment`,
`ticketing`, and `operations` (specification §3, §13). `libs/*` is not
a domain module: it holds reusable technical infrastructure only and
must not contain business logic.

## Service

A separately deployed unit with its own runtime/deployment, database
ownership, health/SLO, and contract tests. In the MVP there are **no
domain services**: the system is a Modular Monolith, and modules are
compiled separately but run inside the shared API/Worker applications.
Calling a module a "microservice" in the MVP is incorrect.

A module becomes a service only after a proven need (measured bottleneck,
isolation requirement, or independent release) and an approved ADR. On
extraction, its public application contract is replaced by a gRPC/HTTP
adapter and data ownership moves to a separate database; domain
invariants do not change (specification §2.1, §14.1).

## Bounded Context

A logical boundary with its own ubiquitous language, domain model, and
data ownership (one PostgreSQL schema). Contexts interact only through
public application contracts, IDs, and Outbox/Inbox records — no shared
entities, no cross-module SQL joins, no cross-schema foreign keys, and
no cyclic dependencies.

In the MVP each bounded context is implemented as exactly one module
(`catalog`, `inventory`, `booking`, `payment`, `ticketing`,
`operations`). The context is the logical unit; the module is its
current implementation. Extraction into a service (§Service) does not
change the context's boundaries or invariants.

## API role (API Application)

The deployable runtime role `applications/ticket-platform-api`: the
single external entry point exposing the REST/OpenAPI surface, security
and Keycloak integration, and runtime wiring of public module APIs.
Controllers stay thin — validate input, establish the security context,
call a module facade, map the result. The API role owns no domain data
and must not depend on module repositories or JPA entities.

The API role is a composition layer, not a bounded context and not a
service in the domain sense; it is scaled independently of the Worker
role (specification §3.1, §13, §14.1; `applications/AGENTS.md`).

## Worker role (Worker Application)

The separate runtime process `applications/ticket-platform-worker`:
Temporal Workers and Activities, the Command Dispatcher, the Payment
relay, webhook Inbox processing, and reconciliation jobs. It calls the
same typed public module interfaces as the API role and owns no domain
data or persistence.

The Worker role is a composition/wiring layer, not a bounded context.
It is deployed and scaled independently of the API role so that
Temporal activity load does not affect the request path; graceful
shutdown and bounded concurrency apply (specification §2.1, §2.5,
§14.1; `applications/AGENTS.md`).

## Distinctions at a glance

| Term | Kind | Owns data? | Deployed separately in MVP? |
|---|---|---|---|
| Bounded Context | Logical boundary (language, model, schema) | Yes — one schema | No |
| Module | Gradle implementation of one context | Yes — via its own persistence | No — runs inside API/Worker |
| Service | Extracted, separately deployed context | Yes — its own database | Only after ADR and extraction |
| API role | Runtime composition layer (`ticket-platform-api`) | No | Yes — independent runtime |
| Worker role | Runtime composition layer (`ticket-platform-worker`) | No | Yes — independent runtime |

## Inventory lifecycle terms (1.2-02)

The six terms below are Inventory operations over the five inventory
statuses `AVAILABLE`, `HELD`, `ALLOCATED`, `SOLD`, and `BLOCKED`
(specification §3.4.3; coding-rules §2, Inventory). The main chain is
`AVAILABLE → HELD → ALLOCATED → SOLD`; `Release` and `Return to sale`
move a resource back to `AVAILABLE`, but by different guards. PostgreSQL
in Inventory is the authority: a status changes only when an Inventory
transaction commits it. Each term states its resulting inventory status.

### Hold

The Inventory reservation operation that atomically moves a seat or a
General Admission quantity from `AVAILABLE` to `HELD` under a durable
`reservationId` with a `hold_expires_at` deadline (default TTL 10
minutes, no extension in the MVP). The `reservationId` is durably saved
before the first Inventory call and reused on every retry. The expiry
timestamp alone does not release the resource: the resource stays
`HELD` until an Inventory transaction commits the release.

**Inventory status: `HELD`.**

### Allocation

The Inventory transition that moves a resource from `HELD` to
`ALLOCATED` after a confirmed successful payment authorization, while
the hold is still valid and sales are open. The transition is a
conditional transaction checking `reservationId`, hold validity, and
sales state; the expiry/allocate race is won by exactly one transition.
An allocated resource cannot expire automatically.

**Inventory status: `ALLOCATED`.**

### Sale

The Inventory transition that moves a resource from `ALLOCATED` to
`SOLD` after a confirmed successful capture. The sale is recorded only
at this point; an unknown capture outcome leaves the resource
`ALLOCATED` until a trustworthy result and any required
reconciliation/compensation.

**Inventory status: `SOLD`.**

### Block

An administrative exclusion of a seat or General Admission quota from
sale: `AVAILABLE → BLOCKED`, only by an administrative command under
the applicable business rules. After a successful compensation and
voiding of the ticket, a sold resource may also move
`SOLD → BLOCKED` if sales are closed. A block is not a temporary
reservation: it has no hold TTL and is not created by a buyer.

**Inventory status: `BLOCKED`.**

### Release

The Inventory transaction that frees a pre-sale resource back to
`AVAILABLE`: `HELD → AVAILABLE` on expiry or cancellation, or
`ALLOCATED → AVAILABLE` only after a trustworthily established capture
failure or a successful `VOID` of the authorization. A release is
never based on the TTL alone or on an assumption while the capture
outcome is unknown. A release that wins before a hold creates a
`CANCELLED` reservation for that `reservationId`, so a later hold with
the same ID is rejected with `RESERVATION_CANCELLED`.

**Inventory status after release: `AVAILABLE`.**

### Return to sale

Restoring a resource that was sold or blocked to sellability:
`SOLD → AVAILABLE` only after a successful refund, voiding of all
active tickets, and while sales are open, or `BLOCKED → AVAILABLE`
only by an administrative command (unblock). Unlike `Release`, which
applies to pre-sale `HELD`/`ALLOCATED` resources, return to sale
applies after a sale or a block.

**Inventory status after return to sale: `AVAILABLE`.**

| Term | Transition | Resulting inventory status | Guard |
|---|---|---|---|
| Hold | `AVAILABLE → HELD` | `HELD` | Durable `reservationId`, `hold_expires_at` TTL |
| Allocation | `HELD → ALLOCATED` | `ALLOCATED` | Confirmed authorize, hold still valid, sales open |
| Sale | `ALLOCATED → SOLD` | `SOLD` | Confirmed capture |
| Block | `AVAILABLE → BLOCKED` (or `SOLD → BLOCKED`) | `BLOCKED` | Administrative command; `SOLD` path needs successful compensation and ticket voiding |
| Release | `HELD → AVAILABLE` or `ALLOCATED → AVAILABLE` | `AVAILABLE` | Expiry/cancellation, or confirmed capture failure / successful `VOID` |
| Return to sale | `SOLD → AVAILABLE` or `BLOCKED → AVAILABLE` | `AVAILABLE` | Successful refund + all active tickets voided + sales open, or administrative unblock |

## Booking and ticket terms (1.2-03)

The four terms below form one chain: a **Booking** contains
**booking items**; each booking item is expanded into
**`booking_item_unit`** records, one per unit of its `quantity`; and
Ticketing issues at most one active **ticket** per unit (or per
reserved seat). The first three terms are owned by the `booking`
module; the ticket is owned by `ticketing`. A booking item is a
quantity-bearing line, a `booking_item_unit` is the identity of one
single unit of that line, and a ticket is the admission credential
issued for a sold unit — the three are not interchangeable. The
`booking_item_unit` is not an Inventory resource and not a capacity
counter: availability is governed by Inventory (a seat or a General
Admission quota), while units only make issuance unique
(specification §3.4.2, §3.7, §4.3, §6.3, §6.5).

### Booking

The order aggregate owned by the `booking` module: it holds the
durable order state, status history, idempotency record, and the
stable `reservationId`, which is persisted before the first Inventory
call and reused on every retry. Temporal history restores execution
but does not replace Booking's state. The public statuses are the 11
in specification §5.1 (`HOLD_PENDING`, `HELD`, `PAYMENT_PENDING`,
`REQUIRES_ACTION`, `CONFIRMED`, `CANCEL_REQUESTED`, `CANCELLED`,
`EXPIRED`, `FAILED`, `COMPENSATION_PENDING`,
`RECONCILIATION_REQUIRED`); transitions are fixed by the canonical
table in ADR-010, not by this glossary.

**`CONFIRMED` only after confirmed capture, Inventory `SOLD`, and
successful issuance for every order unit.**

### Booking item

One purchasable line inside a Booking. It carries an immutable
snapshot of the ticket name/type, `quantity`, unit price, currency,
fees, offer version, and line total; the price in an already-created
hold does not change (specification §6.3). `quantity` is a count of
units to be sold — it is not itself a ticket, and it becomes
issuable only after it is expanded into `booking_item_unit` records.

### `booking_item_unit`

One record for each single unit of a booking item's `quantity`:
a booking item with `quantity = N` produces exactly `N` independent
`booking_item_unit` records, created in the same transaction as the
Booking in state `PENDING` (specification §3.4.2, §3.5.1, §4.3).
Each unit has a unique `(booking_item_id, unit_number)` pair and a
stable `unit_id`, which Ticketing uses as the idempotency/business
reference for issuance. If the Booking becomes `EXPIRED` or
`CANCELLED`, the units are marked cancelled/inactive and are not
passed to Ticketing. After a confirmed sale, Ticketing issues a
separate ticket for each active unit.

### Ticket

The admission credential owned by the `ticketing` module, issued
only after the required conditions are confirmed: confirmed capture
and Inventory `SOLD`. It has a unique `ticketId` and a stable
`ticketIssuanceId`, and is linked to the Booking, the Event, and
either a seat or a `booking_item_unit`. Statuses are `ISSUED`,
`USED`, `CANCELLED`, and `REFUNDED` (specification §5.4);
`ISSUED → USED` is a one-time atomic operation, at most once per
ticket even under concurrent scans. Issuance is idempotent per
unit/seat, so a retry produces no second ticket. The QR/token is an
unpredictable identifier without personal or payment data; the
database stores a token hash.

**At most one active ticket per `booking_item_unit` or reserved
seat.** For Reserved Seating the uniqueness anchor is
`(eventId, seatId)`; for General Admission it is
`booking_item_unit_id` (specification §3.7, §6.5).

#### 1-to-N relation

```
Booking (1)
 └─ booking items (N)
     └─ booking_item_units (N per item, N = quantity)
         └─ ticket (0..1 active per unit)
```

| Parent | Child | Cardinality | Rule |
|---|---|---|---|
| Booking | booking item | 1 → N | A Booking contains one or more purchasable lines, each with its own `quantity` and price snapshot. |
| booking item | `booking_item_unit` | 1 → N | Exactly `N` units, where `N` is the item's `quantity`; created atomically with the Booking. |
| `booking_item_unit` | ticket | 1 → 0..1 active | At most one active ticket per unit; a ticket appears only after a confirmed sale, one per active unit. Reserved Seating additionally enforces at most one active ticket per `(eventId, seatId)`. |

Example: a Booking with one General Admission item of `quantity = 3`
creates 3 `booking_item_unit` records and, after a confirmed sale,
3 separate tickets. A Booking with two seat items of `quantity = 1`
each creates 2 units and, after a confirmed sale, 2 tickets — one
per seat. In both cases the number of tickets equals the sum of the
quantities of the Booking's active items.

## Payment terms (1.2-04)

The five terms below are owned by the `payment` module
(coding-rules §3; specification §3.6, §6.4). A **payment attempt** is
the grouping record for one payment try; a **payment operation** is
one external action inside it. The remaining three terms are not
entities of their own: `operation_id` identifies one operation, the
**idempotency key** deduplicates retries within a scope, and the
**request hash** fingerprints the request content so a retry can be
told apart from a conflicting reuse of the same key. None of the
five may be substituted for another.

### Payment attempt

The `payment_attempts` record describing one attempt to pay for a
Booking, linked to that Booking by `booking_id` only (no cross-module
reference). An attempt groups the payment operations made for that
try — for example an `AUTHORIZE` followed by a `CAPTURE`, or an
`AUTHORIZE` later `VOID`ed. An attempt is not itself an external
action: it makes no PSP call, carries no `operation_id`, and its
outcome is established by the statuses of its operations. A retry of
an operation belongs to the original operation and does not create a
new attempt or a new operation.

### Payment operation

One external payment action recorded in `payment_operations`, of type
`AUTHORIZE`, `CAPTURE`, `VOID`, or `REFUND`. Each operation has its
own stable `operation_id`, idempotency key, request hash, status,
provider reference, amount/currency, and timestamps
(specification §6.4). Operation statuses include at least `CREATED`,
`SENT`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, and
`RECONCILIATION_REQUIRED`; `REQUIRES_ACTION` belongs to the
authorize/payment flow, not to a generic operation outcome. A
timeout, connection reset, crash, or lost response after the action
may have been sent is `UNKNOWN`, not `FAILED`, and must not create a
new operation with a new `operation_id`. Read-only status queries
(`getPaymentStatus`, `getOperationStatus`) are not payment
operations.

### `operation_id`

The stable, system-assigned identifier of one payment operation.
It is assigned when the operation record is durably created, before
the external effect, and is reused on every retry of that operation.
Unique constraints exclude a repeated capture or refund under one
`operation_id`. An `operation_id` identifies *which* operation was
created; it says nothing about whether the request content changed
(that is the request hash) and it is not the caller-supplied
deduplication key (that is the idempotency key).

### Idempotency key

The caller-supplied key that deduplicates retries of the same
intended operation within a scope. The scope is the user/tenant plus
operation type, and uniqueness is `(scope, idempotency_key)` —
the same key value in a different scope is a different record.
A repeat with the same key and the same request hash returns the
previously stored result without a new business effect; the same
key with a different request hash is a conflict, not a new
operation. The key is a lookup/deduplication handle, not the
identity of a created operation: once an operation exists it is
identified by its `operation_id`.

### Request hash

A fingerprint of the normalized request content for an operation,
stored with the idempotency record and compared on every retry. Its
only purpose is to distinguish "the same request repeated" (same
hash → return the original result) from "the same key reused for a
different request" (different hash → conflict). A request hash is
not an identity and not a secret: it identifies no operation, it
does not replace the idempotency key, and it is not itself a
deduplication key. The hash algorithm and content normalization are
not fixed by this glossary; they are decided in ADR-005.

| Term | Identity | Scope | Purpose |
|---|---|---|---|
| Payment attempt | One `payment_attempts` record | One payment try for one Booking | Group the operations of that try; no PSP call of its own |
| Payment operation | One `payment_operations` record | One external action (`AUTHORIZE`/`CAPTURE`/`VOID`/`REFUND`) | Record the action, its status, amount, and provider reference |
| `operation_id` | Stable ID of a created operation | The single operation it was assigned to | Identify and reuse the operation on retries; exclude duplicate capture/refund |
| Idempotency key | Caller-supplied key value | `(scope, idempotency_key)` | Deduplicate retries; return the original result or report a conflict |
| Request hash | Fingerprint of request content | One idempotency record / operation request | Tell a genuine retry apart from key reuse with different content |

Example: an `AUTHORIZE` operation is created with
`operation_id` `op-1` under idempotency key `k-1` in scope
`user-7/AUTHORIZE` and request hash `h-1`. A retry with key `k-1`
and hash `h-1` returns the stored result for `op-1`. The same key
`k-1` with a different amount — hence a different hash — is a
conflict. A transport timeout after sending `op-1` leaves `op-1`
`UNKNOWN`; it does not create `op-2`.

## Reconciliation and compensation terms (1.2-05)

The three terms below belong to failure recovery, not to the normal
purchase path. They are three different layers and none may be
substituted for another: an **unknown outcome** is the state of
knowledge about one external operation; a **reconciliation case** is
the durable work item that tracks a detected discrepancy, unknown
outcome, or stuck state until it is resolved; a **compensation unit**
is the granularity at which the effects of one Booking are undone
once a trustworthy result or a cancellation decision requires it.
An unknown outcome does not by itself authorize a release or a
compensation, a reconciliation case does not fix data directly, and
a compensation unit is neither a case nor a single PSP operation
(specification §3.12, §3.13, §4.4, §4.5, §4.8; coding-rules §2).

### Reconciliation case

A durable record in `reconciliation_cases` for one detected
inconsistency that a detecting worker has found and that still
needs resolution: a payment operation with an unknown status, an
`ALLOCATED` resource held too long, an expired `HELD` not released,
`SOLD` inventory without an issued ticket, a captured payment whose
Booking is unfinished, an unprocessed webhook, a Ledger/PSP
settlement mismatch, a stuck Saga compensation, an unfulfilled
`VOID`/`REFUND` intent, or an event stuck in `PUBLISHING` or
cancellation (specification §3.12). A case carries `id`,
`case_type`, `aggregate_type`, `aggregate_id`, `status`, `severity`,
`detected_at`, `last_attempt_at`, `owner`, `attempt_count`,
`next_attempt_at`, `resolution_type`, `resolution_reference`, and
`resolved_at`, plus `operator_id`, `reason`, and `audit_reference`
for manual decisions. Its statuses are `OPEN`, `PROCESSING`,
`RETRY_SCHEDULED`, `MANUAL_REVIEW`, `QUARANTINED`, and `RESOLVED`.

Each case has a data owner, a detecting worker, a maximum age, an
alert, a safe automatic action, and a criterion for moving to the
manual queue. Cases are stored by the owner of the detected
aggregate or in a separate operational schema, but every action is
executed only through the owning module's public API — never by
direct SQL or by rewriting another module's tables. The
`operations` module is only a read/admin orchestrator (authorization,
audit, four-eyes control); manual actions go through the protected
Admin API with `admin:operations`, a reason, and an audit trail, and
a manual retry uses the original `operation_id` (§Payment terms).
Processing one case is protected by a lease/optimistic lock, so two
workers or operators taking the same case execute its action once.
An open case does not stop automatic checks, and it does not
authorize freeing `ALLOCATED` while the financial outcome is
unknown. A case is not itself a Booking or Payment status: a
Booking or operation may show `RECONCILIATION_REQUIRED` while a
case is open, but the case is the separate, tracked record of the
work to resolve it.

### Unknown outcome

The state of knowledge about an external operation after the
operation may have been sent but no trustworthy result has been
received — for example a timeout, connection reset, crash, or lost
response. The operation is recorded as `UNKNOWN` (in the capture
flow, `UNKNOWN`/`PENDING_RECONCILIATION`) and is resolved only by a
provider status inquiry, a trustworthy webhook, or reconciliation
(specification §4.4, §3.13; coding-rules §2). An unknown outcome
is **not** `FAILED`, not success, and not a terminal refusal: the
domain outcome is kept separate from the transport error, and no
new operation or new `operation_id` is created for a retry of the
same operation. Until the result is trustworthy, no effect is
assumed: an unknown capture leaves Inventory `ALLOCATED` and must
not be released, while an unknown authorize may let `HELD` expire
by TTL with the `VOID` intent preserved for a late successful
authorize. Compensation starts only after a trustworthy failure
or a cancellation decision — never on the assumption that an
unknown operation failed.

### Compensation unit

The smallest independently executable and resumable unit of
compensating actions for **one Booking** (one order): undoing
that Booking's effects after a trustworthy failure or a
cancellation, through the owning modules' APIs/workflows — for
example `VOID` and release before confirmation, or, for a
confirmed order, voiding all unused tickets and then a full
refund via `RefundWorkflow` (specification §4.5, §4.8). A
compensation unit is not a single PSP operation and not a
reconciliation case: it is the set of compensating actions for
one order, tracked on that Booking (a Booking in compensation
may show `COMPENSATION_PENDING`, §5.1) and completed or resumed
independently of other orders. In a mass event cancellation each
order is one compensation unit, with checkpoint/progress, bounded
PSP parallelism, and resumption of only unfinished units — never
one giant transaction for the whole event. A unit for an order
with a `USED` ticket does not automatically refund that ticket;
used-ticket handling follows the approved organizer/event policy.

| Term | What it is | Scope | Resolved / completed by |
|---|---|---|---|
| Reconciliation case | Durable `reconciliation_cases` record of a detected discrepancy, unknown outcome, or stuck state | One detected aggregate (`aggregate_type` / `aggregate_id`) | Owner-module API action, automatic check or manual decision; recorded `resolution_type` / `resolution_reference` |
| Unknown outcome | State of knowledge: an operation may have been sent, no trustworthy result yet | One external operation (its original `operation_id`) | Provider inquiry, trustworthy webhook, or reconciliation — never by assumption |
| Compensation unit | Set of compensating actions undoing one Booking's effects | One Booking (one order) | Independent workflow execution, resumable per order; confirmed orders via `RefundWorkflow` |

Example: a capture times out, so the operation is `UNKNOWN` and
Inventory stays `ALLOCATED`. A detecting worker opens a
reconciliation case for that payment operation; repeated inquiries
and the eventual webhook resolve the case. Only if the inquiry
trustworthily shows failure does the compensation unit for that
one Booking run — `VOID`/release as applicable — while other
Bookings are unaffected.
