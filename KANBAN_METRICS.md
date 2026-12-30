# Kanban Metrics and Flow Review

## Purpose

Metrics are used to detect queues, blockers, rework and workflow problems. They are not a ranking system for agents and must not incentivize rushing through correctness gates.

## Metrics

| Metric | Definition | How to use it |
|---|---|---|
| Parent Lead Time | Time from Orchestrator selecting a plan item to parent `Done` | Understand end-to-end delivery time |
| Child Cycle Time | Time from child `In Progress` to `Agent Handoff` | Find execution bottlenecks |
| End-to-End Cycle Time | Time from first child start to parent acceptance | Understand actual delivery flow |
| Throughput | Completed parent plan items per reporting period | Track sustainable delivery, not individual productivity |
| WIP | Number of active parent/child cards by stage | Detect overload and queues |
| Work Item Age | Time a card has spent in its current active state | Identify stale work |
| Blocked Time | Total time under BLOCKED overlay | Identify unresolved dependencies and decisions |
| Rework Rate | Share of child tasks returned for material correction | Improve assignment quality and acceptance criteria |
| First-Pass Yield | Share of tasks accepted by QA/review without a material rework loop | Measure readiness and implementation quality |
| Queue Time | Time between `Ready for Assignment` and `Assigned`, or between QA/Review arrival and start | Identify specialist bottlenecks |

## Review cadence

- At each Orchestrator cycle: inspect WIP, blockers, aging and assignment conflicts.
- At each parent completion: record parent lead time, rework reasons and noteworthy lessons.
- At the end of a sprint section: review throughput, blocked time and recurring bottlenecks.

## Interpretation rules

- Do not optimize throughput by weakening tests, skipping review or merging unaccepted work.
- Do not compare agents by raw task counts; task complexity and risk differ.
- A rising queue at QA or Review indicates a capacity or handoff problem, not permission to skip the gate.
- Long cycle time should trigger scope/dependency analysis, not automatic task splitting after work has started.
- Keep measurement overhead small. Capture timestamps automatically where the board supports it.
