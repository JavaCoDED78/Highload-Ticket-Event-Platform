# Runbook: <incident / alert name>

> Template for operational runbooks. Copy this file to
> `docs/runbooks/<slug>.md` and replace every `<placeholder>` with values
> verified against the current implementation. Every alert must link to
> its runbook and state the business risk (see specification §10:
> "Алерты должны включать runbook-ссылку и объяснение бизнес-риска").
> Do not invent commands, metric names, thresholds, or recovery steps:
> if a value is not yet implemented, mark it `TBD — <owning task>` and
> leave an owner on it.

- **Owner:** <role/person accountable for this runbook — e.g. `07-platform-devops-engineer`>
- **Service / module:** <API / Worker / module name>
- **Alert:** <alert name>
- **Severity:** <SEV1 | SEV2 | SEV3>
- **Last verified:** <YYYY-MM-DD — date the steps were exercised; `never` if untested>
- **Related:** <ADR IDs, specification sections, dashboards>

## Symptom

<What an operator or user observes: user-visible behaviour, error
messages, or system behaviour that indicates this incident. Distinguish
the symptom from the cause.>

## Alert

- **Name:** <alert name>
- **Condition:** <metric / log condition, threshold, and duration>
- **Detection signals:** <metrics, logs, traces, or health checks that
  confirm the alert is real and not a monitoring artefact>
- **Safe automated behaviour:** <what the system does automatically
  (retry, backoff, circuit breaking, queueing) and what it must never do
  automatically — e.g. release inventory while a payment outcome is
  unknown, or create a second capture>

## Business risk

<What this incident costs if not handled: overselling, duplicate charges,
lost bookings, unissued tickets, or other user/money impact. State the
invariant at risk and whether customer funds or inventory are affected.
If there is no direct business impact, say so explicitly.>

## Diagnosis

<Ordered checks that confirm the cause before any action. For each check
give the exact command, query, dashboard, or log search and the expected
healthy vs. incident output. Mark checks that are read-only. Stop and
escalate if a check shows a state this runbook does not cover.>

1. <Check 1 — read-only>
2. <Check 2 — read-only>

## Actions

<Ordered, reversible steps. For each step: the exact command or action,
the precondition, and how to verify it worked. Prefer actions through
owning module APIs over direct data manipulation; never mutate another
module's tables or posted Ledger history.>

1. <Action 1 — precondition, command, verification>
2. <Action 2 — precondition, command, verification>

## Recovery verification

<How to confirm the incident is resolved, not merely quiet: the metric,
log, or state that must return to normal, for how long it must stay
normal, and which invariant must be re-checked (e.g. no overselling, no
duplicate capture, balanced Ledger).>

## Escalation

- **When to escalate:** <conditions — e.g. diagnosis inconclusive,
  customer funds or inventory invariant at risk, action did not recover
  the system within <time>>
- **Escalate to:** <role/person, in order>
- **Handover:** <what to record: timeline, checks run, actions taken,
  current state, open questions>

## Related runbooks

- <Link to related runbooks, or `None`>
