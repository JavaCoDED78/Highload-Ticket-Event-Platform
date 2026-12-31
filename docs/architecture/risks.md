# Open Questions and Risks Register

This register is the single place for unresolved decisions and risks
that are not yet fixed by the specification or an accepted ADR. It is
maintained under task 1.1-05; the specification requires that all
deviations from targets and open risks be recorded here or in an ADR
(specification §17, item 20).

Rules:

- Every entry has exactly one **Owner** (a role from
  `agents/SOULS_INDEX.md`). An entry without an owner is not accepted.
- An entry is closed only by an accepted ADR, a specification change, or
  recorded evidence — never by deleting the row. Closed entries keep
  their ID and link to the closing ADR or evidence.
- Owners review their entries when the linked sprint block starts and
  when new evidence appears; do not mark a risk as mitigated without
  the verification named in the entry.
- This register does not decide anything. Decisions belong in ADRs
  (see `docs/templates/adr.md`); runbooks belong in `docs/runbooks/`.

Status values: `Open` — undecided / unmitigated; `In progress` — owner
is working on the decision or mitigation; `Closed` — resolved, with a
link to the ADR or evidence.

## Open questions (specification §20 — decisions required before production)

These do not block core MVP implementation, but must be approved in the
corresponding ADR before production rollout.

| ID | Question | Source | Owner | Status | Closing ADR / evidence |
|---|---|---|---|---|---|
| OQ-01 | Peak business load: expected concurrent visitors, purchases, seats/GA capacity, and traffic distribution across events. | Spec §20.1 | `09-performance-engineer` | Open | TBD — benchmark profile (sprint 10) |
| OQ-02 | Target availability SLO and RPO/RTO for Booking, Inventory, Payment/Ledger, and Ticketing. | Spec §20.2 | `07-platform-devops-engineer` | Open | TBD — ADR (sprint 12) |
| OQ-03 | Jurisdictions, legal basis, and retention periods for PII, orders, financial records, and audit records. | Spec §20.3 | `08-security-engineer` | Open | TBD — privacy/retention matrix (task 1.7-13) |
| OQ-04 | Platform fee, tax rules, currency/rounding, revenue-recognition point, and organizer liability scheme. | Spec §20.4 | `01-domain-system-architect` | Open | TBD — ADR-012 |
| OQ-05 | Real PSP: authorize/capture, 3-D Secure, idempotency, status inquiry, webhook signing, refund, and settlement files. | Spec §20.5 | `02-backend-engineer` | Open | TBD — PSP integration decision |
| OQ-06 | Refund policy after event start/end and handling of already-used tickets. | Spec §20.6 | `01-domain-system-architect` | Open | TBD — ADR-015 |
| OQ-07 | Whether partial refunds, organizer payouts, and automated chargeback management are needed in future releases. | Spec §20.7 | `01-domain-system-architect` | Open | TBD — future-release decision |
| OQ-08 | Whether Redis, Kafka, ClickHouse, Kubernetes, and service extraction are needed; decided by benchmark, profile, and cost model. | Spec §20.8 | `09-performance-engineer` | Open | TBD — ADR-019–022 |
| OQ-09 | Target Ticket Validation profile: scanners at gates, number of gates, offline requirements. | Spec §20.9 | `02-backend-engineer` | Open | TBD — ticketing NFR profile |
| OQ-10 | Extraction of Inventory, Payment, or Ticketing into separate services, allowed only by ADR after measurements and operational-cost analysis. | Spec §20.10 | `01-domain-system-architect` | Open | TBD — ADR (sprint 12) |

## Open questions — Booking state machine (deferred from 1.4-01)

Deferred in `docs/diagrams/booking-state.md` (Unresolved / deferred to ADR-010); not decided here.

| ID | Question | Source | Owner | Status | Closing ADR / evidence |
|---|---|---|---|---|---|
| OQ-11 | Guard for `HOLD_PENDING → FAILED` — which definitive hold/fraud refusals terminate the booking as `FAILED` versus retry/reconcile by `reservationId`, and the retry bound. | `docs/spec/v2_14.md` §3.5.1 (step 6), §5.1; `docs/diagrams/booking-state.md` (Unresolved) | `01-domain-system-architect` | Open | task 1.4-02; canonical ADR-010 (block 4.8, tasks 4.8-01/4.8-02) |
| OQ-12 | Terminal state after completed compensation — `CANCELLED` vs `FAILED`, and under which conditions. | `docs/spec/v2_14.md` §3.5.4, §4.5, §5.1; `docs/diagrams/booking-state.md` (Unresolved) | `01-domain-system-architect` | Open | task 1.4-02; canonical ADR-010 (block 4.8, tasks 4.8-01/4.8-02) |
| OQ-13 | Race precedence for `pay` / `cancel` / expiry / confirmation — winner per pair (e.g. pay vs cancel, cancel vs expiry, confirm vs cancel). | `docs/spec/v2_14.md` §3.5.4, §4.5; `docs/diagrams/booking-state.md` (Unresolved) | `03-workflow-engineer` | Open | task 1.4-03; canonical ADR-010 (block 4.8, task 4.8-01) |

