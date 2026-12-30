---
name: Task / Issue
about: Bug, feature request, or work item for the Highload Ticket & Event Platform
title: ""
labels: ""
assignees: ""
---

## Summary

<!-- One or two sentences: what is wrong or what should be built. -->

## Type

- [ ] Bug
- [ ] Feature
- [ ] Refactor
- [ ] Docs
- [ ] Kanban / agent-kit
- [ ] Security

## Plan reference

- Sprint block / task ID (from `docs/plan/sprints_v2_14.md`): <!-- e.g. 1.1-02 -->
- Specification / ADR section: <!-- e.g. Technical Specification v2.14 §X, ADR-0001 -->
- Bounded context / module: <!-- catalog | inventory | booking | payment | ticketing | operations | libs | apps -->

## Invariants affected

<!-- List any critical invariants this touches (overselling, idempotency,
     inventory lifecycle, capture unknown-outcome, ledger balance,
     single ticket use, ...). Write "none" if truly none. -->

## Reproduction / Evidence

<!-- For bugs: steps to reproduce, observed vs expected behavior, logs,
     failing test output. For features: current behavior and why it is
     insufficient. -->

## Acceptance criteria

- [ ] <!-- Verifiable outcome 1 -->
- [ ] <!-- Verifiable outcome 2 -->
- [ ] Relevant tests run and pass (unit / Testcontainers integration / ArchUnit as applicable)
- [ ] Documentation updated in the same change (OpenAPI, event contract, state diagram, runbook, ADR)

## Kanban

- Parent card: <!-- Kanban id, if any -->
- Child assignment / assignee: <!-- profile name, if assigned -->
- Dependencies: <!-- cards or plan items that must complete first -->

## Risks / Notes

<!-- Assumptions, open questions, risks, decisions requiring project-owner
     approval. Do not silently resolve spec/ADR/code conflicts — report them. -->
