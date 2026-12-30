# Feature Task

## Metadata
- **Task ID:** `TASK-<number>`
- **Title:** <short verb-led title>
- **Status:** `PROPOSED | ANALYSIS | DESIGN_APPROVED | IMPLEMENTING | TESTING | REVIEW | ACCEPTED | BLOCKED`
- **Primary owner:** <one agent>
- **Supporting agents:** <list or none>
- **Target release:** `MVP | RELEASE_1 | ADVANCED`
- **Specification references:** <section numbers and/or file links>
- **ADR references:** <IDs or `None`>

## 1. Goal and user/business value
<What capability or outcome must exist? Avoid prescribing implementation unless already decided.>

## 2. Current behavior and context
<Relevant code paths, module ownership, existing contracts, known limitations.>

## 3. Scope
### In scope
- <item>

### Out of scope
- <item>

## 4. Design and contracts
- **Owning bounded context:** <module>
- **Public application contract/API:** <commands, queries, DTOs>
- **State changes:** <allowed transitions>
- **Events/Outbox/Inbox:** <if applicable>
- **Idempotency:** <scope, key, request hash, operation IDs>
- **Timeout/unknown outcomes:** <required behavior>
- **Transaction boundary:** <owning module and local transaction>
- **Security/authorization:** <resource ownership, roles/scopes>

## 5. Business invariants
- <invariant that must remain true>

## 6. Files and ownership
### Allowed files/directories
- <path> — <owner>

### Forbidden changes
- <path/contract/behavior that must not change>

## 7. Implementation plan
1. <step>
2. <step>

## 8. Validation plan
- [ ] Unit tests
- [ ] PostgreSQL Testcontainers tests, if data semantics are involved
- [ ] Module/contract tests
- [ ] Temporal tests, if workflow behavior is involved
- [ ] Concurrency/failure tests, if relevant
- [ ] E2E tests, if the vertical slice is integrated
- [ ] Architecture/dependency checks
- [ ] Documentation update

**Exact commands / environment:** <fill in after inspecting repository>

## 9. Acceptance criteria
- [ ] <observable criterion>
- [ ] <invariant-focused criterion>
- [ ] <error/retry/recovery criterion>

## 10. Risks and open questions
| Item | Type (`RISK` / `ASSUMPTION` / `OPEN`) | Owner | Resolution |
|---|---|---|---|
| <item> | <type> | <owner> | <resolution or pending> |

## 11. Definition of Done
<Conditions specific to this feature, in addition to root AGENTS.md.>

## 12. Handoff target
<Next agent/role and expected deliverables.>
