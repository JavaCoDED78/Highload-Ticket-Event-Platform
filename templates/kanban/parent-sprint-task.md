# Parent Kanban Card — Sprint Plan Item

## Identity
- **Parent ID:** `[PLAN-Sxx-ITEM-yy]`
- **Title:** `[exact task title from source plan]`
- **Source:** `docs/plan/sprints_v2_14.md`
- **Sprint heading:** `[exact heading]`
- **Source task label/number:** `[exact text]`
- **Source commit SHA/version:** `[SHA/version]`
- **Source line range / exact excerpt:** `[reference]`
- **Selected by:** `00-tech-lead-orchestrator`
- **Selected at:** `[timestamp]`
- **Parent owner:** `00-tech-lead-orchestrator`
- **Status:** `SELECTED`
- **Blocked:** `false`

## Source-plan wording
> `[Copy the task wording exactly; do not paraphrase the source here.]`

## Intended outcome
`[Orchestrator's concise interpretation, clearly separated from source wording.]`

## Specification and ADR references
- Specification: `[sections]`
- Approved ADRs: `[IDs]`

## Repository baseline
- Branch: `[branch]`
- Commit: `[SHA]`
- Relevant modules/files: `[paths]`

## Analysis
- Current behavior: `[facts]`
- Gaps: `[facts]`
- Assumptions: `[explicit assumptions]`
- Risks: `[risk and mitigation]`
- Open decisions: `[decision / approver]`

## Decomposition
| Child assignment ID | Agent ID | Outcome | Depends on | Write set |
|---|---|---|---|---|
| `[ID]` | `[agent]` | `[outcome]` | `[IDs]` | `[paths]` |

## Parallelism decision
- Parallel children: `[yes/no]`
- Rationale: `[contract stability, disjoint write sets, dependency state]`
- Integration order: `[sequence]`

## Parent acceptance criteria
1. `[criterion from source/spec]`
2. `[criterion]`

## Evidence and decisions
| Item | Link/reference | Result |
|---|---|---|
| Implementation | `[link]` | `[status]` |
| QA | `[link]` | `[status]` |
| Review (on demand) | `[link]` | `[status]` |
| Human approval | `[link]` | `[status/not required]` |

## Blockers and decision log
- `[timestamp] — [issue/decision/owner/next action]`

## Closure
- [ ] All child assignments accepted
- [ ] Integration complete
- [ ] Required tests passed with evidence
- [ ] QA passed
- [ ] Code review approved (when independently assigned)
- [ ] For 🔍-flagged tasks: owner line-by-line review approval recorded on card(s)
- [ ] Required human approvals recorded
- [ ] Documentation/contracts/migrations updated
- [ ] No open blocker or blocking finding
- [ ] Source plan completion marker updated without wording changes

**Done evidence:** `[PR/commit/CI/test/approval links]`
