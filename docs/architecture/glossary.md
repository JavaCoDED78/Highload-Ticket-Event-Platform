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

- `docs/plan/sprints_v2_14.md` — block 1.2 (Глоссарий), task 1.2-01.
- `docs/spec/v2_14.md` — §2.1 (data ownership and module boundaries),
  §3 (Bounded Contexts and modules), §13 (repository architecture),
  §14.1 (runtime roles).
- `docs/architecture/coding-rules.md` — §1 (MVP shape), §3 (module
  ownership and dependency rules).
- `modules/AGENTS.md`, `applications/AGENTS.md` — local boundary rules.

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

Terms defined by later tasks in block 1.2 (1.2-02 … 1.2-05) are not
defined here yet: inventory lifecycle terms, Booking/ticket terms,
payment operation terms, and reconciliation terms.
