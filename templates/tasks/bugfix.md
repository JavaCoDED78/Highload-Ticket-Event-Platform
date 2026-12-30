# Bug Fix Task

## Metadata
- **Task ID:** `BUG-<number>`
- **Title:** <short title>
- **Severity:** `BLOCKER | HIGH | MEDIUM | LOW`
- **Primary owner:** <one agent>
- **Affected module(s):** <list>
- **Specification/ADR references:** <references>

## 1. Defect summary
<What is wrong? State the user-visible or invariant-level impact.>

## 2. Reproduction
- **Environment/version:** <details>
- **Preconditions/data:** <details>
- **Steps:**
  1. <step>
- **Observed result:** <actual behavior>
- **Expected result:** <correct behavior>
- **Evidence:** <logs, trace, failing test, screenshot, metric>

## 3. Root-cause hypothesis
<Separate confirmed facts from hypotheses. Do not present a hypothesis as proven.>

## 4. Invariant at risk
- <e.g. no overselling / no duplicate capture / no duplicate active ticket / no state regression>

## 5. Scope and ownership
- **Allowed files:** <paths>
- **Forbidden changes:** <paths/behaviors>
- **Primary owner:** <agent>

## 6. Fix strategy
<Minimal corrective approach and why it addresses the root cause.>

## 7. Regression tests
- [ ] Add a test that fails before the fix.
- [ ] Add related duplicate/concurrency/failure test where applicable.
- [ ] Run relevant module tests.
- [ ] Run integration/contract/Temporal tests where applicable.

## 8. Acceptance criteria
- [ ] Reproduction no longer occurs.
- [ ] Relevant invariant is preserved.
- [ ] No adjacent regression is introduced.
- [ ] Tests and checks are reported with actual results.

## 9. Residual risks / follow-ups
<Explicitly list anything not fixed.>
