> **Kanban rule:** For board-tracked reviews, use `templates/kanban/code-review-report.md` as the canonical review result. This file is supplementary guidance. Independent code review is assigned on demand for high-risk changes; it is not a mandatory pipeline gate.

# Code Review Report

- **Task/PR:** <ID/link>
- **Reviewer:** `06-code-reviewer`
- **Commit:** <SHA>
- **Review status:** `APPROVE | APPROVE_WITH_NON_BLOCKING_NOTES | CHANGES_REQUIRED`

## 1. Scope reviewed
<Files/modules/contracts and specification/ADR references.>

## 2. Findings
| ID | Severity | File/line | Problem and impact | Required change |
|---|---|---|---|---|
| <id> | <BLOCKER/HIGH/MEDIUM/LOW> | <path:line> | <finding> | <action> |

Severity guide:
- `BLOCKER`: invariant violation, financial corruption, overselling, security compromise, irrecoverable data loss, unsafe production migration.
- `HIGH`: duplicate side effect, broken recovery, cross-module persistence access, critical race, material contract break.
- `MEDIUM`: material maintainability, operational, performance, or bounded correctness issue.
- `LOW`: non-blocking clarity, style, or documentation issue.

## 3. Checklist
- [ ] Specification and ADR alignment
- [ ] Task scope and assigned file ownership
- [ ] Module boundaries and dependency direction
- [ ] Transaction and state transition correctness
- [ ] Idempotency and duplicate-delivery handling
- [ ] Unknown outcome and recovery behavior
- [ ] Migration safety and DB constraints
- [ ] Temporal determinism/replay/versioning, if applicable
- [ ] Authentication, authorization, and secret handling
- [ ] Meaningful tests, including relevant races/failures
- [ ] Observability and documentation

## 4. Verification
<Commands actually run and observed results. Clearly mark checks not run.>

## 5. Residual risk
<Accepted limitations or follow-up work.>

## 6. Decision
<One of the review statuses, with concise rationale.>
