# Module Interfaces — Ticket & Event Platform

> Status: design-phase artifact for sprint plan block **1.3**
> (task **1.3-04**). This file describes the approved baseline in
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

This file is the future home of tasks 1.3-05 (data ownership),
1.3-06 (`fraud`), and 1.3-07 (`operations`). Those sections are
**not** written here; see
[Planned sections](#planned-sections-not-yet-written).

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.3, task 1.3-04
  (dependency on block 1.2 satisfied: all 1.2 tasks are marked
  done).
- [Specification §7.1](../spec/v2_14.md) — synchronous interfaces
  and internal contracts: the caller → owner table, the
  REST/OpenAPI and typed-interface rules, and the constraints
  preserved in [Constraints](#constraints-from-71).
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

## Planned sections (not yet written)

The following block 1.3 tasks will add sections to this file;
they are intentionally not pre-written here:

- **1.3-05** — data-ownership table from specification §2.2.
- **1.3-06** — `fraud`: inside `booking`, its own schema, separate
  interface.
- **1.3-07** — `operations`: read/admin orchestrator with no
  access to other modules' tables.

## Verification

Row-by-row completeness against §7.1 (10 rows, §7.1 order, no
rows omitted, duplicated, or altered) and the Markdown link check
are recorded in the task handoff for 1.3-04 (exact commands and
observed results).
