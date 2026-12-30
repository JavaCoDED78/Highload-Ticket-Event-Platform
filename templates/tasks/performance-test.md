# Performance / Load Test Task

## Metadata
- **Task ID:** `PERF-<number>`
- **System boundary:** <API/module/runtime>
- **Owner:** `09-performance-engineer`
- **Release stage:** <stage>

## 1. Question and objective
<What bottleneck/capacity behavior is being measured?>

## 2. Workload profile
- Scenario: `CATALOG | HOT_EVENT_INVENTORY | BOOKING_CHECKOUT | PAYMENT_WEBHOOK | TICKET_VALIDATION | EVENT_CANCELLATION | OTHER`
- Ramp-up:
- Steady-state duration:
- Burst duration/peak concurrency:
- Dataset size/events/seats/GA capacity/bookings:
- Operation mix and success/conflict/sold-out ratio:
- Retry/idempotency ratio:
- Provider latency/error/unknown profile:
- Cache state: `COLD | WARM | BOTH`

## 3. Environment
- Software commit/version:
- CPU/RAM and instance counts:
- API/Worker topology:
- PostgreSQL size/config/indexes:
- Connection pool and concurrency limits:
- Temporal configuration:
- Other enabled dependencies:

## 4. Pass/fail criteria
- Throughput:
- p50/p95/p99:
- Error rate:
- Correctness gates:
- Resource saturation limits:

Do not invent production capacity assumptions. Use approved profiles or mark the workload as an experimental benchmark.

## 5. Execution and results
| Run | Command/config | Throughput | p50 | p95 | p99 | Error rate | Correctness result |
|---|---|---:|---:|---:|---:|---:|---|
| <run> | <details> | <value> | <value> | <value> | <value> | <value> | <result> |

## 6. Bottleneck analysis
<Correlate client metrics with JVM/GC, Hikari, PostgreSQL locks/queries, Temporal queues, and enabled messaging/cache telemetry.>

## 7. Recommendation and retest
<Smallest justified optimization, trade-offs, owner, and repeatable validation plan.>
