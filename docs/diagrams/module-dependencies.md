# Module Dependencies — Ticket & Event Platform

> Status: design-phase artifact for sprint plan block **1.3**
> (task **1.3-03**). This diagram describes the approved baseline in
> Technical Specification v2.14. No module shown here has been
> implemented yet; this file is not evidence of implementation.

## Purpose

Show every dependency between the six bounded-context modules —
`catalog`, `inventory`, `booking`, `payment`, `ticketing`, and
`operations` — and prove that the resulting graph is acyclic and
contains no `payment → booking` edge. The six modules run inside the
API and Worker applications as a modular monolith (see the C4
Container diagram, task 1.3-02); this file covers only
module-to-module dependencies, not container or actor connections.

## Edge semantics

An arrow `A --> B` means **A depends on B's public application
contract**: A calls B only through B's typed public
application interface/port with command/result DTOs. It never means
direct table access, importing B's `persistence` package, repository,
or JPA entity, a cross-module SQL join, or a shared entity
(coding-rules §3; specification §2.1, §14). Arrows point from caller
(dependent) to owner (dependency). Transactional Outbox/Inbox records
and the Worker relay are asynchronous wiring, **not** module
dependencies, and are shown separately in
[View 2](#view-2--application-composition-not-module-dependencies).

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.3, task 1.3-03 (dependency
  on block 1.2 satisfied: all 1.2 tasks are marked done).
- `docs/spec/v2_14.md` — §2.1 (module boundaries, acyclicity),
  §2.2 (single owner per data), §2.5 (critical path and the
  Payment-to-Booking relay without a `payment → booking`
  dependency), §3.3 (Catalog publishes to Inventory),
  §3.5 (Booking Workflow calls Inventory, Payment, Ticketing),
  §3.6 (Payment contract; no Booking dependency), §3.7 (Ticketing
  issuance), §3.12 (operations as read/admin orchestrator calling
  owners through their public APIs), §7.1 (synchronous interfaces
  and internal contracts), §14 (dependency rules).
- `docs/architecture/coding-rules.md` — §3 (module ownership and
  dependency rules), §5 (Activities call module application
  services).
- `docs/architecture/glossary.md` — Module and Bounded Context
  (fixed in block 1.2).
- `modules/*/AGENTS.md` — per-module ownership and dependency
  prohibitions.
- `docs/diagrams/c4-container.md` — task 1.3-02 (API, Worker,
  PostgreSQL, Temporal, Keycloak).

## Diagram

### View 1 — Module dependencies (the graph under verification)

```mermaid
%%{init: {'theme': 'base'}}%%
flowchart LR
    catalog["catalog"]
    inventory["inventory"]
    booking["booking"]
    payment["payment"]
    ticketing["ticketing"]
    operations["operations"]

    catalog -->|"publish, quotas, prices, close sales"| inventory
    booking -->|"hold, allocate, sold, release"| inventory
    booking -->|"authorize, capture, void, refund, status"| payment
    booking -->|"issue, cancel, lookup"| ticketing
    operations -->|"public API only"| catalog
    operations -->|"public API only"| inventory
    operations -->|"public API only"| booking
    operations -->|"public API only"| payment
    operations -->|"public API only"| ticketing
```

## Edge index

| # | Caller → Owner | Operations | Basis |
|---|---|---|---|
| 1 | `catalog` → `inventory` | Publication, quotas, prices, close sales; dynamic availability queries | §7.1, §3.3, §3.4.6 |
| 2 | `booking` → `inventory` | `hold`, `allocate`, `sold`, `release`, availability | §7.1, §3.5 |
| 3 | `booking` → `payment` | `authorize`, `capture`, `void`, `refund`, status | §7.1, §3.5.3, §3.6.1 |
| 4 | `booking` → `ticketing` | `issue`, `cancel`, `lookup` | §7.1, §3.5.3, §3.7 |
| 5 | `operations` → `catalog` | Read and detect stuck `PUBLISHING`/cancellation; corrective commands | §3.12, §7.1 |
| 6 | `operations` → `inventory` | Read and detect stale `HELD`/`ALLOCATED`; corrective commands | §3.12, §7.1 |
| 7 | `operations` → `booking` | Read and detect unfinished bookings; corrective commands | §3.12, §7.1 |
| 8 | `operations` → `payment` | Read and detect unknown operations; corrective commands | §3.12, §7.1 |
| 9 | `operations` → `ticketing` | Read and detect `SOLD` without a ticket; corrective commands | §3.12, §7.1 |

`operations` edges are read/detection and corrective commands through
the owning module's public API only. `operations` never reads or
mutates another module's tables directly (§3.12;
`modules/operations/AGENTS.md`).

