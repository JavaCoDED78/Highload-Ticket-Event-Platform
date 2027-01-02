# Mandatory Concurrent Scenarios — Sprint and Test-Class Matrix (§11.2)

> Status: **DRAFT — planning matrix, no implementation evidence**

This is a planning matrix for sprint plan block **1.7**
(task **1.7-12**). It maps each of the 34 mandatory concurrent
scenarios of [specification §11.2](../spec/v2_14.md)
("Обязательные конкурентные сценарии", lines 1550–1585) to the
sprint and planned test class under which it is first covered in
`docs/plan/sprints_v2_14.md`. It adds no decisions, no new
scenarios, and no implementation evidence: **no test class named
below exists yet in this repository, and no test is claimed to
exist or pass.** The planned test-class names are pin decisions
for future implementation only.

## Purpose

Give every §11.2 scenario a stable row (`#` 1–34, in §11.2 order)
with one primary sprint-plan task, its sprint, the planned test
class, and every other plan task that also covers the scenario,
so that later tasks can implement and verify exactly one
primary coverage point per scenario without duplicating or
dropping any scenario.

## Sources

- [Specification §11.2](../spec/v2_14.md) — "Обязательные
  конкурентные сценарии" (lines 1550–1585): exactly 34 numbered
  scenarios, in order. This is the only source for the scenario
  wording and asserted outcomes in the table; wording is
  transferred in §11.2 order, without adding, dropping,
  renumbering, or paraphrasing away any asserted outcome.
