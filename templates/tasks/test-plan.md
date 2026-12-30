# Independent Test Plan

## Metadata
- **Task ID:** `QA-<number>`
- **Feature/build under test:** <commit/branch/version>
- **QA owner:** `05-qa-test-engineer`
- **Specification/ADR references:** <references>

## 1. Test objective
<Which acceptance criteria and risks are being verified?>

## 2. Scope and environment
- Components/modules:
- PostgreSQL/Testcontainers version/config:
- Temporal test environment:
- PSP emulator/fault profile:
- Test data shape:
- Environment limitations:

## 3. Test matrix
| ID | Scenario | Preconditions | Action/concurrency | Expected business result | Test level | Status/evidence |
|---|---|---|---|---|---|---|
| <id> | <scenario> | <preconditions> | <action> | <expected> | <unit/integration/e2e> | <pending> |

## 4. Mandatory invariant checks
- [ ] No Reserved Seating oversell.
- [ ] No GA capacity oversell.
- [ ] No duplicate hold/business operation on retry.
- [ ] No premature release when capture is unknown.
- [ ] No duplicate capture/ledger posting.
- [ ] No duplicate active ticket per unit/seat.
- [ ] At most one successful `ISSUED -> USED` transition.
- [ ] Duplicate/out-of-order events do not duplicate or regress state.
- [ ] Reconciliation actions are single-effect under concurrent claims.

## 5. Failure injection
<Process crashes, dependency outage, latency, duplicate delivery, delayed/out-of-order callbacks. State where and how injected.>

## 6. Execution record
| Command/test | Environment | Result | Evidence/link | Notes |
|---|---|---|---|---|
| <command> | <env> | <PASS/FAIL/SKIP/NOT RUN> | <evidence> | <notes> |

## 7. Findings
| ID | Severity | Reproduction | Expected vs actual | Owner | Status |
|---|---|---|---|---|---|

## 8. QA conclusion
`PASS | PASS_WITH_LIMITATIONS | FAIL | BLOCKED`

<Explain what is proven, what is not proven, and remaining risks.>
