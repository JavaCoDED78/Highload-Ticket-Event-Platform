# Child Assignment Card — Named Worker

## Identity
- **Assignment ID:** `[WORK-<PARENT>-<NN>]`
- **Parent Plan Item ID:** `[PLAN-ID]`
- **Source plan reference:** `docs/plan/sprints_v2_14.md` / `[sprint + exact task label]`
- **Title:** `[bounded outcome]`
- **Primary owner:** `[one exact agent ID]`
- **Supporting agents:** `[none or bounded contribution]`
- **Status:** `ready` (Hermes status; logical phase: Ready for Assignment)
- **Board card:** `[ID/URL]`

## Objective
`[One concrete, observable result with a clear boundary.]`

## Scope
### In scope
- `[specific behavior/files]`

### Out of scope
- `[explicit exclusions]`

## References and prerequisites
- Spec sections: `[refs]`
- ADRs/contracts: `[IDs and versions]`
- Predecessor assignments: `[IDs]`

## File ownership
- Allowed paths: `[exact paths]`
- Forbidden paths: `[paths/areas]`
- No concurrent writer: `[files]`

## Acceptance criteria
1. `[testable result]`
2. `[testable result]`

## Verification
- Commands: `[commands]`
- Expected result: `[expected]`
- Required artifacts: `[logs/coverage/screenshots/CI link/etc.]`

## Dispatch and permissions
- Dispatch sent by: `00-tech-lead-orchestrator`
- Dispatch reference: `[message/ID]`
- Worker may update: own status, progress, handoff, blocker and findings
- Worker may not: self-assign, reassign, change parent scope, modify sprint-plan order/wording/completion marker, mark parent Done

## Handoff
Use `templates/kanban/agent-handoff.md`.
