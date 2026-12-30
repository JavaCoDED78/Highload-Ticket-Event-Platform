---
name: Pull Request
about: Change for the Highload Ticket & Event Platform (PR-only delivery)
---

## Summary

<!-- What changed and why. One or two sentences. Link the issue if any. -->

## Linked work

- Issue: <!-- #number or "none" -->
- Sprint block / task ID (from `docs/plan/sprints_v2_14.md`): <!-- e.g. 1.1-02 -->
- Kanban card: <!-- id, e.g. t_xxxxxxxx -->
- ADR / specification section: <!-- e.g. ADR-0001, Technical Specification v2.14 §X -->

## Type of change

- [ ] Bug fix
- [ ] Feature
- [ ] Refactor
- [ ] Docs
- [ ] Kanban / agent-kit
- [ ] Security
- [ ] Build / CI

## Invariants

<!-- State explicitly whether any critical invariant is affected
     (overselling, idempotency, inventory lifecycle, unknown capture
     outcome, ledger balance, single ticket use, ...).
     Write "none affected" if truly none. Never weaken a test or an
     invariant to make the build pass. -->

## Changes

<!-- Files created / modified / deleted, grouped by bounded context.
     One accountable owner per file set; no cross-module persistence
     access, no cyclic dependencies. -->

## Contracts / schema / state changes

<!-- Public API, event contracts, state machines, Flyway migrations
     (expand/contract), dependency changes. Write "none" if none. -->

## Tests

<!-- Commands executed and observed results. Do not claim tests,
     migrations, scans, or benchmarks passed unless they ran. -->

- [ ] Unit tests
- [ ] Testcontainers integration tests (PostgreSQL)
- [ ] ArchUnit boundary checks
- [ ] Other: <!-- Temporal replay / webhook signature / k6 / ... -->

Tests not run (and why): <!-- or "none" -->

## Documentation

- [ ] OpenAPI / event contracts updated
- [ ] State diagrams / runbooks updated
- [ ] ADR added or updated (for architectural decisions)
- [ ] No documentation change needed

## Risks / assumptions / open questions

<!-- Known issues, risks, assumptions, and decisions requiring
     project-owner approval. Report spec/ADR/code conflicts instead
     of silently resolving them. -->

## Definition of Done checklist

- [ ] Change matches the task and approved architecture; scope respected
- [ ] Contracts and migrations are consistent
- [ ] Critical invariants covered by tests
- [ ] Required CI checks pass (affected-module build/tests, ArchUnit,
      Testcontainers, schema validation, secret/dependency scanning)
- [ ] Remaining risks are explicit
