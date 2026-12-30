# Security Review Task

## Metadata
- **Task ID:** `SEC-<number>`
- **Feature/system:** <name>
- **Security owner:** `08-security-engineer`
- **Specification/ADR references:** <references>

## 1. Scope and assets
- User identities/roles/scopes:
- Protected resources:
- Payment/financial data:
- Secrets/keys:
- External entry points/webhooks:
- Internal service/runtime boundaries:
- AI tools/retrieved content, if applicable:

## 2. Trust boundaries and data flows
<Describe the actors, components, data, and trust transitions.>

## 3. Threat scenarios
| Threat | Preconditions/attack path | Impact | Existing control | Finding/severity | Mitigation |
|---|---|---|---|---|---|
| <threat> | <path> | <impact> | <control> | <finding> | <mitigation> |

## 4. Required checks
- [ ] Authentication and JWT validation (`iss`, `aud`, `exp`, `nbf`, `kid`, allowed algorithms)
- [ ] Resource-level authorization and ownership checks
- [ ] Least privilege for service identities
- [ ] Webhook signature, timestamp/replay window, merchant binding and durable Inbox
- [ ] Idempotent webhook processing and audit
- [ ] No secrets/payment data in logs or AI context
- [ ] Rate limits, payload/time limits and abuse controls
- [ ] AI tool allowlist, argument validation, trusted identity, policy checks and prompt-injection handling (if applicable)
- [ ] Dependency/secret scanning evidence

## 5. Findings and remediation
<Each finding must include severity, evidence, affected code/config, remediation, and retest criteria.>

## 6. Conclusion
`APPROVED | APPROVED_WITH_RISKS | CHANGES_REQUIRED | BLOCKED`

<Residual risks and project-owner decisions required.>
