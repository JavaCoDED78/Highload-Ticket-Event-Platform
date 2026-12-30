# Agent Dispatch Template

> The Orchestrator sends this directly to one named agent. A board card without a direct assignment is not authorization to work.

## Assignment metadata
- **Assignment ID:** `[ASSIGNMENT-ID]`
- **Parent Plan Item ID:** `[PARENT-ID]`
- **Source plan:** `docs1/plan/sprints_v2_14.md` — `[sprint heading / exact task label]`
- **Assigned agent:** `[agent-id]`
- **Primary owner:** `[agent-id]`
- **Supporting agents:** `[none or explicitly bounded roles]`
- **Board card:** `[URL/ID]`
- **Status:** `ASSIGNED`

## Objective
`[One measurable outcome.]`

## Scope
### In scope
- `[item]`

### Out of scope
- `[item]`

## References
- Specification: `[v2.14 section]`
- ADRs: `[approved ADR IDs]`
- Frozen contract/design: `[document/version]`
- Relevant code/tests: `[paths]`

## File ownership
- **Allowed paths:** `[exact paths]`
- **Forbidden paths:** `[exact paths or areas]`
- **Generated files:** `[policy]`

## Dependencies
- **Must be completed first:** `[IDs]`
- **May run in parallel with:** `[IDs and reason]`
- **Must not overlap with:** `[IDs and paths]`

## Acceptance criteria
1. `[observable outcome]`
2. `[observable outcome]`

## Verification
- Commands: `[exact commands]`
- Required tests: `[tests]`
- Checks not available: `[explicitly list]`

## Expected handoff
Use `templates/kanban/agent-handoff.md`. Include changed files, diff/commit, exact command output/results, limitations, assumptions, risks and next action.

## Operating constraints
- Do not select or claim another task from the sprint plan or board.
- Do not create or assign work to another agent.
- Do not change scope, acceptance criteria, contracts or architecture without Orchestrator approval.
- Update only this assigned card's execution status.
- Raise a blocker instead of guessing or silently widening scope.

## Direct instruction
`[Role-specific, concise imperative task prompt.]`
