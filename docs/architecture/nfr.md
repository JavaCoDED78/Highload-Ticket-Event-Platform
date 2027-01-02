# Non-Functional Requirements — Target Performance (§9.1)

> Status: **PROVISIONAL**

> This is a provisional transfer for sprint plan block **1.7**
> (task **1.7-10**) of the target performance figures from
> [specification §9.1](../spec/v2_14.md). Every transferred target
> below is **PROVISIONAL**.

## Purpose

Provide a single provisional NFR reference for the target
performance figures of specification §9.1, covering all 7
scenarios:

1. Catalog Read
2. Inventory Reserve
3. Inventory contention
4. Booking create + hold API
5. Ticket Validation
6. Checkout completion
7. AI Search

## Sources

- [Specification §9.1](../spec/v2_14.md) — "Целевые показатели
  производительности" (target performance indicators): initial
  throughput and latency targets, measurement-boundary notes, and
  the required report contents. This document transfers §9.1 only;
  it adds no decisions and fixes no new targets.
- `docs/plan/sprints_v2_14.md` — block 1.7, task 1.7-10
  (dependency on block 1.6 satisfied: all 1.6 tasks are marked
  done).

## Provisional status

The figures in §9.1 are **initial engineering goals for a
reproducible benchmark, not a production-capacity promise**.
Stand configuration and data profile are fixed in the report;
changing the targets is done by ADR based on measurements. No
figure in this document is presented as a guaranteed production
SLO. Each row in the table below is marked **PROVISIONAL**.

## Target performance indicators (from §9.1)

| # | Scenario | Initial throughput target | Target latency | Status |
|---|---|---:|---|---|
| 1 | Catalog Read | ≥ 3 000 RPS | p99 ≤ 50 ms | PROVISIONAL |
| 2 | Inventory Reserve, one hot event distributed across many seats/GA units | ≥ 1 000 RPS | p99 ≤ 150 ms | PROVISIONAL |
| 3 | Inventory contention, one specific seat / small GA remainder | separately measure the conflict profile | p99 and conflict share recorded separately | PROVISIONAL |
| 4 | Booking create + hold API | ≥ 100 RPS | p99 ≤ 500 ms for the API response; hold state measured separately | PROVISIONAL |
| 5 | Ticket Validation (distributed `ticketId`, `ISSUED → USED` mutation) | ≥ 500 RPS per one event/test partition | p99 ≤ 100 ms | PROVISIONAL |
| 6 | Checkout completion | defined by the PSP profile and authorize/capture time; the API does not block for the whole PSP cycle | measure the time from create to terminal state separately | PROVISIONAL |
| 7 | AI Search | outside the purchase critical SLO | separate latency budget at the AI stage | PROVISIONAL |

Scenarios 3, 6, and 7 have **no numeric target in §9.1**; none is
invented here. Their throughput/latency treatment is exactly as
stated in the table.

The Ticket Validation profile (scanners at gates, number of gates,
offline requirements) is not decided here. It is registered as
OPEN — OQ-09 in [`docs/architecture/risks.md`](risks.md).

## Measurement-boundary notes (from §9.1)

- RPS, p99, and error rate are measured at a defined API boundary.
- The Inventory Reserve target is component-level: the end-to-end
  purchase flow is bounded by the Booking create + hold target
  (≥ 100 RPS), and these figures are not summed and not directly
  compared.
- Waiting Room time is measured separately.
- Inventory Reserve needs two profiles: distributed requests
  within a hot event, and extreme contention for the same
  resource.
- Ticket Validation measures separately successful
  `ISSUED → USED` transitions and mass repeated/conflicting scans
  of one ticket.

## Report contents (from §9.1)

Every report states:

- CPU/RAM
- API/Worker instance counts
- software version
- DB size
- indexes
- connection pool
- DB config
- data volume
- cache hit ratio
- p50/p95/p99
- error rate
- successful operations/sec
- conflict share
- concurrency profile

## Scope fence

This document transfers specification §9.1 only. Sections
9.2 (Correctness SLO), 9.3 (resilience/degradation), 9.4
(RPO/RTO/availability), and 9.5 (load model/scaling) are not
transferred here and are handled by other tasks. No target,
threshold, budget, or profile beyond §9.1 is introduced.

## Verification note

Verified after creation:

- `python tools/check_markdown_links.py` — exit 0 (all relative
  Markdown links resolve).
- Self-check: all 7 scenarios are present with the exact figures
  from §9.1 (Catalog Read ≥ 3 000 RPS / p99 ≤ 50 ms; Inventory
  Reserve ≥ 1 000 RPS / p99 ≤ 150 ms; Booking create + hold API
  ≥ 100 RPS / p99 ≤ 500 ms; Ticket Validation ≥ 500 RPS per one
  event/test partition / p99 ≤ 100 ms), and each row is marked
  PROVISIONAL.
