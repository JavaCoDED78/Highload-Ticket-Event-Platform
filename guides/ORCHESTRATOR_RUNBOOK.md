# Orchestrator Runbook

**Role:** `00-tech-lead-orchestrator`  
**Exclusive responsibility:** selecting sprint-plan items, decomposing work and assigning agents.

## 1. Start-of-cycle checklist

1. Read root `AGENTS.md`, this runbook and the latest board state.
2. Run the permissions audit over the recent window and post it on the active parent card: `python tools/audit_permissions.py --since-days 7 --post-to <parent-id>` (whole board if no parent is active yet). ERROR findings must be resolved or explicitly accepted by the project owner before new work is dispatched; the audit replays board events against `config/agent-permissions.yaml` because the platform does not enforce the matrix mechanically.
3. Collect the flow-metrics snapshot: `python tools/collect_metrics.py` appends one timestamped record (WIP and work-item age, lead/cycle/queue time, throughput, rework rate and first-pass yield) to `docs/metrics/kanban_metrics.jsonl`; inspect the printed summary for queues, blockers, aging and rework per the `KANBAN_METRICS.md` review cadence.
4. Verify the repository branch and commit.
5. Verify `docs/plan/sprints_v2_14.md` exists.
6. Check whether a parent item is already active. If yes, resume it; do not select another.
7. If no parent is active, identify the first incomplete item in the plan's defined order.
8. Record its exact source reference and selected commit SHA.

## 2. Select exactly one source-plan item

Do not batch-select a list of sprint tasks. Select one top-level item, create its parent card and move it to `Selected`.

If the first incomplete plan item is ambiguous, already marked complete but not supported by repository evidence, depends on an unresolved decision, or conflicts with the specification, stop and request clarification/approval. Do not silently jump to a later item.

## 3. Analyze and decompose

Inspect:

- exact plan item wording and nearby sprint context;
- relevant v2.14 sections;
- accepted ADRs;
- current source code, module boundaries and tests;
- relevant AGENTS.md files;
- external contracts/integration constraints;
- known failures and unfinished work.

Classify the work and decide which roles are actually required. Do not activate all agents for every task.

Create the smallest useful child assignments. **Default granularity is the
plan block, not the atomic task:** the sprint plan defines a block as "one PR
or several small ones" with tasks executed top-down. One child card per block
keeps ceremony (card, handoff, acceptance) proportional; 810 per-task cards
would make overhead dominant. Use per-task cards only when a block is too
large for one work session/PR, or when the Orchestrator explicitly decides so
(`tools/seed_tasks.py --granularity task`). Typical child categories:

- architecture/domain analysis (when needed);
- contract/schema/database design (when needed);
- implementation;
- test-plan preparation and independent QA;
- security/performance/DevOps specialist check (only when relevant);
- documentation/update.

An agent can be both a design contributor and the later implementer when task risk permits it. For critical behavior, keep design/implementation independence and require human review of the change.

## 4. Freeze design before dependent implementation

Do not dispatch implementation that depends on unresolved:

- business invariants or state transitions;
- module ownership or cross-module contracts;
- public API/event/DB schema;
- transaction/idempotency/concurrency semantics;
- Temporal Workflow contracts/versioning;
- security boundaries or authorization policy;
- deployment topology or release boundary.

Request the Architect or relevant specialist, obtain required project-owner approval, record ADR/contract version, then dispatch implementation.

## 5. Assign named agents

For every child assignment:

1. Select one primary owner by responsibility and capability.
2. Add supporting agents only when they have a defined contribution.
3. Assign exact allowed and forbidden paths.
4. Record predecessors and frozen interfaces.
5. Include acceptance criteria and actual verification commands.
6. Include the relevant role SOUL and local AGENTS instructions.
7. Send a direct dispatch prompt and update the board to `Assigned`.
8. Check `docs/architecture/risks.md` for OQ/R entries related to the task; name them in the scope pin. Never decide an Open OQ silently: mark only `OPEN` and register the deferred decision — do not resolve or close an entry without the gate named in the register (accepted ADR, specification change, or recorded evidence).

Do not write vague assignments such as "help with Inventory". Write a bounded outcome, for example: "Implement the Inventory application operation against contract INV-HOLD-v1; edit only the assigned Inventory application files; add unit tests; do not modify migration or Workflow files."

### Review-flag rule (plan 🔍)

