# ADR-<number>: <Decision title>

> Template for architecture decision records. Copy this file to
> `docs/adr/ADR-<number>-<slug>.md` (for example
> `docs/adr/ADR-001-source-of-truth.md`) and replace every `<placeholder>`.
> Do not edit an accepted ADR to change its decision: record a new ADR that
> supersedes it instead. An ADR must be accepted before implementation of
> behaviour that depends on it.

- **Status:** `PROPOSED | ACCEPTED | REJECTED | SUPERSEDED`
- **Date:** <YYYY-MM-DD>
- **Owner:** <role/person accountable for this decision — e.g. `01-domain-system-architect`>
- **Decision owner:** <role/person who approves the decision>
- **Related task:** <sprint-plan task ID, e.g. `1.6-01`>
- **Specification references:** <v2.14 sections, e.g. `§3.4.3`, `§20`>
- **Supersedes:** <ADR ID or `None`>
- **Superseded by:** <ADR ID or `None`>

## Context

<Problem, forces, constraints, and why a decision is needed now. Describe
the actual current state, citing the specification and code inspected.
Separate facts from assumptions; mark every assumption explicitly.>

## Decision drivers

- <Driver that the decision must satisfy, with its source.>

## Options

### Option 1 — <name>

- Advantages:
- Disadvantages / risks:
- Consequences for modules, data, operations and delivery:

### Option 2 — <name>

- Advantages:
- Disadvantages / risks:
- Consequences for modules, data, operations and delivery:

## Decision

<Chosen option and rationale. State what was decided, what was rejected,
and the conditions under which the decision would be revisited.>

## Consequences

### Positive

- <Item>

### Negative / trade-offs

- <Item>

### Neutral / follow-up

- <Item>

## Constraints

<Binding constraints this decision must respect and that it imposes on
follow-up work: module ownership and dependency rules, business invariants,
release boundaries (MVP / Release 1 / Advanced), data ownership, security
and privacy limits, and any "must not" rules. Link the governing
specification section or coding rule for each constraint.>

## Invariant and compatibility impact

<Explicitly state whether business invariants, state machines, APIs,
events, schemas, migrations, idempotency, or delivery semantics change.
If nothing changes, say so explicitly.>

## Migration

<Steps to move from the current state to the decided state: data/schema
changes (expand/contract), rollout order, backward compatibility, and
observability added during the transition. If no migration is needed,
say so explicitly.>

## Rollback

<How to undo or safely reverse this decision: rollback / forward-fix
strategy, what state must be preserved, and what must not be rolled back
(e.g. posted Ledger entries, accepted inventory transitions). If rollback
is not safe, state that and what the forward-fix path is instead.>

## Verification tests

<Tests and evidence required before this decision is considered
implemented: unit, integration (PostgreSQL Testcontainers where database
semantics matter), ArchUnit, Temporal replay, concurrency, payment
webhook/idempotency, or benchmark evidence, as applicable. Name the
invariant each test proves and the command used to run it. Never record a
test as passed without observed evidence.>

## Approval record

<Who approved, when, and under what authority. Never mark an ADR
`ACCEPTED` without a recorded approval.>
