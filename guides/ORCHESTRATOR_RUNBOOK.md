# Orchestrator Runbook

**Role:** `00-tech-lead-orchestrator`  
**Exclusive responsibility:** selecting sprint-plan items, decomposing work and assigning agents.

## 1. Start-of-cycle checklist

1. Read root `AGENTS.md`, this runbook and the latest board state.
2. Verify the repository branch and commit.
3. Verify `docs1/plan/sprints_v2_14.md` exists.
4. Check whether a parent item is already active. If yes, resume it; do not select another.
5. If no parent is active, identify the first incomplete item in the plan's defined order.
6. Record its exact source reference and selected commit SHA.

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

Create the smallest useful child assignments. Typical child categories:

- architecture/domain analysis (when needed);
- contract/schema/database design (when needed);
- implementation;
- test-plan preparation and independent QA;
- code review;
- security/performance/DevOps specialist check (only when relevant);
- documentation/update.

An agent can be both a design contributor and the later implementer only when independent review remains available and task risk permits it. For critical behavior, keep design/implementation/review independence.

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

Do not write vague assignments such as "help with Inventory". Write a bounded outcome, for example: "Implement the Inventory application operation against contract INV-HOLD-v1; edit only the assigned Inventory application files; add unit tests; do not modify migration or Workflow files."

## 6. Control execution

- Keep one active top-level sprint item.
- Keep one active implementation assignment per worker.
- Parallelize child assignments only when their contracts and write sets are independent.
- Inspect progress through board updates and handoffs; do not ask for repeated status messages when a card is current.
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

## 8. Integration, QA and review

1. Integrate child changes in dependency order.
2. Resolve conflicts without broad unrelated refactoring.
3. Ensure tests pass at the appropriate level.
4. Assign independent QA with the approved acceptance criteria and risk scenarios.
5. Assign an independent Code Reviewer after QA/implementation evidence is available (or in parallel with QA only when review can be meaningful and write sets are stable).
6. For critical areas, require human review: Inventory transitions, Payment/Ledger, Booking/Payment arbitration, idempotency, security-sensitive authorization, migrations, Temporal Workflow versioning, CI and production topology.
7. Rework findings through explicit correction assignments; retain review history.

## 9. Close parent and advance plan

Before `Done`, verify:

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
