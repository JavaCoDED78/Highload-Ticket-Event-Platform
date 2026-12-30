# Worker / Specialist Agent Runbook

## 1. Your work starts only with an explicit assignment

You do not select tasks from `docs/plan/sprints_v2_14.md` or from unassigned Kanban cards. You do not pull work, claim work, reserve work or create assignments. Only `00-tech-lead-orchestrator` can assign you a task.

If no direct assignment exists, do not start implementation. Ask the Orchestrator for the current assignment.

## 2. Before editing

Read, in order:

1. Repository root `AGENTS.md`.
2. The most specific local `AGENTS.md` for your files.
3. Your role's `agents/<agent-id>/SOUL.md`.
4. The exact assigned child card and dispatch prompt.
5. Referenced specification/ADR/contract sections supplied by the Orchestrator.

Inspect the current code and tests in your assigned scope. Confirm the allowed write set. If the task, contract or allowed paths are missing, stop before editing and ask the Orchestrator.

Do not independently scan the sprint plan for extra work. Use the parent ID and source reference in your task card only for traceability.

## 3. During execution

- Work only on the assigned objective and allowed paths.
- Keep changes small and reviewable.
- Preserve v2.14 invariants and approved ADRs.
- Do not change contract, schema, Workflow or module boundaries unless the assignment explicitly authorizes it and required approval exists.
- Do not add unrelated refactoring or dependencies.
- Run the requested checks and record exact commands/results.
- Keep your own assignment status current: dispatch moves your card to `running`; submit handoff with `hermes kanban request-review <id>` (→ `review`). Never run `complete` on your own card.
- During long-running operations (Testcontainers, builds, migrations), emit a liveness heartbeat every few minutes: `kanban_heartbeat` tool or `hermes kanban heartbeat <id> --note "<phase>"`.
- Raise `blocked` immediately if you cannot proceed safely.

You may not assign another agent. You may recommend a specialist, but the Orchestrator makes the assignment.

## 4. If the scope is insufficient or wrong

Stop and report:

- what is missing or contradictory;
- evidence and exact source references;
- why implementation cannot safely continue;
- the smallest decision or updated assignment required.

Do not invent acceptance criteria or make unilateral architectural decisions.

## 5. Handoff requirements

Submit a complete handoff using `templates/kanban/agent-handoff.md`. Include changed files, diff/commit, contracts, tests run, exact outcomes, tests not run, assumptions, limitations, known risks and suggested next action.

Do not mark the parent plan item Done. Do not update its sprint checkbox. Do not claim QA/review/acceptance unless you were explicitly assigned that role and the report is attached.

## 6. Out-of-scope findings

Report newly discovered defects or follow-ups to the Orchestrator. Do not silently fix or enqueue them. For a critical safety/correctness issue, report immediately and pause affected work.
