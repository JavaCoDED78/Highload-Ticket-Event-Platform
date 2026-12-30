> **Kanban rule:** For all assigned worker tasks, use `templates/kanban/agent-handoff.md` as the canonical report. This legacy handoff template may be used only as supporting technical notes attached to that report.

# Agent Handoff

- **Task ID:** <ID>
- **From:** <agent ID>
- **To:** <agent ID / role>
- **Status:** `READY | BLOCKED | PARTIAL | NEEDS_REVIEW`

## Completed
<Concise summary of delivered work.>

## Files changed
| Path | Change | Owner |
|---|---|---|
| <path> | <created/modified/deleted> | <owner> |

## Contract/schema/state changes
<Explicitly list or state `None`. Include compatibility impact.>

## Verification performed
| Command/test | Actual result | Evidence/notes |
|---|---|---|
| <command> | <PASS/FAIL/SKIP> | <details> |

## Not verified
<Tests, scans, migration checks, or environments not run, with reason.>

## Open issues and risks
| Item | Severity | Impact | Proposed owner/action |
|---|---|---|---|

## Assumptions and decisions needed
<Mark each as confirmed, assumed, or open. Never hide a decision.>

## Next action
<One concrete next action and suggested owner.>
