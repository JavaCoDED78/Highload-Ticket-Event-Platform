# Kanban Metrics and Flow Review

## Purpose

Metrics are used to detect queues, blockers, rework and workflow problems. They are not a ranking system for agents and must not incentivize rushing through correctness gates.

## Metrics

| Metric | Definition | How to use it |
|---|---|---|
| Parent Lead Time | Time from Orchestrator selecting a plan item to parent `Done` | Understand end-to-end delivery time |
| Child Cycle Time | Time from child `running` to `review` (handoff) | Find execution bottlenecks |
| End-to-End Cycle Time | Time from first child start to parent acceptance | Understand actual delivery flow |
| Throughput | Completed parent plan items per reporting period | Track sustainable delivery, not individual productivity |
| WIP | Number of active parent/child cards by stage | Detect overload and queues |
| Work Item Age | Time a card has spent in its current active state | Identify stale work |
| Blocked Time | Total time under BLOCKED overlay | Identify unresolved dependencies and decisions |
| Rework Rate | Share of child tasks returned for material correction | Improve assignment quality and acceptance criteria |
| First-Pass Yield | Share of tasks accepted without a material rework loop | Measure readiness and implementation quality |
| Queue Time | Time a child card spends in `ready` before dispatch spawns it (`running`), or between QA/specialist arrival and start | Identify specialist bottlenecks |

## Collection

- Tool: `tools/collect_metrics.py` reads `kanban.db` directly (the same data
  `hermes kanban stats`/`runs` expose, with exact event timestamps) and
  appends one JSON snapshot per run to `docs/metrics/kanban_metrics.jsonl`.
- Cadence: once per Orchestrator cycle (runbook section 1) — the printed
  summary is inspected for queues, blockers, aging and rework; at parent
  acceptance the lead-time/rework lines and lessons are recorded on the
  parent card (runbook section 9).
- Computed automatically: WIP and work-item age (live board); lead time
  (created → completed) with a plan-item subset (`idempotency_key`
  `sprint-*`, non-review) as the parent lead-time proxy; child cycle time
  (first dispatch → first review handoff); queue time (ready → first
  dispatch); throughput (completed events per window); rework rate and
  first-pass yield (two or more review handoffs on one card, or a run
  recording a `changes_required`/`changes_requested` outcome).
- Not computable from current board data: blocked time — the platform does
  not record `blocked` events; the tool measures `blocked`/`unblocked`
  pairs when they appear and reports null otherwise.

## Review cadence

- At each Orchestrator cycle: inspect WIP, blockers, aging and assignment conflicts.
- At each parent completion: record parent lead time, rework reasons and noteworthy lessons.
- At the end of a sprint section: review throughput, blocked time and recurring bottlenecks.

## Interpretation rules

- Do not optimize throughput by weakening tests, skipping QA or merging unaccepted work.
- Do not compare agents by raw task counts; task complexity and risk differ.
- A rising queue at QA indicates a capacity or handoff problem, not permission to skip the gate.
- Long cycle time should trigger scope/dependency analysis, not automatic task splitting after work has started.
- Keep measurement overhead small. Capture timestamps automatically where the board supports it.
