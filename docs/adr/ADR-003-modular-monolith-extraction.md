# ADR-003: Modular Monolith, API/Worker runtime roles and extraction criteria

- **Status:** `PROPOSED`
- **Date:** 2027-01-01
- **Owner:** `01-domain-system-architect`
- **Decision owner:** project owner (line-by-line review, 🔍 gate, task 1.6-03)
- **Related task:** 1.6-03
- **Specification references:** [Specification §2.1](../spec/v2_14.md), [Specification §2.2](../spec/v2_14.md), [Specification §2.5](../spec/v2_14.md), [Specification §3.1](../spec/v2_14.md), [Specification §3.1.3](../spec/v2_14.md), [Specification §3.8](../spec/v2_14.md), [Specification §6.8](../spec/v2_14.md), [Specification §7.1](../spec/v2_14.md), [Specification §7.1.3](../spec/v2_14.md), [Specification §9.1](../spec/v2_14.md), [Specification §9.5](../spec/v2_14.md), [Specification §11.3](../spec/v2_14.md), [Specification §14.1](../spec/v2_14.md), [Specification §16](../spec/v2_14.md), [Specification §20](../spec/v2_14.md)
- **Supersedes:** None
- **Superseded by:** None

## Context

This ADR fixes, for the MVP, the Modular Monolith shape, the
API/Worker runtime-role split, and the measurable criteria under
which a bounded context may later be extracted into a separate
service. It is the Stage 0 ADR listed for this decision in
[Specification §16](../spec/v2_14.md) (ADR-003: Modular Monolith,
API/Worker runtime roles and criteria for extraction). It is
written for sprint-plan block 1.6, task 1.6-03, which depends on
blocks 1.3, 1.4 and 1.5. It builds on
[ADR-001](ADR-001-source-of-truth.md) (source of truth, module
ownership, PostgreSQL schemas) and
[ADR-002](ADR-002-reserved-seating-ga.md) (Reserved Seating and GA
availability model).

**Facts** (from the sources above):

- The initial implementation is a Modular Monolith: one deployable
  API application and a separate Temporal Worker runtime process,
  from the same monorepo and module set
  ([Specification §2.1](../spec/v2_14.md),
  [Specification §14.1](../spec/v2_14.md)). Bounded contexts remain
  separate logical modules with explicit public interfaces and
  their own data models.
- For local development one PostgreSQL cluster and one physical
  database are allowed, but each module owns a separate schema.
  Physical database separation in production is allowed without
  changing domain contracts
  ([Specification §2.1](../spec/v2_14.md)).
