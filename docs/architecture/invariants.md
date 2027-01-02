# Mandatory Invariants — §5.5 Numbering and Testable Restatements

> Status: DRAFT — numbering/testable restatement of spec §5.5

This is a numbering and testable-restatement transfer for sprint plan
block **1.7** (task **1.7-11**). It numbers the invariants of
[specification §5.5](../spec/v2_14.md) ("Обязательные инварианты") and
restates each one as a falsifiable claim with a verification method.
It adds no decisions, no new invariants, and no implementation
evidence: **no implementation or test for any INV below exists yet**
in this repository, and no test is claimed to pass. Verification
methods describe how each invariant *can* be checked when
implemented; they are not evidence that it holds today.

## Purpose

Give every §5.5 invariant a stable ID (`INV-01` … `INV-25`) and a
single testable formulation plus a concrete verification method, so
that later tasks (acceptance tests, invariant checks) can target
exactly one falsifiable claim per ID.

## Sources

- [Specification §5.5](../spec/v2_14.md) — "Обязательные инварианты"
  (lines 983–1009): Reserved Seating, General Admission,
  Booking/Hold, Idempotency, Payment, Ledger, Ticket, Validation,
  Booking CONFIRMED, Cancellation race, Event delivery. All 12
  paragraphs, in order, are covered below; no other source is used
  for the formulations. In particular, claims restated elsewhere
  (e.g. in [coding-rules.md](coding-rules.md) §2) are **not**
  imported: each formulation is strictly what §5.5 says.
- `docs/plan/sprints_v2_14.md` — block 1.7, task 1.7-11
  (dependency on block 1.6 satisfied).

## Numbering decision (pin decision, not a spec quote)

Composite §5.5 paragraphs are split into **atomic invariants**: one
falsifiable claim per ID, so each ID has exactly one verification
method. IDs `INV-01` … `INV-25` are assigned in §5.5 appearance
order and are stable — do not renumber. The split is a task
pinning decision for this document, not a quotation of the
specification.

Owning module is taken from §3 ownership in
[coding-rules.md](coding-rules.md) only: Inventory owns seat/GA
state and reservations; Booking owns order state; Payment owns
payment operations and the Ledger; Ticketing owns issued tickets
and usage state. INV-11–INV-13 state an idempotency rule per
scope, so the owner is the module exposing the operation whose
scope the key belongs to; INV-25 is owned by the consuming
module / Inbox owner that applies the event effect.

## Master table

