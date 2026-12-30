# Independent Code Review Report

- Assignment ID: `[review assignment]`
- Parent Plan Item ID: `[parent]`
- Reviewer: `06-code-reviewer`
- Diff/PR/commit: `[link]`
- Result: `APPROVE | APPROVE_WITH_NON_BLOCKING_NOTES | CHANGES_REQUIRED | BLOCKED`

## Review scope
- Files reviewed: `[paths]`
- Specification/ADR references: `[refs]`
- Tests/evidence inspected: `[refs]`

## Findings
| ID | Severity | File/line | Finding | Required correction |
|---|---|---|---|---|
| `[REV-1]` | `[BLOCKER/MAJOR/MINOR/INFO]` | `[path:line]` | `[issue]` | `[action]` |

## Review checklist
- [ ] Scope and acceptance criteria respected
- [ ] v2.14 invariants preserved
- [ ] Module/data ownership boundaries respected
- [ ] Transaction/concurrency/idempotency behavior correct
- [ ] Error and unknown-outcome handling correct
- [ ] Security and sensitive-data concerns checked
- [ ] Tests are meaningful and cover failure paths
- [ ] No unnecessary dependencies or unrelated refactoring
- [ ] Documentation/contracts/migrations are consistent

## Verdict and next action
`[verdict]` — `[reason and requested action]`
