# Temporal Workflow Task

## Metadata
- **Task ID:** `WF-<number>`
- **Workflow:** <name>
- **Primary owner:** `03-workflow-engineer`
- **Owning business module:** <module>
- **Specification/ADR references:** <references>

## 1. Business purpose
<What long-running business process is being orchestrated?>

## 2. Workflow contract
- **Workflow ID strategy:** <stable ID>
- **Input:** <versioned input contract>
- **Signals/Updates:** <name, payload, ordering/deduplication>
- **Queries:** <read-only state, if any>
- **Terminal outcomes:** <list>

## 3. Activities and side effects
| Activity | Owning module/service | Stable operation ID | Timeout | Retry policy | Idempotency contract |
|---|---|---|---|---|---|
| <activity> | <owner> | <ID> | <timeout> | <policy> | <contract> |

## 4. Determinism and persistence
- Workflow code performs no direct DB/network/filesystem side effects.
- Activities call the owning module through its application contract.
- Business state remains in the owning module; Temporal history is execution history.
- Workflow start/signals use the approved durable dispatcher/outbox path.

## 5. Failure and compensation matrix
| Failure point | Outcome classification | Safe retry/query | Compensation | Resource state |
|---|---|---|---|---|
| <point> | `RETRYABLE / NON_RETRYABLE / UNKNOWN` | <action> | <action> | <state> |

Explicitly cover unknown capture, late authorize, cancellation race, duplicate/out-of-order signals, Worker crash after Activity, and Ticketing outage when relevant.

## 6. Versioning and replay
- Workflow changes affecting persisted histories:
- Version markers/compatibility approach:
- Histories used for replay testing:
- Deprecation/removal plan:

## 7. Tests
- [ ] Happy path
- [ ] Retryable and non-retryable failures
- [ ] Unknown external outcome
- [ ] Duplicate signal/command
- [ ] Timer/deadline behavior
- [ ] Cancellation/compensation race
- [ ] Worker crash and recovery
- [ ] Replay/version compatibility

## 8. Acceptance criteria
<Observable end states and invariants.>
