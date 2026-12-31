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

```mermaid
%%{init: {'theme': 'base'}}%%
C4Context
    title System Context diagram for the Ticket & Event Platform

    Person(buyer, "Buyer", "Purchases tickets: browses the catalog, holds seats, creates a booking and pays")
    Person(organizer, "Organizer", "Manages own events: creates, publishes and cancels events")
    Person(admin, "Admin / Operator", "Operates the platform: reconciliation, manual retries and incident handling")
    Person(scanner, "Scanner", "Validates tickets at entry: scans a ticket and marks it used")

    System_Boundary(platform, "Ticket & Event Platform") {
        System(system, "Ticket & Event Platform", "Modular monolith: catalog, inventory, booking, payment, ticketing and operations modules behind one external REST/OpenAPI surface")
    }

    System_Ext(psp, "PSP (Payment Service Provider)", "Authorization, capture, refund and status inquiry; sends signed payment webhooks")
    System_Ext(keycloak, "Keycloak", "OIDC / OAuth2 identity provider: authentication, roles and scopes")

    Rel(buyer, system, "Browses catalog, holds inventory, creates booking and pays", "HTTPS / REST (OpenAPI)")
    Rel(buyer, psp, "Completes 3-D Secure challenge via redirect returned by the platform", "HTTPS (browser redirect)")
    Rel(psp, system, "Delivers signed payment status webhooks; status inquiry is the source of truth, not the browser return", "HTTPS webhook")
    Rel(system, psp, "Authorizes, captures, refunds and queries payment status", "HTTPS (PSP adapter)")
    Rel(organizer, system, "Creates, publishes and cancels own events; checks ownership of the event", "HTTPS / REST (OpenAPI)")
    Rel(admin, system, "Runs reconciliation and manual operations through the protected Admin API", "HTTPS / REST (OpenAPI)")
    Rel(scanner, system, "Validates a ticket at entry (ISSUED to USED at most once)", "HTTPS / REST (OpenAPI)")
    Rel(buyer, keycloak, "Signs in (Authorization Code + PKCE)", "OIDC / OAuth2")
    Rel(organizer, keycloak, "Signs in (Authorization Code + PKCE)", "OIDC / OAuth2")
    Rel(admin, keycloak, "Signs in (Authorization Code + PKCE)", "OIDC / OAuth2")
    Rel(scanner, keycloak, "Signs in (Authorization Code + PKCE)", "OIDC / OAuth2")
    Rel(system, keycloak, "Validates access JWT against cached JWKS; checks scopes and roles", "HTTPS / JWKS")

```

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
command and observed result). The diagram uses the Mermaid
`C4Context` diagram type.
