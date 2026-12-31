# C4 Context — Ticket & Event Platform

> Status: design-phase artifact for sprint plan block **1.3**
> (task **1.3-01**). This diagram describes the approved baseline in
> Technical Specification v2.14. No system shown here has been
> implemented yet; this file is not evidence of implementation.

## Purpose

Show the system boundary of the Ticket & Event Platform and every
external actor/system that interacts with it at the Context level:
buyer, organizer, admin, scanner, PSP (Payment Service Provider) and
Keycloak. Internal components (API, Worker, PostgreSQL, Temporal)
belong to the C4 Container diagram (task 1.3-02) and are intentionally
not shown here.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.3, task 1.3-01.
- `docs/spec/v2_14.md` — §3.1 (External API / Edge Layer), §3.2
  (Identity Provider — Keycloak), §3.3 (Catalog & Event Management),
  §3.5 (Booking), §3.6 (Payment), §3.7 (Ticket Issuance & Validation),
  §3.12 (Reconciliation / operations), §5.4 (Ticket statuses).
- `docs/architecture/coding-rules.md` — §1 (MVP shape: one API
  application, separate Worker application, modular monolith),
  §2 (payment, inventory and ticketing invariants).
- `docs/architecture/glossary.md` — actor/role terminology fixed in
  block 1.2 (Module, Service, Bounded Context, API and Worker roles).

## Diagram

Two views of the same Context: first the actors and the platform,
then the platform and the external systems. Full relationship
detail is in the [Relationship index](#relationship-index) below;
labels in the diagrams are kept short for readability.

### 1. Actors and the Ticket & Event Platform

```mermaid
%%{init: {'theme': 'base'}}%%
C4Context
    title Actors and the Ticket & Event Platform

    Person(buyer, "Buyer", "Buys tickets and pays")
    Person(organizer, "Organizer", "Manages own events")
    Person(admin, "Admin / Operator", "Runs reconciliation and ops")
    Person(scanner, "Scanner", "Validates tickets at entry")

    System_Boundary(platform, "Ticket & Event Platform") {
        System(system, "Ticket & Event Platform", "Modular monolith, one REST surface")
    }

    Rel(buyer, system, "Browses, holds, books, pays", "HTTPS / REST")
    Rel(organizer, system, "Creates, publishes, cancels", "HTTPS / REST")
    Rel(admin, system, "Reconciliation and ops", "HTTPS / REST")
    Rel(scanner, system, "Validates ticket at entry", "HTTPS / REST")

```

### 2. Platform and external systems

```mermaid
%%{init: {'theme': 'base'}}%%
C4Context
    title Platform and external systems

    Person(buyer, "Buyer", "Buys tickets and pays")
    Person(organizer, "Organizer", "Manages own events")
    Person(admin, "Admin / Operator", "Runs reconciliation and ops")
    Person(scanner, "Scanner", "Validates tickets at entry")

    System_Boundary(platform, "Ticket & Event Platform") {
        System(system, "Ticket & Event Platform", "Modular monolith, one REST surface")
    }

    System_Ext(psp, "PSP (Payment Service Provider)", "Payments: auth, capture, refund")
    System_Ext(keycloak, "Keycloak", "OIDC identity provider")

    Rel(buyer, psp, "3-D Secure challenge", "HTTPS")
    Rel(psp, system, "Signed payment webhooks", "HTTPS webhook")
    Rel(system, psp, "Authorize, capture, refund", "HTTPS")
    Rel(buyer, keycloak, "Signs in", "OIDC")
    Rel(organizer, keycloak, "Signs in", "OIDC")
    Rel(admin, keycloak, "Signs in", "OIDC")
    Rel(scanner, keycloak, "Signs in", "OIDC")
    Rel(system, keycloak, "Validates access JWT", "HTTPS / JWKS")

```

## Relationship index

| # | Source | Target | Description |
|---|--------|--------|-------------|
| 1 | Buyer | Ticket & Event Platform | Browses catalog, holds inventory, creates booking and pays |
| 2 | Buyer | PSP (Payment Service Provider) | Completes 3-D Secure challenge via redirect returned by the platform |
| 3 | PSP (Payment Service Provider) | Ticket & Event Platform | Delivers signed payment status webhooks; status inquiry is the source of truth, not the browser return |
| 4 | Ticket & Event Platform | PSP (Payment Service Provider) | Authorizes, captures, refunds and queries payment status |
| 5 | Organizer | Ticket & Event Platform | Creates, publishes and cancels own events; checks ownership of the event |
| 6 | Admin / Operator | Ticket & Event Platform | Runs reconciliation and manual operations through the protected Admin API |
| 7 | Scanner | Ticket & Event Platform | Validates a ticket at entry (ISSUED to USED at most once) |
| 8 | Buyer | Keycloak | Signs in (Authorization Code + PKCE) |
| 9 | Organizer | Keycloak | Signs in (Authorization Code + PKCE) |
| 10 | Admin / Operator | Keycloak | Signs in (Authorization Code + PKCE) |
| 11 | Scanner | Keycloak | Signs in (Authorization Code + PKCE) |
| 12 | Ticket & Event Platform | Keycloak | Validates access JWT against cached JWKS; checks scopes and roles |


## How to read it

- **System boundary.** Only the platform itself is inside the
  boundary. PSP and Keycloak are external systems; the four persons
  are external actors. Internal stores and runtimes (PostgreSQL,
  Temporal) are not Context-level elements — see task 1.3-02.
- **Authentication vs. authorization.** All four persons authenticate
  against Keycloak (OIDC/OAuth2, Authorization Code + PKCE). The
  platform validates the resulting access JWT against Keycloak's
  cached JWKS and checks scopes/roles, but Keycloak does not replace
  resource-level authorization: for example, `ROLE_ORGANIZER` alone
  does not allow editing any event — Catalog additionally checks
  event ownership (§3.2). Relevant scopes: `booking:write`,
  `catalog:write`, `ticket:validate`, `admin:operations`.
- **Payment direction matters.** The platform calls the PSP for
  authorize/capture/refund/status inquiry, and the PSP calls the
  platform back with signed webhooks. A webhook is durably saved to
  the Payment Inbox before acknowledging success. A buyer returning
  from a 3-D Secure page is **not** proof of payment; the source of
  truth is a verified PSP webhook or server-to-server status inquiry
  (§3.1, §3.6). While capture outcome is unknown, inventory stays
  `ALLOCATED` — never release on assumption (coding-rules §2).
- **Scanner.** Ticket validation is a single, idempotent transition
  `ISSUED` → `USED` (at most once, including under concurrent
  scans); it is not a general browsing or booking API (§3.7, §5.4).
- **Admin / operator.** Operations go through the protected Admin
  API / operations console, not direct SQL. Access is limited to
  `admin:operations`, actions require a reason and audit trail, and
  manual financial corrections require four-eyes control; manual
  retries reuse the original `operation_id` (§3.12).
- **Not in this diagram.** Kafka, Redis, Admission Control and
  notifications are Release 1 / future scope and are not synchronous
  dependencies of the purchase path (§1, §2 of coding-rules.md).
  The PSP shown here is the MVP PSP emulator behind the adapter
  interface; a real PSP integration is future scope.

## Verification

Render check is recorded in the task handoff for 1.3-01 (exact
command and observed result). Both diagrams use the Mermaid
`C4Context` diagram type.