The sprint plan marks tasks that require the project owner's line-by-line diff review (🔍; 390 of 810 tasks). At decomposition, check the flag for every selected task (see `tools/plan_manifest.json`, field `review`, or the plan line itself):

1. For a 🔍-flagged task, record `review_required: true` on the child card (and on the parent if the whole block is 🔍).
2. `tools/seed_tasks.py` embeds the review-gate section into the card body automatically for flagged tasks.
3. Before ticking the plan checkbox or moving the card to `done`, the Orchestrator must verify that the owner's line-by-line review approval is recorded as a card comment. Agent self-review or Orchestrator verification alone does NOT satisfy a 🔍 flag.
4. Suggested order for 🔍 tasks: worker handoff → Orchestrator verifies diff → owner line-by-line review recorded on the card → PR merge → Done + checkbox.

## 6. Control execution

- Keep one active top-level sprint item.
- Keep one active implementation assignment per worker.
- Parallelize child assignments only when their contracts and write sets are independent.
- Inspect progress through board updates and handoffs; do not ask for repeated status messages when a card is current.
- Check liveness of running workers: `python tools/check_stale_workers.py` flags every `running` card whose freshest heartbeat/start signal exceeds the threshold (default 15 min; workers heartbeat every few minutes on long operations). A stale card is a hung-worker candidate: inspect board events and the handoff, then `hermes kanban reclaim <id>` and re-dispatch if confirmed stuck. A silent worker is not automatically dead.
- When a worker reports a blocker, validate the blocker and assign an owner/next action.
- Do not let an agent silently expand scope or edit unassigned paths.

## 7. Validate handoffs

Reject an incomplete handoff. It must include:

- assignment and parent IDs;
- changed files and concise diff summary;
- public contract, schema or migration changes;
- exact commands executed and observed results;
- tests not run and reasons;
- assumptions and decisions;
- known defects, limitations and security/performance risks;
- links to branch/commit/PR/artifacts.

The Orchestrator must inspect the actual diff or relevant repository state where available. A narrative claim alone is not evidence.

## 8. Integration, QA and acceptance

1. Integrate child changes in dependency order.
2. Resolve conflicts without broad unrelated refactoring.
3. Ensure tests pass at the appropriate level.
4. Assign independent QA with the approved acceptance criteria and risk scenarios.
5. Verify the handoff evidence and the actual diff yourself; assign an independent Code Reviewer (06) on demand for high-risk changes.
6. For critical areas, require human review: Inventory transitions, Payment/Ledger, Booking/Payment arbitration, idempotency, security-sensitive authorization, migrations, Temporal Workflow versioning, CI and production topology.
7. Rework findings through explicit correction assignments; retain verification history.
8. Every deferred decision in the handoff/diff must have a corresponding `OQ-<nn>` row in `docs/architecture/risks.md` (or a registration follow-up). A deferred decision lacking a register entry blocks acceptance.
- At acceptance, grep the diff for `TODO|FIXME|deferred|OQ-` and verify every hit is registered in `docs/architecture/risks.md` (or covered by a registration follow-up); an unregistered hit blocks acceptance.

## 9. Close parent and advance plan

Before `Done`, verify:

- run the permissions audit over the parent's lifetime window (`python tools/audit_permissions.py --since-days <N> --post-to <parent-id>`); every ERROR must be resolved or explicitly accepted by the project owner, and the posted report is part of the acceptance record;
- record parent lead time, rework reasons and noteworthy lessons as a comment on the parent card (`KANBAN_METRICS.md` review cadence): board-level rework/throughput context comes from the latest `tools/collect_metrics.py` snapshot, the in-flight parent's elapsed time from its `work_item_age` entry;
- all child assignments are accepted/closed;
- acceptance criteria are met;
- required tests ran and evidence is attached;
- no blocker or unresolved critical finding remains;
- docs, migration and contract artifacts are updated;
- human approvals are recorded where required;
- the implementation is integrated according to repository policy.

Then update the sprint-plan completion marker without changing the task wording. Record the commit containing the completion marker and close the parent. Only now select the next incomplete plan item.

## 10. Orchestrator must never

- let agents self-select tasks;
- select multiple top-level plan items at once;
- skip/reorder a plan item without owner approval;
- assign overlapping write sets concurrently;
- create speculative work unrelated to the active parent;
- accept unsupported test claims;
- mark Done because a worker says "finished";
- alter business policy or architecture without required approval.
