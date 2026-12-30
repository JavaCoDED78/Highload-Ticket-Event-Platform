# Orchestrator Cycle Checklist

## Before selecting a task
- [ ] No parent item is already active
- [ ] Repository branch and commit checked
- [ ] Canonical sprint-plan file exists
- [ ] First incomplete item in source order identified
- [ ] No unapproved skip/reorder

## Before assignment
- [ ] Exact source reference recorded
- [ ] Specification/ADR/current code inspected
- [ ] Parent scope and acceptance criteria understood
- [ ] Child tasks are bounded and necessary
- [ ] Each child has one primary owner
- [ ] Allowed/forbidden paths recorded
- [ ] Dependencies and parallelism verified
- [ ] Required design/contract approvals complete
- [ ] Direct dispatch sent to each named worker

## During execution
- [ ] Only one parent item active
- [ ] Worker WIP within limits
- [ ] No overlapping file ownership
- [ ] Blockers have owner and next action
- [ ] Out-of-scope findings are routed, not silently added

## Before closing parent
- [ ] Handoffs validated against actual diffs/evidence
- [ ] Integration complete
- [ ] Required tests passed
- [ ] Independent QA passed
- [ ] Independent review approved
- [ ] Required human approvals recorded
- [ ] Docs/contracts/migrations updated
- [ ] All children accepted
- [ ] Acceptance record completed
- [ ] Sprint-plan completion marker updated without scope/wording changes

## Advance
- [ ] Parent marked Done
- [ ] No prior active parent remains
- [ ] Only now select the next source-plan item