## Open questions — Inventory state machine (deferred from 1.4-04)

Deferred in `docs/diagrams/inventory-reserved-seating.md` (Unresolved / deferred); not decided here.

| ID | Question | Source | Owner | Status | Closing ADR / evidence |
|---|---|---|---|---|---|
| OQ-14 | Exact business rules gating the two administrative transitions `AVAILABLE → BLOCKED` and `BLOCKED → AVAILABLE` beyond "business rules met" (§3.4.3) — who may block/unblock, when (sales state, hold/allocated/sold presence), and any side effects. | `docs/spec/v2_14.md` §3.4.3; `docs/diagrams/inventory-reserved-seating.md` (Unresolved) | `01-domain-system-architect` | Open | TBD — admin-command design |

## Risks

Risks derived from the non-negotiable invariants in root `AGENTS.md` /
`docs/architecture/coding-rules.md` §2. Each risk names the invariant at
stake; mitigation is only claimed when the linked test or ADR exists.

| ID | Risk | Invariant at stake | Owner | Status | Mitigation / verification |
|---|---|---|---|---|---|
| R-01 | Overselling under contention: two buyers obtain the same `(eventId, seatId)` or GA capacity exceeds `TOTAL_CAPACITY`. | No overselling; PostgreSQL is inventory authority | `04-database-engineer` | Open | Conditional updates / locking in Inventory; concurrency tests (sprint 3.8). No evidence yet — no Inventory code exists. |
| R-02 | Inventory released while a capture outcome is unknown, or a late authorize recreates an expired hold. | Unknown outcome is not failure; `ALLOCATED` is held until a trustworthy result; late authorize is voided | `03-workflow-engineer` | Open | Unknown-outcome handling and `VOID` intents in Booking Workflow (sprints 5.8, 5.13). No evidence yet — no Workflow code exists. |
| R-03 | Duplicate capture effect from a repeated request, webhook, or out-of-order webhook. | At-least-once + idempotent processing; stable operation IDs | `02-backend-engineer` | Open | Payment idempotency, webhook Inbox, operation state machine (sprints 5.4, 5.6). No evidence yet — no Payment code exists. |
| R-04 | Duplicate active ticket for one unit/seat, or a ticket used more than once under concurrent scans. | At most one active ticket per unit; `ISSUED → USED` at most once | `02-backend-engineer` | Open | Idempotent issuance and atomic validation (sprint 6.2, 6.4). No evidence yet — no Ticketing code exists. |
| R-05 | Ledger imbalance or mutation of posted history. | Append-only double-entry; debit equals credit per transaction and currency | `04-database-engineer` | Open | Ledger constraints and compensating entries only (sprint 5.7). No evidence yet — no Ledger code exists. |
| R-06 | Silent stall of the Payment relay or command dispatcher: process alive but not progressing. | Durable delivery of payment results and workflow commands | `03-workflow-engineer` | Open | Lag/age metrics and alerts (sprints 5.9, 4.10). No evidence yet — no relay/dispatcher code exists. |
| R-07 | PSP outage or slow response exhausts connection pools or is misclassified as failure. | PSP protection; "not sent" is distinct from `UNKNOWN` | `02-backend-engineer` | Open | Bulkhead / rate limits decided in ADR-014 (sprint 5.5). No evidence yet — no PSP adapter exists. |
| R-08 | Release-1 infrastructure (Kafka, Redis, Admission Control) introduced before measurements justify it. | Release boundaries; PostgreSQL remains authority | `00-tech-lead-orchestrator` | Open | Gate: no Release-1 component without measurements and an approved ADR (sprints 10.2–10.4). |
| R-09 | PII, payment data, or secrets leak into logs, traces, or metrics labels. | No sensitive data in logs/traces; high-cardinality ID labels banned | `08-security-engineer` | Open | Logging/masking policy (sprint 2.7) and leak tests (sprint 6.5). No evidence yet — no application code exists. |
| R-10 | Unreviewed changes to 🔍-marked areas (Inventory, Payment/Ledger, migrations, idempotency, Workflow, CI) by a single developer plus agents. | Definition of Done: line-by-line review of 🔍 tasks | `00-tech-lead-orchestrator` | Open | Orchestrator acceptance gate per block; no bypass in this register. |

## How to add an entry

1. Use the next free ID in the relevant table (`OQ-<nn>` or `R-<nn>`);
   never reuse or renumber an existing ID.
2. State the question or risk in one sentence, cite the source
   (specification section, ADR, or invariant), and set exactly one owner.
3. Record the gate that closes the entry (ADR number, sprint, or
   evidence) and keep the entry `Open` until that evidence exists.