- `docs/plan/sprints_v2_14.md` — sprint/block structure and the
  `(сц. N)` references inside plan tasks (legend at plan line 13:
  "сц. N — обязательный конкурентный сценарий из раздела 11.2
  ТЗ"). The primary task, sprint, and "also covered by" columns
  are derived only from those references.
- Sprint plan block 1.7, task 1.7-12 (dependency on block 1.6
  satisfied).

## Mapping rules (pin decisions, not spec quotes)

The following are **pin decisions** for this matrix, pinned by
the task assignment. They are not quotations of the
specification and do not change §11.2 or the sprint plan.

1. **Primary task / Sprint.** The primary plan task is the
   **earliest** plan task (in plan file order) whose text
   contains `(сц. N)` for that scenario. The Sprint column is
   the sprint heading under which that task belongs (e.g.
   `3.8-02` → Sprint 3; `5.6-08` → Sprint 5a; `9.7-01` →
   Sprint 9). Every scenario 1–34 has at least one such
   reference in the plan.
2. **Also covered by.** Every **other** plan task referencing
   `(сц. N)`, comma-separated in plan file order; `—` if none.
   End-to-end re-runs such as `6.7-*` / `7.6-*` belong here,
   never as the primary task.
3. **Release.** `Release 1` for scenarios **10, 12, and 18
   only** — their primary tasks are `9.7-01`, `9.7-02`, and
   `9.7-03` in Sprint 9, and scenario 18 itself states
   "на Release 1". All other 31 scenarios are `MVP`. No other
   scenario is marked Release 1.
4. **Planned test class.** `Scenario<NN>Test` with a zero-padded
   two-digit number (`Scenario01Test` … `Scenario34Test`).
   These are **planned names only**: no such class is
   implemented in this repository, and no test is claimed to
   exist or pass.
5. No sprint, task, test class, or release is invented beyond
   rules 1–4. No Open Question (`OQ-<nn>`) is decided here.

## Matrix

| # | Scenario (§11.2) | Release | Sprint | Primary plan task | Planned test class | Also covered by |
|---|---|---|---|---|---|---|
| 1 | Two users reserve the same seat at the same time — only one reservation succeeds. | MVP | Sprint 3 | 3.8-02 | `Scenario01Test` | — |
| 2 | N users simultaneously try to buy M General Admission tickets — no more than M are sold. | MVP | Sprint 3 | 3.8-03 | `Scenario02Test` | — |
| 3 | One user repeats a reserve request — no second reservation is created. | MVP | Sprint 3 | 3.8-04 | `Scenario03Test` | — |
| 4 | Hold expiry simultaneously with `HELD → ALLOCATED` transition — exactly one admissible transition wins. | MVP | Sprint 3 | 3.8-05 | `Scenario04Test` | — |
| 5 | One webhook delivered multiple times — one payment business operation. | MVP | Sprint 5a | 5.6-08 | `Scenario05Test` | — |
| 6 | Webhook arrives out of order — Payment status does not regress. | MVP | Sprint 5a | 5.6-09 | `Scenario06Test` | — |
| 7 | Capture timeout, but the provider actually charged money — the seat is not released until reconciliation. | MVP | Sprint 5b | 5.13-08 | `Scenario07Test` | — |
| 8 | Capture confirmed, Ticketing unavailable — the ticket is issued after recovery without a second charge. | MVP | Sprint 6 | 6.3-02 | `Scenario08Test` | — |
| 9 | Temporal Worker crashes after a successful Activity — a retry does not duplicate the effect. | MVP | Sprint 6 | 6.7-04 | `Scenario09Test` | — |
| 10 | Kafka consumer receives the same event multiple times — one business effect. | Release 1 | Sprint 9 | 9.7-01 | `Scenario10Test` | — |
| 11 | One QR is scanned simultaneously on several devices — at most one `ACCEPTED`. | MVP | Sprint 6 | 6.4-07 | `Scenario11Test` | — |
| 12 | Debezium is stopped, then restored — Outbox events are published after recovery without skipping confirmed records in the checked scenario. | Release 1 | Sprint 9 | 9.7-02 | `Scenario12Test` | — |
| 13 | Authorize confirmed after hold expiry — `VOID` is performed and another user's reservation is not affected. | MVP | Sprint 5b | 5.13-06 | `Scenario13Test` | 6.7-05 |
| 14 | Refund simultaneously with ticket scan — exactly one transition from `ISSUED` wins. | MVP | Sprint 7 | 7.6-01 | `Scenario14Test` | — |
| 15 | After a refund, the seat is sold again and a new ticket is issued. | MVP | Sprint 7 | 7.6-02 | `Scenario15Test` | — |
| 16 | Re-publication of an event does not duplicate inventory. | MVP | Sprint 3 | 3.4-03 | `Scenario16Test` | 3.8-06 |
| 17 | Event cancellation is interrupted and resumed — each payment is compensated exactly once. | MVP | Sprint 8 | 8.2-11 | `Scenario17Test` | — |
| 18 | Kafka stopped during payment — on Release 1 the purchase reaches a terminal state and the Outbox accumulates. | Release 1 | Sprint 9 | 9.7-03 | `Scenario18Test` | — |
| 19 | Process crashes after Booking commit but before Workflow start — Command Dispatcher restores the launch from `workflow_command_outbox`. | MVP | Sprint 4b | 4.10-11 | `Scenario19Test` | 6.7-06 |
| 20 | Process crashes after a successful Inventory hold but before Booking is fixed — a retry with the same `reservationId` restores the result without a second hold. | MVP | Sprint 5b | 5.11-09 | `Scenario20Test` | 6.7-06 |
| 21 | Two identical `Idempotency-Key`s arrive in parallel — one operation and the same result. | MVP | Sprint 4b | 4.9-04 | `Scenario21Test` | 6.7-07 |
| 22 | One `Idempotency-Key` used with a different request hash — conflict, no new effect. | MVP | Sprint 4b | 4.9-05 | `Scenario22Test` | 6.7-07 |
| 23 | User returns from the 3-D Secure success page, but the PSP webhook/status has not yet confirmed payment — Booking does not become `CONFIRMED`. | MVP | Sprint 7 | 7.5-06 | `Scenario23Test` | — |
| 24 | 3-D Secure completes after hold expiry — authorize is voided and the resource is not captured. | MVP | Sprint 7 | 7.5-09 | `Scenario24Test` | — |
| 25 | Cancel arrives simultaneously with `CAPTURE` — the Workflow does not release `ALLOCATED` until a trustworthy result. | MVP | Sprint 7 | 7.3-04 | `Scenario25Test` | — |
| 26 | Refund and ticket validation compete — a `USED` ticket is not automatically refunded. | MVP | Sprint 7 | 7.6-03 | `Scenario26Test` | — |
| 27 | GA quantity N — exactly N booking item units and N unique tickets are created. | MVP | Sprint 6 | 6.2-06 | `Scenario27Test` | 6.7-08 |
| 28 | Two workers/operators take the same reconciliation case simultaneously — the action is performed exactly once. | MVP | Sprint 8 | 8.3-04 | `Scenario28Test` | — |
| 29 | Re-running the cancel-event workflow creates no repeated refunds. | MVP | Sprint 8 | 8.2-12 | `Scenario29Test` | — |
| 30 | Process crashes after committing intent `pay`/`cancel` but before sending a Signal — the Dispatcher delivers the command. | MVP | Sprint 6 | 6.7-09 | `Scenario30Test` | 7.2-08 |
| 31 | `release` executes before a late `hold` with the same `reservationId` — no reservation is created. | MVP | Sprint 3 | 3.6-08 | `Scenario31Test` | 3.8-07 |
| 32 | Relay crashes after passing the Payment result to Booking — redelivery gives one effect. | MVP | Sprint 5b | 5.9-06 | `Scenario32Test` | 6.7-10 |
| 33 | `cancel` competes with the transition to `CONFIRMED` — exactly one Workflow executes the cancellation. | MVP | Sprint 7 | 7.3-08 | `Scenario33Test` | — |
| 34 | Hold expired, sweeper delayed — Booking moves to `EXPIRED` only after a confirmed release. | MVP | Sprint 5b | 5.11-11 | `Scenario34Test` | 6.7-11 |

## Verification

Verification of this document (planning-matrix transfer only;
no implementation or scenario test exists yet) was run in the
worktree on branch `wt/1.7-12`:

- Row count / Release 1 check (scratch script, not committed):
  parsed the matrix table and asserted exactly 34 data rows,
  `#` running 1–34 in order, seven non-empty cells per row,
  planned test classes `Scenario01Test` … `Scenario34Test`,
  and `Release 1` exactly 3 times, on rows 10, 12, and 18
  only. Observed output: `rows=34`, `release1=[10, 12, 18]`,
  `ALL CHECKS PASSED` (exit 0).
- Primary-task check against `docs/plan/sprints_v2_14.md`
  (scratch script, not committed): re-derived, for every
  scenario 1–34, the earliest `(сц. N)` plan task and its
  sprint heading, and the remaining `(сц. N)` tasks, and
  compared them with the table. Sampled greps additionally
  confirmed the earliest reference for scenarios 10 (`9.7-01`),
  12 (`9.7-02`), 18 (`9.7-03`), 19 (primary `4.10-11`, with
  E2E re-run `6.7-06` in "also covered by"), and 34 (primary
  `5.11-11`, with E2E re-run `6.7-11` in "also covered by").
  Observed output: `ALL 34 PRIMARY/ALSO/Sprint MATCHES`
  (exit 0).
- `python3 tools/check_markdown_links.py` — exit 0 (all
  relative Markdown links resolve).
- `git status --short` — observed output: only
  `?? docs/architecture/scenario-matrix.md` (one new file, no
  other changes) before commit.

No scenario implementation or test was run, because none
exists yet; the planned test classes above are names for
future implementation, not evidence that any scenario
currently holds.