- [Specification §2.1](../spec/v2_14.md) fixes the boundary rules:
  a module accesses only its own tables through its own
  persistence layer; no direct reading/changing of another
  module's tables and no cross-module SQL JOIN; no foreign keys
  between module schemas (inter-module references are IDs checked
  through the owner's public contract); no shared JPA entities or
  shared business services; interaction through an application
  facade/port with DTO/command/result, not through another
  module's repository; dependencies point at public module APIs
  and cycles are forbidden and checked by ArchUnit; a module
  transaction must not span a network call, PSP call or
  long-running work of another module; transaction boundaries
  stay local even in one process and one PostgreSQL cluster.
- The API Application owns the external REST/OpenAPI surface:
  each bounded context owns its REST controllers and DTOs; JWT
  validation against cached Keycloak JWKS (`iss`, `aud`, `exp`,
  `nbf`, `kid`, allowed signature algorithms), basic
  scopes/roles and security-context propagation, `traceparent` /
  correlation ID / request ID propagation, payload-size, timeout
  and concurrency limits, and endpoint-specific rate limits
  ([Specification §3.1](../spec/v2_14.md)). A separate
  business Gateway is not a mandatory deployable service on the
  MVP. Gateway/Ingress takes no business ownership decisions;
  resource-level access checks run in the domain module.
- Internal calls inside the monolith are typed application
  interfaces; gRPC is not used for calls between modules of one
  application
  ([Specification §3.1](../spec/v2_14.md),
  [Specification §3.1.3](../spec/v2_14.md)). gRPC is introduced
  only for really separated bounded contexts needing typed
  synchronous calls between separate deployable services.
- The Worker Application hosts Temporal Workers, the Command
  Dispatcher, the Payment event relay, webhook-inbox processing
  and reconciliation jobs
  ([Specification §14.1](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)). The
  Payment result returns to Booking through the Worker relay
  (Payment Outbox → Worker polling relay → Booking inbox →
  `workflow_command_outbox` → Signal), with no `Payment →
  Booking` dependency
  ([Specification §2.5](../spec/v2_14.md)). Stateless API and
  Temporal Worker scale independently as runtime roles; bounded
  contexts inside the monolith scale together with their runtime
  role, and independent horizontal scaling of a bounded context
  appears only after extraction
  ([Specification §9.5](../spec/v2_14.md)).
- API/Worker applications own no domain tables
  ([Specification §6.8](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- Extraction mechanics are fixed in
  [Specification §7.1.3](../spec/v2_14.md): the module's
  internal application contract is preserved and transport is
  adapted via gRPC or HTTP; a call must not bypass the data
  owner's public API; balancing strategy and service identity
  are set by the extraction ADR. After extraction the Outbox
  rule is preserved per service
  ([Specification §7.2](../spec/v2_14.md)). Extraction is
  recorded in an ADR and does not change domain invariants
  ([Specification §2.1](../spec/v2_14.md)).
- [Specification §20](../spec/v2_14.md) item 10: extraction of
  Inventory, Payment or Ticketing into separate services is
  allowed only by ADR after measurements and operational-cost
  analysis. The same item is `OPEN — OQ-10` in the
  [Risks register](../architecture/risks.md) (owner
  `01-domain-system-architect`, closing ADR in sprint 12).
  [Specification §14.1](../spec/v2_14.md) names the same
  triggers: measured bottleneck, isolation requirements, or
  need for an independent release.
- [Specification §9.1](../spec/v2_14.md) fixes initial
  engineering targets for a reproducible benchmark (not a
  production-capacity promise): Catalog Read ≥ 3 000 RPS,
  p99 ≤ 50 ms; Inventory Reserve ≥ 1 000 RPS, p99 ≤ 150 ms
  (distributed profile; single-seat/small-remaining-GA
  contention profile measured separately); Booking create +
  hold ≥ 100 RPS, p99 ≤ 500 ms for the API response; Ticket
  Validation ≥ 500 RPS per event/test partition, p99 ≤ 100 ms;
  Checkout completion is determined by the PSP profile and
  measured from create to terminal state. Every benchmark
  report must record stand configuration, data profile, p50 /
  p95 / p99, error rate, successful operations/sec, conflict
  share and concurrency profile
  ([Specification §9.1](../spec/v2_14.md),
  [Specification §9.5](../spec/v2_14.md),
  [Specification §11.3](../spec/v2_14.md)).

**Assumptions** (marked, not facts):

- **Assumption:** the numeric thresholds in the extraction
  criteria table below are *proposed* gates for sprint 12 to
  confirm or revise with evidence; they are not measurements.
  No benchmark, load profile or cost model exists yet, so no
  criterion is met today.
- **Assumption:** the peak business load profile (`OPEN — OQ-01`,
  owner `09-performance-engineer`) does not exist yet; until it
  is recorded, extraction criteria can only be evaluated
  against a documented profile fixed in sprint 12.1-01.

## Decision drivers

- No overselling and no duplicate business effects under
  contention, retries, duplicate delivery and restarts
  ([Coding rules §2](../architecture/coding-rules.md)).
- Module boundaries must be enforceable mechanically (no
  cross-module persistence access, no cycles) so that later
  extraction is possible without rewriting domain contracts
  ([Specification §2.1](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- PostgreSQL is the authoritative source for inventory and all
  transactional state; cache, Temporal history, Kafka and
  analytics projections never replace transactional sources of
  truth ([Specification §2.2](../spec/v2_14.md),
  [Coding rules §2](../architecture/coding-rules.md)).
- The purchase critical path
  (`Client → API Application → Booking Workflow → Inventory →
  Payment → Inventory confirmation → Ticketing`) must not
  depend synchronously on AI, analytics, notifications, search
  projections or Kafka
  ([Specification §2.5](../spec/v2_14.md)).
- Extraction is an optimisation of deployment, scaling and
  ownership, not a goal in itself; it is justified only by
  measurements and an operational-cost analysis
  ([Specification §19](../spec/v2_14.md),
  [Specification §20](../spec/v2_14.md) item 10).
- Delivery is at-least-once plus idempotent processing; no
  end-to-end exactly-once claim
  ([Specification §2.4](../spec/v2_14.md)).
- Release boundary: MVP is PostgreSQL, Temporal, Keycloak,
  Outbox/Inbox, PSP emulator, core ticket lifecycle,
  reconciliation, observability and tests; Kafka, Debezium,
  Redis, Admission Control and service extraction are
  Release 1 / Advanced and measurement-gated
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).

## Options

### Option 1 — Modular Monolith: one API application + separate Worker runtime process, extraction only by measurement-gated ADR (chosen)

- Advantages:
  - One deployable API application and one Worker process from
    the same monorepo and module set keep deployment and
    operational complexity low while preserving logical
    boundaries, schema ownership and local transactions
    ([Specification §2.1](../spec/v2_14.md),
    [Specification §14.1](../spec/v2_14.md)).
  - API and Worker scale independently as runtime roles
    without paying for inter-service transport on the MVP
    ([Specification §9.5](../spec/v2_14.md)).
  - Extraction stays possible: the application contract is
    preserved and only transport is adapted
    ([Specification §7.1.3](../spec/v2_14.md)), so the decision
    to stay a monolith is reversible by a later ADR.
- Disadvantages / risks:
  - A bounded context cannot be scaled independently of its
    runtime role until extracted; a hot Inventory or Ticketing
    workload may force over-scaling the whole role.
  - One PostgreSQL cluster is a shared failure domain until a
    later topology decision (ADR-022, `OPEN — OQ-10`).
- Consequences for modules, data, operations and delivery:
  - Six owning modules (`catalog`, `inventory`, `booking`,
    `payment`, `ticketing`, `operations`) plus internal
    `fraud` inside `booking`, each with its own schema
    ([ADR-001](ADR-001-source-of-truth.md)); `operations` owns
    no business data.
  - Extraction of Inventory, Payment or Ticketing is governed
    by the criteria table in Decision and decided per service
    in sprint 12 (`12.1-05`–`12.1-07`, `12.2-01`).

### Option 2 — Microservices from the start

- Advantages:
  - Strongest physical isolation of deployment, scaling and
    data from day one.
- Disadvantages / risks:
  - Premature: no measurement evidence justifies extraction
    cost, distributed-transaction and operational complexity;
    the specification requires extraction to be justified by
    proven need and recorded in an ADR
    ([Specification §2.1](../spec/v2_14.md),
    [Specification §20](../spec/v2_14.md) item 10).
  - Cross-module consistency and recovery would be harder
    before the domain contracts are stable.
- Consequences for modules, data, operations and delivery:
  - Rejected for the MVP. Revisit only through the criteria
    table in Decision and a per-service extraction ADR.

### Option 3 — Single application, single runtime process (API and Worker merged)

- Advantages:
  - Simplest build and deployment: one process to run.
- Disadvantages / risks:
  - Temporal activities, relays and reconciliation jobs would
    share the request path's resources; a slow activity or a
    relay stall could degrade external API latency, and the
    two roles could not be scaled independently
    ([Specification §9.5](../spec/v2_14.md),
    [Specification §14.1](../spec/v2_14.md)).
  - Violates the specified two-runtime-role shape
    ([Specification §2.1](../spec/v2_14.md),
    [Coding rules §3](../architecture/coding-rules.md)).
- Consequences for modules, data, operations and delivery:
  - Rejected. API and Worker are separate runtime roles even
    though they share modules and code.

## Decision

**Chosen: Option 1.** The MVP is a Modular Monolith with two
runtime roles. Options 2 and 3 are rejected for the MVP.

### Structure and module boundaries

- One deployable API application
  (`applications/ticket-platform-api`) and a separate
  Temporal Worker runtime process
  (`applications/ticket-platform-worker`) from the same
  monorepo and module set
  ([Specification §2.1](../spec/v2_14.md),
  [Specification §12.1](../spec/v2_14.md)).
- Modules: `catalog`, `inventory`, `booking`, `payment`,
  `ticketing`, `operations`; `fraud` is an internal module of
  `booking` with its own schema and typed interface/port
  ([ADR-001](ADR-001-source-of-truth.md)). `libs/*` is
  technical-only; no shared business logic between modules.
- One PostgreSQL cluster and one physical database are allowed
  for local development; each module owns a separate schema.
  Physical database separation in production is allowed
  without changing domain contracts
  ([Specification §2.1](../spec/v2_14.md)).
- Boundary rules (binding, from §2.1): own tables only through
  the module's own persistence layer; no direct reading or
  changing of another module's tables and no cross-module SQL
  JOIN; no foreign keys between module schemas (references are
  IDs checked through the owner's public contract); no shared
  JPA entities or shared business services; interaction
  through an application facade/port with DTO/command/result,
  not through another module's repository; dependencies point
  at public module APIs; cycles are forbidden and checked by
  ArchUnit; a module transaction must not span a network
  call, PSP call or long-running work of another module;
  transaction boundaries stay local even in one process and
  one PostgreSQL cluster.

### API vs Worker runtime roles

Neither runtime role owns domain tables
([Specification §6.8](../spec/v2_14.md)). Both depend only on
public module APIs; the Worker additionally depends on the
necessary Workflow/Activity adapters
([Coding rules §3](../architecture/coding-rules.md)). Both
scale independently as runtime roles on the MVP
([Specification §9.5](../spec/v2_14.md)).

| Aspect | API Application (`ticket-platform-api`) | Worker Application (`ticket-platform-worker`) |
|---|---|---|
| External surface | External REST/OpenAPI only: each bounded context owns its REST controllers and DTOs; PSP webhook HTTP entry routed to the Payment adapter; Admin API for `operations` | No external REST surface; no direct client traffic |
| Security at the edge | JWT validation against cached Keycloak JWKS (`iss`, `aud`, `exp`, `nbf`, `kid`, allowed algorithms), basic scopes/roles, security-context propagation | No JWT/JWKS validation of external requests; identity comes from Temporal / internal wiring |
| Cross-cutting limits | `traceparent` / correlation ID / request ID propagation; payload-size, timeout and concurrency limits; endpoint-specific rate limits | Deadline, concurrency limit, trace context and unknown-outcome classification for every external / future inter-service call |
| Business work | Thin controllers: validation, security context, call to the application facade, response mapping; starts Workflows only through the owning module's contract (e.g. durable `workflow_command_outbox`) | Temporal Workers and Activities through the same typed application contracts as the API; Command Dispatcher; Payment Outbox polling relay; webhook-inbox processing; reconciliation jobs |
| Ownership decisions | **May not** make business ownership decisions about Booking, Event or Payment; resource-level access checks run in the domain module | **May not** own domain tables or decide business state directly; Activities call the owning module's public contract |
| Persistence | Depends on public module APIs only — never on module repositories or JPA entities | Depends on public APIs and Workflow/Activity adapters only — never on module repositories or JPA entities |
| Scaling unit | Scales independently of the Worker; bounded contexts reachable only via REST scale with this role | Scales independently of the API; Temporal activity load is contained in this role; bounded contexts scale with this role until extracted |

The critical path runs
`Client → API Application → Booking Workflow → Inventory →
Payment → Inventory confirmation → Ticketing`: the API accepts
and validates the request, the Booking Workflow (executed by
the Worker) drives Inventory, Payment and Ticketing through
their public contracts
([Specification §2.5](../spec/v2_14.md)).

### Extraction criteria (measurable)

Extraction of **Inventory, Payment or Ticketing** is allowed
only by a per-service ADR, only after measurements and an
operational-cost analysis
([Specification §20](../spec/v2_14.md) item 10,
`OPEN — OQ-10`), and only when **all** of the following hold:
criteria C1–C4, plus every prerequisite in the prerequisites
list. C5 (isolation / independent-release need) is supporting
evidence only: it can motivate a sprint-12 evaluation but
cannot by itself justify extraction.

**No criterion is met today — no measurements exist.** There
is no load profile (`OPEN — OQ-01`), no benchmark report and
no cost model. The thresholds below are *proposed* gates:
sprint `12.1-01` must confirm or revise them with the
recorded peak-load profile and targets before any go/no-go
decision (`12.1-05`–`12.1-07`). An extraction ADR that
quotes a threshold different from this table must state the
evidence that changed it.

| ID | Criterion | Metric | Threshold (proposed) | Measurement method | Evidence artifact | Owner | Gate |
|---|---|---|---|---|---|---|---|
| C1 | Candidate-bound performance miss | p99 latency and throughput of the candidate-bound operation under the recorded peak profile | Candidate-bound operation misses its §9.1 target in **two consecutive** documented k6 runs (Inventory Reserve: ≥ 1 000 RPS, p99 ≤ 150 ms; Ticket Validation: ≥ 500 RPS per event/test partition, p99 ≤ 100 ms; Booking create + hold: ≥ 100 RPS, p99 ≤ 500 ms API response). Payment has no §9.1 p99 target: its threshold is the PSP-profile target fixed in `12.1-01` before go/no-go. Other modules must meet their targets in the same runs | k6 profiles per §11.3 / §9.5 (steady state + burst, warm/cold cache, data profile, concurrency, PSP latency/error profile); report records stand config, API/Worker instances, DB size, indexes, connection pool, DB config, p50/p95/p99, error rate, successful ops/sec, conflict share | Benchmark report saved in the repository (script, stand parameters, results, graphs, conclusions) per §11.3 | `09-performance-engineer` (profile, `12.1-01`); `01-domain-system-architect` (decision) | Sprint 12: `12.1-01` (profile/targets), `12.1-05`–`12.1-07` (go/no-go) |
| C2 | Contention localisation | Conflict share and bottleneck localisation for the candidate's hot resource | The miss in C1 is localised to the candidate: single hot `eventId` / single seat / small remaining GA quota (Inventory), a single `ticketId` repeated-scan profile (Ticketing), or a single PSP operation profile (Payment) dominates conflicts/errors, **and** measured monolith-level mitigations (connection-pool sizing to total PostgreSQL capacity, GA buckets per ADR-009, bulkhead/concurrency limits) do not restore the C1 target | Contention profile measured separately from the distributed profile (§9.1, §9.5); before/after measurement of each mitigation | Contention report with conflict share, pool-saturation and mitigation before/after numbers | `09-performance-engineer` | Sprint 10 (`10.2`, `10.4`) and sprint 12 go/no-go |
| C3 | Independent scaling need | Replica-count ratio between the candidate workload and the rest of its runtime role | Scaling the runtime role as a whole cannot meet the C1 target without over-scaling the other work in that role; the numeric replica ratio (candidate-required replicas vs. replicas required by the rest of the role) is recorded in `12.1-01` and must be ≥ the threshold fixed there. No ratio is pre-decided in this ADR | Load test scaling API and Worker replicas independently (§9.5); record replica counts needed per workload | Scaling report with per-workload replica counts | `09-performance-engineer` | Sprint 12: `12.1-01`, go/no-go |
| C4 | Operational-cost delta | Total operational cost of the extracted service vs. the monolith over the horizon fixed in `12.1-04` | The cost model shows a **positive net benefit** of extraction (separate database, deployment, mTLS, observability, on-call and migration/rollback effort counted) versus keeping the module in the monolith. No cost numbers are pre-decided in this ADR | Cost model per §20 item 8 / `12.1-04` | Cost-model table in `12.1-04` | `01-domain-system-architect` (with `07-platform-devops-engineer`) | Sprint 12: `12.1-04`, go/no-go |
| C5 | Isolation / independent-release need (supporting only) | Documented isolation or release-blocking evidence | A recorded incident, isolation requirement or release-blocking case tied to the candidate, plus C4. Never sufficient alone | Incident/release records cited by the extraction ADR | Extraction ADR evidence section | `01-domain-system-architect` | Sprint 12: `12.1-05`–`12.1-07` |

Prerequisites (all required, in addition to C1–C4):

- The candidate's application contract is preserved; only
  transport is adapted (gRPC or HTTP), and no call bypasses
  the data owner's public API
  ([Specification §7.1.3](../spec/v2_14.md)).
- Data ownership transfers to a separate database via
  expand/contract migration with a reconciliation of zero
  divergences (`12.2-06`).
- The Outbox rule is preserved per service: business change
  and Outbox event in one local transaction
  ([Specification §7.2](../spec/v2_14.md)).
- Deadlines, unknown-outcome classification, mTLS and
  caller allowlist are implemented and fault-tested
  (`12.2-04`, `12.2-05`); `.proto` contracts pass
  `buf lint` / `buf breaking` (`12.2-02`).
- No business invariant, state machine, API semantics or
  delivery semantics changes; correctness SLOs of §9.2 hold
  (zero overselling, zero duplicate capture effects, zero
  duplicate active tickets, at most one successful ticket
  use, balanced posted Ledger transactions, no Inventory
  release while capture outcome is unknown).
- Traffic switch and rollback plan are rehearsed
  (`12.2-07`); health, SLO and dashboard for the new service
  exist (`12.2-08`).
- The extraction decision is recorded in a per-service ADR
  (`12.2-01`), Accepted before the extraction is implemented.

### What extraction changes and what it must not change

- **Changes:** deployment unit, scaling unit, database
  ownership (separate database), transport (typed in-process
  interface becomes gRPC/HTTP adapter), service identity and
  balancing (set by the extraction ADR).
- **Must not change:** the application contract and its
  command/result DTOs; domain invariants and state machines;
  public API semantics; idempotency semantics; the Outbox
  rule; ownership of data (the extracted module still owns
  exactly its §2.2 data set).

### Fraud extraction — separate trigger

`fraud` stays an internal module of `booking` on the MVP.
Its extraction is **not** governed by criteria C1–C4 above
and must not be merged with the Inventory/Payment/Ticketing
criteria. Extraction of Fraud is decided only on its own
trigger: independent load or an organisational reason
([Specification §3.8](../spec/v2_14.md),
[Specification §2.5](../spec/v2_14.md),
[Architecture modules](../architecture/modules.md)). The
recorded place for that decision is task `11.6-06` (Fraud
analytics and decision on Fraud extraction). No Fraud
extraction decision is taken by this ADR.

### Deferred (not decided by this ADR)

- **Whether and when to extract anything** — `OPEN — OQ-10`
  stays open. This ADR sets criteria, not the extraction
  decision. Physical database split mechanics (separate
  databases, connection topology) belong to the per-service
  extraction ADR (`12.2-01`, `12.2-06`), not to this ADR.
- **Gateway/BFF introduction** — separate ADR on its own
  triggers: different external clients, independent edge
  scaling, API aggregation, or a separate frontend/backend
  team ([Specification §3.1](../spec/v2_14.md)). This ADR
  records the triggers only.
- **gRPC now** — explicitly rejected for MVP internal calls
  ([Specification §3.1](../spec/v2_14.md),
  [Specification §3.1.3](../spec/v2_14.md)).
- **Redis / Kafka / Admission Control** — Release 1,
  measurement-gated (`OPEN — OQ-08`, risk `R-08` in the
  [Risks register](../architecture/risks.md)); not part of
  this decision.
- **Peak load profile and SLOs** — `OPEN — OQ-01` (owner
  `09-performance-engineer`) and `OPEN — OQ-02` (owner
  `07-platform-devops-engineer`); sprint `12.1-01` / ADR-022.

## Consequences

### Positive

- The MVP keeps one API deployable and one Worker process:
  low deployment and operational complexity, no inter-service
  transport on the critical path.
- API and Worker scale independently as runtime roles, so
  Temporal activity load does not degrade the external API
  path, and vice versa.
- Boundaries are enforceable by ArchUnit and review, so a
  later extraction preserves the application contract and
  only adapts transport.
- Extraction cannot happen on adjectives: it requires
  repeated, documented benchmark misses, localised
  contention, an independent-scaling ratio and a cost model,
  each with a named evidence artifact and owner.

### Negative / trade-offs

- A bounded context cannot be scaled independently of its
  runtime role until extracted; a hot workload may force
  over-scaling the whole API or Worker role.
- One PostgreSQL cluster is a shared failure domain for the
  MVP; topology, failover and extraction are deferred to
  ADR-022 / `OPEN — OQ-10`.
- The criteria table defers two numeric thresholds (the C3
  replica ratio and the C4 horizon) to sprint `12.1-01` /
  `12.1-04`; until then the criteria are complete in form
  but not yet numerically closed. This is deliberate: the
  numbers must come from a recorded profile, not from this
  design-phase ADR.

### Neutral / follow-up

- Sprint 2 builds the two applications and the ArchUnit
  boundary tests that enforce this decision; sprint 12
  evaluates the criteria per service.
- `12.2-01`–`12.2-08` define the extraction mechanics per
  service; this ADR does not pre-decide them.
- The Fraud extraction decision stays with task `11.6-06`.

## Constraints

- A module accesses only its own tables through its own
  persistence layer; direct reading/changing of another
  module's tables and cross-module SQL JOINs are forbidden;
  no foreign keys between module schemas; no shared JPA
  entities or shared business services
  ([Specification §2.1](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- Module interaction is through an application facade/port
  with DTO/command/result; dependencies point at public
  module APIs; cycles are forbidden and checked by ArchUnit
  ([Specification §2.1](../spec/v2_14.md)).
- A module transaction must not span a network call, PSP
  call or long-running work of another module; transaction
  boundaries stay local even in one process and one
  PostgreSQL cluster
  ([Specification §2.1](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- API and Worker applications own no domain tables and
  depend only on public module APIs (Worker additionally on
  Workflow/Activity adapters)
  ([Specification §6.8](../spec/v2_14.md),
  [Coding rules §3](../architecture/coding-rules.md)).
- Internal MVP module calls use typed application
  interfaces; gRPC is not used inside one application and is
  introduced only for really separated bounded contexts
  ([Specification §3.1](../spec/v2_14.md),
  [Specification §3.1.3](../spec/v2_14.md)).
- Gateway/Ingress takes no business ownership decisions;
  resource-level access checks run in the domain module
  ([Specification §3.1](../spec/v2_14.md)).
- Extraction of Inventory, Payment or Ticketing is allowed
  only by a per-service ADR after measurements and
  operational-cost analysis, with the application contract
  preserved and the Outbox rule preserved per service
  ([Specification §20](../spec/v2_14.md) item 10,
  [Specification §7.1.3](../spec/v2_14.md),
  [Specification §7.2](../spec/v2_14.md)).
- Release boundary: MVP is PostgreSQL, Temporal, Keycloak,
  Outbox/Inbox, PSP emulator, core ticket lifecycle,
  reconciliation, observability and tests. Kafka, Debezium,
  Redis, Admission Control, ClickHouse, Spring AI and
  pgvector are Release 1 / Advanced and measurement-gated;
  do not introduce future-stage infrastructure early
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).
- This ADR must be accepted before implementation of
  behaviour that depends on it; do not edit an accepted ADR
  to change its decision — record a superseding ADR instead
  ([Specification §16](../spec/v2_14.md)).

## Invariant and compatibility impact

This ADR **ratifies existing invariants** from the approved
specification and
[Coding rules](../architecture/coding-rules.md) §1–§2; it
does not change them. Explicitly: **no business invariant,
state machine, API, event, delivery semantics or idempotency
rule changes** with this ADR. It introduces no new table,
column, DDL, endpoint, status value or configuration key.
The two-runtime-role shape and the extraction mechanics are
exactly as specified in
[Specification §2.1](../spec/v2_14.md),
[Specification §3.1](../spec/v2_14.md) and
[Specification §7.1.3](../spec/v2_14.md). The extraction
criteria table adds a decision gate only: it changes no
runtime behaviour. Future extraction, when (and if) a
criterion is met, must preserve all invariants listed in
Decision → prerequisites and is recorded in its own ADR.

## Migration

Greenfield: no existing production data migrates. The two
runtime roles are created with the foundation sprint (2.1–2.2):
`applications/ticket-platform-api` and
`applications/ticket-platform-worker` are built from the same
monorepo modules, each depending only on the public module
APIs it needs; module Gradle dependencies must form an
acyclic graph. No data backfill, dual-write or cutover is
needed for this decision. A future extraction follows the
per-service sequence in sprint 12.2 (contract `.proto`,
gRPC/HTTP adapter behind the existing application contract,
expand/contract database migration with zero-divergence
reconciliation, rehearsed traffic switch and rollback) and
is not migrated by this ADR.

## Rollback

This is a decision-level record, not a deployable change, so
there is no runtime rollback. If the decision proves wrong,
the forward-fix path is a superseding ADR that records the
new decision, its evidence and its migration; this ADR is
then marked `SUPERSEDED`, never edited in place. A future
extraction, once deployed, rolls back by the rehearsed
traffic-switch plan in `12.2-07`; committed inventory
transitions and posted Ledger entries are **never rolled
back** — any correction is made by compensating entries and
owner-module commands through public APIs, under
reconciliation where applicable
([Coding rules §2](../architecture/coding-rules.md),
[Specification §3.12](../spec/v2_14.md)).

## Verification tests

No code exists yet for this decision; the tests below are the
required evidence before the decision is considered
implemented. **No test is recorded as passed in this ADR** —
each must be run and its observed result recorded in the
implementing task's handoff. The table names, for each claim,
the concrete test, the sprint/task that will write it and
the CI job that will enforce it.

| Claim | Concrete test | Sprint / task | CI job |
|---|---|---|---|
| API and Worker start as separate processes; API health is UP; Worker starts as its own process | Application skeleton smoke tests: start `ticket-platform-api` and `ticket-platform-worker` separately | Sprint 2, tasks 2.2-01 and 2.2-02 | Job 2.8-01 (build and unit tests on PR); job 2.8-11 (immutable API and Worker images on merge) |
| Module Gradle graph is acyclic; API and Worker depend only on the module dependencies they need | Gradle dependency-graph check in the application wiring task | Sprint 2, task 2.2-09 | Job 2.8-01 |
| No cycles between modules; `domain` does not depend on Spring, JPA, REST, Temporal or messaging; a module imports only `api` from another module; JPA entities stay inside the owning module; applications do not depend on module `persistence`; Workflow classes do not call JPA/repositories | ArchUnit boundary tests (deliberate violations must fail the tests) | Sprint 2, block 2.3 (tasks 2.3-01–2.3-06) | Job 2.8-02 (ArchUnit) |
| Internal calls use typed application interfaces; no gRPC inside one application; no cross-module persistence access | ArchUnit tests 2.3-03 and 2.3-05 plus code review of the wiring | Sprint 2, block 2.3 | Job 2.8-02 |
| API owns REST/OpenAPI per bounded context; controllers are thin (validation, security context, facade call, mapping); mutating operations carry `Idempotency-Key` semantics | OpenAPI lint and aggregated-spec generation; contract tests per bounded context | Sprint 2, job 2.8-06; contract tests from sprint 4 onward | Job 2.8-06 (OpenAPI lint and generation) |
| Extraction gate: Inventory, Payment or Ticketing is extracted only with measured evidence and a cost model | Benchmark reports (C1/C2/C3) and cost-model table (C4); go/no-go decision records with numbers | Sprint 10 (`10.2`, `10.4`) and sprint 12, tasks `12.1-01`, `12.1-04`, `12.1-05`–`12.1-07`; extraction mechanics `12.2-01`–`12.2-08` | No CI job can pass this gate — it is a documented decision record reviewed by the project owner; do not claim it passed until the sprint-12 evidence exists |
| Fraud extraction follows its own trigger (independent load or organisational reason), not C1–C4 | Decision record citing the §3.8 trigger | Task `11.6-06` | None — decision record |

Commands, once the implementing code exists:

```bash
./gradlew test
```

(ArchUnit task via job 2.8-02; application smoke checks via
job 2.8-01; OpenAPI checks via job 2.8-06.)

Documentation verification for this ADR itself:

```bash
python tools/check_markdown_links.py
```

Observed results of these checks for this draft are recorded
in the task handoff, not claimed here.

## Approval record

`PROPOSED` — not accepted. Pending project-owner line-by-line
review (🔍 gate, task 1.6-03). The `ACCEPTED` flip is a
separate Orchestrator integration commit after the approval
is recorded on the Kanban card; this draft does not record
any approval.