| ID | §5.5 source | Testable formulation | Verification method | Owning module |
|---|---|---|---|---|
| INV-01 | §5.5 Inventory — Reserved Seating | Concurrent hold attempts for the same `(eventId, seatId)` result in at most one successful hold; at no time does the seat have two active owners. | Concurrency test on PostgreSQL Testcontainers: fire N parallel hold attempts for the same `(eventId, seatId)`; assert exactly one succeeds, all others are rejected, and an invariant-check query finds at most one active owner for the seat. | Inventory |
| INV-02 | §5.5 Inventory — General Admission (GA sum) | After every Inventory mutation, for each `(eventId, ticketTypeId)`: `AVAILABLE + HELD + ALLOCATED + SOLD + BLOCKED = TOTAL_CAPACITY`. | Testcontainers integration test: apply a sequence of hold, allocate, sell, block and release operations on one `(eventId, ticketTypeId)`; after each step run an invariant-check query asserting the counter sum equals `TOTAL_CAPACITY`. | Inventory |
| INV-03 | §5.5 Inventory — General Admission (counters non-negative) | After every Inventory mutation, every GA counter (`AVAILABLE`, `HELD`, `ALLOCATED`, `SOLD`, `BLOCKED`) is greater than or equal to zero. | Testcontainers integration test: attempt operations that would drive a counter negative (e.g. release more than held, allocate more than available); assert each is rejected and an invariant-check query finds no negative counter. | Inventory |
| INV-04 | §5.5 Inventory — General Admission (HELD includes expired) | A reservation whose TTL has expired but whose release has not been committed still counts in `HELD`. | Testcontainers integration test with controlled time: create a hold, advance time past its TTL without running any release; assert `HELD` still includes the reservation and `AVAILABLE` is unchanged. | Inventory |
| INV-05 | §5.5 Inventory — General Admission (TTL / release transaction) | TTL expiry alone changes no counter; only a committed release transaction changes counters for an expired hold. | Testcontainers integration test: advance time past TTL and assert counters are unchanged; then commit a release and assert `HELD` decreases and `AVAILABLE` increases by the released amount; assert a rolled-back release leaves counters unchanged. | Inventory |
| INV-06 | §5.5 Booking/Hold (reservationId saved before Inventory) | The first Inventory call for a reservation happens only after the `reservationId` has been durably saved in Booking. | Testcontainers integration test with an Inventory-call spy/recorder: make the Booking save fail and assert no Inventory call is recorded; on success assert the durable Booking record exists before the first recorded Inventory call. | Booking |
| INV-07 | §5.5 Booking/Hold (retries use same reservationId) | Every retry of the same hold attempt uses the originally saved `reservationId`; a retry never generates a new ID for that attempt. | Testcontainers integration test: force the first Inventory call to fail ambiguously (timeout/reset) and retry; assert all recorded calls carry the identical `reservationId` and no second ID is created. | Booking |
| INV-08 | §5.5 Booking/Hold (hold without confirmed Booking) | A hold present in Inventory with no confirmed Booking is detected and reported by reconciliation. | Testcontainers integration test: insert a hold with no corresponding confirmed Booking, run reconciliation, and assert the hold is flagged/reported as an orphan; assert a hold with a confirmed Booking is not flagged. | Booking |
| INV-09 | §5.5 Booking/Hold (orphan reservation) | Every orphan reservation has an expiry and a safe release path per Inventory policy. | Testcontainers integration test: create an orphan reservation, assert an expiry is present and that the policy release path releases it without overselling or corrupting counters (INV-02/INV-03 still hold). The policy details are not specified in §5.5 — see Unresolved. | Inventory |
| INV-10 | §5.5 Booking/Hold (no hold after release) | After a committed `release` for a `reservationId`, a new hold attempt with the same ID creates no hold and is rejected. | Testcontainers integration test: hold, then release, then attempt a hold with the same `reservationId`; assert rejection and an invariant-check query finding no active hold for that ID. | Inventory |
| INV-11 | §5.5 Idempotency (one operation per key + hash) | Within a scope, repeated submissions with the same idempotency key and the same request hash create at most one business operation. | Testcontainers integration test: submit the same key + hash repeatedly (sequentially and in parallel); assert exactly one operation is executed and recorded and the repeats return the original result. | Scope owner |
| INV-12 | §5.5 Idempotency (different hash is a conflict) | Within a scope, a submission with the same key but a different request hash is rejected as a conflict and creates no operation. | Testcontainers integration test: submit key K with hash H1 (succeeds), then key K with hash H2; assert a conflict response, no second operation, and the original operation unchanged. | Scope owner |
| INV-13 | §5.5 Idempotency (repeat creates no new operation ID) | A repeat with the same key and request hash returns the original operation's ID and result and creates no new operation ID. | Testcontainers integration test: submit key + hash twice; assert both responses carry the same operation ID and result and that exactly one operation record exists. | Scope owner |
| INV-14 | §5.5 Payment (refund cap) | Cumulative successful refunds for a capture never exceed the successful capture amount minus prior successful refunds; a request that would exceed the cap is rejected with no refund effect. | Testcontainers integration test: capture an amount, refund partially, then attempt a refund exceeding the remainder; assert rejection, no additional refund recorded, and the cumulative successful refunds stay within the cap. | Payment |
| INV-15 | §5.5 Payment (late authorize ends in VOID) | A successful authorize arriving after the hold was cancelled or expired ends in `VOID` and does not recreate the hold. | Testcontainers integration test: cancel/expire a hold, then deliver a successful authorize; assert the authorization ends in `VOID`, no capture is posted, and no hold is recreated. | Payment |
| INV-16 | §5.5 Payment (unknown capture keeps ALLOCATED) | While a capture outcome is unknown, the resource stays in `ALLOCATED` and is not released or marked `SOLD`. | Testcontainers integration test: send a capture whose response is lost (timeout/reset); assert the resource remains `ALLOCATED` and no release or sale transition occurs. | Inventory |
| INV-17 | §5.5 Ledger (Debit equals Credit) | For every posted transaction and each currency, the sum of Debit entries equals the sum of Credit entries. | Invariant-check query over posted Ledger state (Testcontainers): post transactions including multi-currency ones, then assert `SUM(debit) = SUM(credit)` per transaction and currency; a posting that would unbalance is rejected. | Payment |
| INV-18 | §5.5 Ledger (append-only) | Posted Ledger records are never mutated and never deleted; corrections occur only as new compensating entries. | Testcontainers integration test: attempt UPDATE and DELETE on posted entries and assert both are rejected (application guard and/or database rights); then post a correction as a new transaction and assert the original entries are byte-for-byte unchanged. | Payment |
| INV-19 | §5.5 Ticket (at most one active ticket per unit/seat) | One `booking_item_unit` and one reserved seat each produce at most one active ticket at any time. | Testcontainers integration test: attempt duplicate issuance for the same unit/seat (sequentially and in parallel); assert exactly one active ticket exists and duplicates are rejected. | Ticketing |
| INV-20 | §5.5 Ticket (GA quantity N yields N units) | An accepted GA Booking of quantity N yields exactly N independent units — none merged, dropped, or duplicated. | Testcontainers integration test: accept GA Bookings of quantity N (including N = 1 and a larger N); assert exactly N independent units are created for each Booking. | Booking |
| INV-21 | §5.5 Ticket (N tickets after confirmed sale) | After a confirmed sale of N units, exactly N tickets are issued, one per unit. | Testcontainers integration test: complete a confirmed sale for N units; assert exactly N tickets exist, each bound to a distinct unit, with no missing or extra ticket. | Ticketing |
| INV-22 | §5.5 Validation (ISSUED → USED at most once) | A ticket transitions `ISSUED → USED` at most once, including under parallel scans. | Concurrency test on PostgreSQL Testcontainers: fire parallel validation scans for the same `ISSUED` ticket; assert exactly one scan succeeds and all others are rejected as already used, with exactly one `ISSUED → USED` transition recorded. | Ticketing |
| INV-23 | §5.5 Booking CONFIRMED (all preconditions) | A Booking becomes `CONFIRMED` only after all three hold: confirmed capture, Inventory `SOLD`, and successful issuance of every order unit. | Testcontainers integration test: for each missing precondition in turn (no confirmed capture, no `SOLD`, one unit unissued) assert the Booking is not `CONFIRMED`; then satisfy all three and assert it becomes `CONFIRMED`. | Booking |
| INV-24 | §5.5 Cancellation race (sent/unknown capture) | When a capture was sent and its outcome is unknown, the resource is not released until a trustworthy result and the prescribed compensation have been applied. | Testcontainers integration test: send a capture, lose the response, and attempt cancellation/release; assert the resource is not released while the outcome is unknown, and that release occurs only after a trustworthy result plus the prescribed compensation. | Inventory |
| INV-25 | §5.5 Event delivery (repeated delivery, no repeated effect) | Repeated delivery of the same event causes no repeated business effect: the effect is applied at most once. | Testcontainers integration test: deliver the same event multiple times (including in parallel) to the consuming Inbox; assert the business effect (state change / side effect) occurs exactly once and duplicates are absorbed. | Consuming module / Inbox owner |