## Acyclicity

The graph has a valid topological order, so it contains no cycle:

```text
operations, catalog, booking  →  inventory, payment, ticketing
```

`inventory`, `payment`, and `ticketing` are leaves (no outgoing
edges); `operations` is a source (no incoming edges). No module
depends on itself. The two plausible back-edges are deliberately
absent:

- **`inventory` → `catalog` is not an edge.** Inventory holds a
  versioned projection of Catalog offers, but the projection is
  *pushed* by Catalog's publication command (`catalog → inventory`,
  edge 1), not pulled by Inventory reading Catalog (§2.2, §3.4.6).
- **`booking` → `catalog` is not an edge.** The price snapshot is
  fixed by Inventory during `hold` (§3.5.1); Booking does not call
  Catalog directly (§7.1 has no such row).

## The absent `payment → booking` edge

Payment results reach Booking without any module dependency in the
reverse direction (§2.5):

1. `payment` writes its state change and an `outbox_events` record
   in one local transaction.
2. The polling relay in the **Worker application** reads the event
   and hands it to Booking's inbound adapter.
3. `booking` idempotently records a `PAYMENT_RESULT` command in
   `workflow_command_outbox`; the Command Dispatcher sends the
   Signal.

The relay binds the modules at Worker wiring level only. `payment`
never imports Booking internals and never writes Booking tables
(§2.5; `modules/payment/AGENTS.md`). Likewise, `ticketing` does not
call `booking`, `payment`, or `inventory` to check issuance
preconditions — the Booking Workflow confirms capture and `SOLD`
before calling `issue` (§3.7, §3.5.3).

## View 2 — Application composition (not module dependencies)

The API and Worker applications are composition layers, not modules.
They depend on the public application APIs of the modules; the
Payment-to-Booking result path appears here as two separate Worker
edges (`worker → payment` for the relay read, `worker → booking`
for the Inbox command), never as a `payment → booking` edge.

```mermaid
%%{init: {'theme': 'base'}}%%
flowchart LR
    api["API application"]
    worker["Worker application"]
    catalog["catalog"]
    inventory["inventory"]
    booking["booking"]
    payment["payment"]
    ticketing["ticketing"]
    operations["operations"]

    api -->|"public application API"| catalog
    api -->|"public application API"| inventory
    api -->|"public application API"| booking
    api -->|"public application API"| payment
    api -->|"public application API"| ticketing
    api -->|"public application API"| operations
    worker -->|"Activities, relay, dispatcher"| catalog
    worker -->|"Activities, relay, dispatcher"| inventory
    worker -->|"Activities, relay, dispatcher"| booking
    worker -->|"Activities, relay, dispatcher"| payment
    worker -->|"Activities, relay, dispatcher"| ticketing
    worker -->|"Activities, relay, dispatcher"| operations
```

## How to read it

- **Six nodes only.** `fraud` is not a seventh module: in the MVP it
  is a bounded-time rule engine *inside* `booking` behind its own
  interface and schema (§2.5, §3.8), so it adds no module edge.
  `libs/*` is technical-only infrastructure, not a domain module
  (coding-rules §3).
- **No gRPC between modules.** In-process calls use typed
  application interfaces and DTOs; gRPC/HTTP adapters appear only
  after a module is extracted into a service under an approved ADR
  (§7.1.3, §14).
- **Kafka is not a dependency.** The Payment-to-Booking relay and
  the `workflow_command_outbox` Signal path are mandatory in the
  MVP and are not replaced by Kafka (§2.5, §5).
- **Ownership follows the edges.** Each module owns exactly one
  PostgreSQL schema and its Outbox/Inbox records; cross-module
  references are stored as IDs and checked through the owner's
  public contract (§2.1, §2.2). The data-ownership table is task
  1.3-05; the caller→owner operation table is task 1.3-04.

## Verification

Graph checks (six nodes, edge set, acyclicity by topological sort,
absence of `payment → booking` in both views) and the Mermaid render
check are recorded in the task handoff for 1.3-03 (exact commands
and observed results). View 1 uses the Mermaid `flowchart` diagram
type; View 2 is a composition view and is not part of the
module-graph proof.
