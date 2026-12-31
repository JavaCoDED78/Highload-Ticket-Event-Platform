# C4 Container — Ticket & Event Platform

> Status: design-phase artifact for sprint plan block **1.3**
> (task **1.3-02**). This diagram describes the approved baseline in
> Technical Specification v2.14. No system shown here has been
> implemented yet; this file is not evidence of implementation.

## Purpose

Show the deployable containers inside the Ticket & Event Platform
boundary and every connection between them, each labeled with its
protocol: **API**, **Worker**, **PostgreSQL**, **Temporal**, and
**Keycloak**. The six bounded-context modules (`catalog`, `inventory`,
`booking`, `payment`, `ticketing`, `operations`) are not separate
containers in the MVP — they run inside the API and Worker
applications as a modular monolith and are covered by the module
dependency diagram (task 1.3-03).

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.3, task 1.3-02 (dependency
  on block 1.2 satisfied: all 1.2 tasks are marked done).
- `docs/spec/v2_14.md` — §2.1–§2.2 (modular monolith, one
  PostgreSQL cluster, logical schema ownership), §2.5 (critical path,
  Payment relay, Command Dispatcher), §3.1 (External API / Edge
  Layer, JWT validation via cached JWKS, no gRPC for in-process
  modules), §3.2 (Keycloak as OIDC provider, separate database),
  §3.5 (`workflow_command_outbox` as the durable channel to
  Temporal), §8.1–§8.2 (OIDC, Client Credentials, service-account
  execution context for background work).
- `docs/architecture/coding-rules.md` — §1 (one API application,
  separate Worker application), §3 (module ownership, no direct
  repository access from applications), §5 (Temporal Activities
  call module application services).
- `docs/architecture/glossary.md` — API role and Worker role
  (fixed in block 1.2).
- `docs/diagrams/c4-context.md` — task 1.3-01 (actors and external
  systems at the Context level).

## Diagram

```mermaid
%%{init: {'theme': 'base'}}%%
C4Container
    title Ticket & Event Platform — containers

    Person(users, "Users", "Buyer, organizer, admin, scanner")

    System_Boundary(platform, "Ticket & Event Platform") {
        Container(api, "API", "Spring Boot", "REST/OpenAPI, security, module wiring")
        Container(worker, "Worker", "Spring Boot / Temporal SDK", "Temporal Workers, Activities, relay, dispatcher")
        ContainerDb(postgres, "PostgreSQL", "PostgreSQL", "Module schemas - authoritative store")
        Container(temporal, "Temporal", "Temporal Server", "Workflow orchestration, history")
    }

    System_Ext(keycloak, "Keycloak", "OIDC identity provider, own database")
    System_Ext(psp, "PSP (Payment Service Provider)", "Payments: auth, capture, refund")

    Rel(users, api, "REST calls", "HTTPS / REST")
    Rel(users, keycloak, "Signs in", "OIDC")
    Rel(api, keycloak, "Validates access JWT", "HTTPS / JWKS")
    Rel(api, postgres, "Module data via module APIs", "JDBC")
    Rel(worker, temporal, "Polls Workflows, runs Activities, sends Signals", "gRPC (Temporal SDK)")
    Rel(worker, postgres, "Module data, Outbox relay, command dispatch", "JDBC")
    Rel(worker, keycloak, "Service-account token", "HTTPS / OIDC")
    Rel(worker, psp, "Authorize, capture, refund, status inquiry", "HTTPS")
    Rel(psp, api, "Signed payment webhooks", "HTTPS webhook")

```

## Relationship index

| # | Source | Target | Protocol | Description |
|---|--------|--------|----------|-------------|
| 1 | Users | API | HTTPS / REST | Buyer, organizer, admin and scanner calls to the single REST/OpenAPI surface (§3.1) |
| 2 | Users | Keycloak | OIDC | Sign-in (Authorization Code + PKCE) (§3.2, §8.1) |
| 3 | API | Keycloak | HTTPS / JWKS | Validates the access JWT against Keycloak's cached JWKS; checks `iss`, `aud`, `exp`, `nbf`, `kid` and scopes/roles (§3.1, §8.1) |
| 4 | API | PostgreSQL | JDBC | Reads and writes module-owned schemas through owning module APIs (JPA); the API application itself never uses module repositories or JPA entities (§3, coding-rules §3) |
| 5 | Worker | Temporal | gRPC (Temporal SDK) | Polls Workflow tasks, executes Activities, and sends Signals through the Temporal frontend (§2.5, §3.5, §5) |
| 6 | Worker | PostgreSQL | JDBC | Module data, Payment Outbox relay, `workflow_command_outbox` polling, and reconciliation jobs (§2.5, §3.5) |
| 7 | Worker | Keycloak | HTTPS / OIDC | Service-account token via Client Credentials for background execution; Activities and reconciliation do not reuse a user token (§3.2, §8.1–§8.2) |
| 8 | Worker | PSP | HTTPS | Authorize, capture, void, refund and status inquiry from Payment Activities, via the PSP adapter (§2.5, §3.6) |
| 9 | PSP | API | HTTPS webhook | Signed payment webhooks, durably saved to the Payment Inbox before acknowledging success (§3.1, §3.6) |

## How to read it

- **API and Worker are separate runtimes, not services per module.**
  Both are composition layers over the same six modules; each module
  owns exactly one PostgreSQL schema, and PostgreSQL is the
  authoritative source for inventory and other business state
  (coding-rules §1–§2, §3). Temporal history is orchestration state,
  not a business source of truth.
- **There is no direct API ↔ Worker connection and no API → Temporal
  connection.** The API writes intents and commands to PostgreSQL
  (`workflow_command_outbox`) in the same transaction as the Booking
  change; the Worker's Command Dispatcher delivers them as Workflow
  starts/Signals. A direct Signal from a REST handler after commit
  is forbidden (§3.5). The Payment result returns the same way:
  Payment Outbox → Worker relay → Booking Inbox → command Outbox →
  Signal (§2.5).
- **Keycloak is external and has its own database.** The API only
  validates JWTs against cached JWKS — it does not call Keycloak on
  the request path for authorization decisions; resource-level
  ownership is checked inside the owning module (§3.1, §3.2, §8.2).
- **PSP calls originate in the Worker**, not the API: payment
  operations run as Temporal Activities. The API only receives
  inbound signed webhooks (§3.1, §3.6). The PSP shown here is the
  MVP PSP emulator behind the adapter interface.
- **Not shown.** Temporal's internal persistence backend is a
  deployment detail and is deliberately not drawn as a PostgreSQL
  connection — the PostgreSQL container here is the platform's
  module-schema store. Kafka, Redis, Admission Control,
  notifications and observability are Release 1 / future scope and
  are not synchronous dependencies of the purchase path
  (coding-rules §1–§2). No ports are labeled: the specification
  fixes protocols, not container ports, and internal ports are not
  published externally (§8.3).

## Verification

Render check is recorded in the task handoff for 1.3-02 (exact
command and observed result). The diagram uses the Mermaid
`C4Container` diagram type, and every `Rel` carries a protocol as
its technology argument.