## Unresolved / deferred

- **INV-09 — Inventory policy for orphan reservations.** §5.5 only
  says an orphan reservation has an expiry and a safe release
  "по Inventory policy". The policy itself — expiry duration,
  who/what triggers the release, and the exact release procedure —
  is not specified in §5.5 and is not invented here.
- §5.5 does not specify: the scope definition for idempotency
  keys (INV-11–INV-13); retry bounds; reconciliation detection
  timing or frequency (INV-08); what counts as a "trustworthy
  result" or what the "prescribed compensation" is (INV-24);
  terminal states or conflict response codes for the cases above.
  None of these is decided in this document.
- Related register entries in
  [`docs/architecture/risks.md`](risks.md) are **not decided**
  here: OPEN — R-01 (overselling, INV-01/INV-02), OPEN — R-02
  (unknown capture / late authorize, INV-15/INV-16/INV-24),
  OPEN — R-03 (duplicate capture effect, INV-11–INV-13/INV-25),
  OPEN — R-04 (duplicate active ticket / double use,
  INV-19/INV-22), OPEN — R-05 (Ledger imbalance/mutation,
  INV-17/INV-18), and OPEN — OQ-11, OPEN — OQ-12, OPEN — OQ-13
  (Booking race / terminal-state questions relevant to
  INV-23/INV-24). No new OQ/R entries are created by this file.

## Verification

Verification of this document (numbering transfer only; no
implementation or invariant test exists yet) was run in the
worktree on branch `wt/1.7-11`:

- `python tools/check_markdown_links.py` — observed output:
  `OK: all relative Markdown links resolve` (exit 0).
- Mechanical self-check (scratch script, not committed): parsed
  the master table from `docs/architecture/invariants.md` and
  asserted exactly 25 rows, IDs `INV-01` … `INV-25` in order,
  five non-empty cells per row with substantive formulation and
  verification text, and coverage of all §5.5 paragraph topics
  (Reserved Seating, GA sum, counters/TTL, reservationId,
  Idempotency, Payment, Ledger, Ticket, Validation, Booking
  CONFIRMED, Cancellation race, Event delivery). Observed
  output: `rows=25` /
  `ALL CHECKS PASSED: 25 rows INV-01..INV-25 in order, all cells
  non-empty, all 13 topics covered` (exit 0).
- `git status --short` — observed output: only
  `?? docs/architecture/invariants.md` (one new file, no other
  changes).

No invariant implementation or test was run, because none exists
yet; the verification methods above are specifications for future
tests, not evidence that any invariant currently holds.
