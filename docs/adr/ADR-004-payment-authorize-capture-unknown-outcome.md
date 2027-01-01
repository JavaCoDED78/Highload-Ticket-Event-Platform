# ADR-004: Payment authorize/capture, 3-D Secure, and unknown operation outcome

- **Status:** `ACCEPTED`
- **Date:** 2027-01-01
- **Owner:** `01-domain-system-architect`
- **Decision owner:** project owner (line-by-line review, 🔍 gate, task 1.6-04)
- **Related task:** 1.6-04
- **Specification references:** [Specification §2.2](../spec/v2_14.md), [Specification §3.4.3](../spec/v2_14.md), [Specification §3.4.4](../spec/v2_14.md), [Specification §3.4.4.1](../spec/v2_14.md), [Specification §3.5.3](../spec/v2_14.md), [Specification §3.5.4](../spec/v2_14.md), [Specification §3.5.5](../spec/v2_14.md), [Specification §3.6.1](../spec/v2_14.md), [Specification §3.6.2](../spec/v2_14.md), [Specification §3.6.3](../spec/v2_14.md), [Specification §3.12](../spec/v2_14.md), [Specification §3.13](../spec/v2_14.md), [Specification §5.1](../spec/v2_14.md), [Specification §5.2](../spec/v2_14.md), [Specification §16](../spec/v2_14.md), [Coding rules §1–2](../architecture/coding-rules.md)
- **Supersedes:** None
- **Superseded by:** None

## Context

This ADR fixes, for the MVP, how the Payment module performs
`authorize` and `capture`, how 3-D Secure / SCA (`REQUIRES_ACTION`)
is handled, and what must happen for every operation outcome —
including an unknown outcome — so that downstream Payment and
Booking Workflow work (sprints 5.3–5.4, 5.6, 5.8, 5.13) does not
have to guess. It is the Stage 0 ADR listed for this decision in
[Specification §16](../spec/v2_14.md) (ADR-004: Payment
authorize/capture, 3-D Secure and unknown operation outcome).
It is written for sprint-plan block 1.6, task 1.6-04, which
depends on blocks 1.3, 1.4 and 1.5. It builds on
[ADR-001](ADR-001-source-of-truth.md) (source of truth, module
ownership, PostgreSQL schemas), [ADR-002](ADR-002-reserved-seating-ga.md)
(Reserved Seating and GA availability model) and
[ADR-003](ADR-003-modular-monolith-extraction.md) (Modular
Monolith, API/Worker runtime roles).

**Facts** (from the sources above):

- Inventory states are `AVAILABLE`, `HELD`, `ALLOCATED`, `SOLD`
  and `BLOCKED`; the main path is `AVAILABLE → HELD → ALLOCATED →
  SOLD` ([Specification §3.4.3](../spec/v2_14.md),
  [Specification §5.3](../spec/v2_14.md)). `HELD → AVAILABLE`
  happens on expiry or cancellation; `ALLOCATED → AVAILABLE` only
  after a definitively established capture failure or a successful
  `VOID` of the authorize; if capture succeeds, `SOLD` is fixed
  first and any return goes through `SOLD → AVAILABLE` after a
  successful refund, ticket annulment and open sales
  ([Specification §3.4.3](../spec/v2_14.md)).
- An expiry timestamp does not release inventory. Release is
  committed by a conditional Inventory transaction: only if the
  resource is still `HELD`, the `reservationId` matches and
  `hold_expires_at <= database_now()`. A release for an unknown
  `reservationId` creates a `CANCELLED` reservation, and a later
  `hold` with that ID is rejected with `RESERVATION_CANCELLED`
  ([Specification §3.4.4](../spec/v2_14.md)). The hold TTL
  defaults to 10 minutes with no extension in the MVP; the
  Inventory sweeper owns expiry
  ([Specification §3.4.4](../spec/v2_14.md),
  [Specification §3.13](../spec/v2_14.md)).
- The purchase sequence is: Booking `HELD` → `AUTHORIZE` →
  3-D Secure `REQUIRES_ACTION` if required → Inventory
  `HELD → ALLOCATED` on a trustworthy successful authorize →
  `CAPTURE` → `ALLOCATED → SOLD` → idempotent Ticketing issuance
  → Booking `CONFIRMED` only after `SOLD` and issuance of every
  order unit ([Specification §3.5.3](../spec/v2_14.md)). A
  temporary Ticketing failure never cancels a successful capture;
  issuance is retried ([Specification §3.5.3](../spec/v2_14.md)).
- Payment distinguishes `payment_attempts` (an attempt) from
  `payment_operations` (each external action: `AUTHORIZE`,
  `CAPTURE`, `VOID`, `REFUND`). Each operation has its own stable
  ID, idempotency key, request hash, status and provider
  reference; operation statuses include at least `CREATED`,
  `SENT`, `SUCCEEDED`, `FAILED`, `UNKNOWN` and
  `RECONCILIATION_REQUIRED`; `REQUIRES_ACTION` belongs to the
  authorize/payment flow
  ([Specification §3.6.1](../spec/v2_14.md)). The Payment flow
  states are `CREATED`, `AUTHORIZATION_PENDING`,
  `REQUIRES_ACTION`, `AUTHORIZED`, `CAPTURE_PENDING`, `CAPTURED`,
  `VOID_PENDING`, `VOIDED`, `REFUND_PENDING`, `REFUNDED`,
  `FAILED` and `UNKNOWN` / `RECONCILIATION_REQUIRED`
  ([Specification §5.2](../spec/v2_14.md)).
- A transport timeout/reset after an operation may have been sent
  means **unknown outcome, not failure**: retry uses the same
  operation ID or a status inquiry, and no new operation ID is
  created because of a transport timeout
  ([Coding rules §1–2](../architecture/coding-rules.md),
  [Specification §3.6.1](../spec/v2_14.md)). A `void` for an
  unknown authorize preserves intent and runs after a confirmed
  successful authorization; `getPaymentStatus` /
  `getOperationStatus` are the mandatory result path, independent
  of Kafka ([Specification §3.6.1](../spec/v2_14.md)).
- 3-D Secure: Payment stores the `REQUIRES_ACTION` state, action
  deadline and PSP challenge ID; the client receives only a safe
  URL/redirect metadata and a payment reference, never PSP
  secrets; the browser return URL is UX only; the trustworthy
  result comes only from a signed webhook or server-to-server
  inquiry; a repeated callback/challenge creates no new authorize;
  challenge time does not change the hold TTL; the action
  deadline is the earlier of the PSP challenge deadline and
  `hold_expires_at`
  ([Specification §3.6.2](../spec/v2_14.md)).
- Webhooks are accepted as raw bytes with signature headers; the
  body is not re-serialized before signature verification.
  Signature, timestamp/replay window and merchant account are
  checked, the event is durably saved to `provider_webhook_inbox`
  under a unique `provider_event_id`, and `2xx` is returned only
  after that durable save. Processing is asynchronous and
  idempotent; Payment and the Outbox event change in one local
  transaction; repeats and out-of-order webhooks must not
  regress status or create a second posting
  ([Specification §3.6.3](../spec/v2_14.md)).
- Operation deadlines: PSP call timeout 30 s, operation deadline
  (`authorize`, `capture`, `void`, `refund`) 35 s; unknown-result
  inquiry cadence 10 s, 30 s, 1, 2 and 5 minutes, then every
  15 minutes; `authorize` `UNKNOWN` alerts at 15 min and reaches
  the manual queue at 1 h (`HELD` released by TTL, `VOID` intent
  preserved); `capture` `UNKNOWN` alerts at 15 min and reaches
  the manual queue at 1 h (stays `ALLOCATED`); an unexecuted
  `VOID` alerts at 1 h and reaches the manual queue at 24 h
  ([Specification §3.13](../spec/v2_14.md)).
- Reconciliation is a Must Have on the MVP: workers inside the
  owner modules, a single `reconciliation_cases` model, actions
  only through the data owner's public API, never direct SQL on
  another module's tables; an open case never permits releasing
  `ALLOCATED` while a financial operation's outcome is unknown
  ([Specification §3.12](../spec/v2_14.md)).
- Risks `R-02` (release while capture outcome is unknown, or a
  late authorize recreating an expired hold), `R-03` (duplicate
  capture effect from a repeated request, webhook or out-of-order
  webhook) and `R-07` (PSP outage/slow response misclassified as
  failure; "not sent" is distinct from `UNKNOWN`) are open in the
  [Risks register](../architecture/risks.md); no Payment code
  exists yet. The real PSP choice is `OPEN — OQ-05` (owner
  `02-backend-engineer`), not decided here.

**Assumptions** (marked, not facts):

- **Assumption:** the PSP emulator (sprint 5.3) reproduces the
  vendor-neutral adapter behaviours this ADR requires — success,
  decline, `REQUIRES_ACTION` with challenge and deadline,
  timeout with actual success, timeout with actual failure,
  duplicate and out-of-order webhooks, and unavailability. Until
  the emulator exists, this ADR's claims are untested by
  construction.
- **Assumption:** the numeric deadlines and cadence in
  [Specification §3.13](../spec/v2_14.md) are configuration
  defaults to be reviewed against metrics, not measured
  production values.

## Decision drivers

- No overselling and no duplicate business effects under
  contention, retries, duplicate delivery and restarts
  ([Coding rules §1–2](../architecture/coding-rules.md)).
- Unknown outcome ≠ failure: a timeout, reset, crash or lost
  response after an operation may have been sent must never be
  treated as a definitive failure, and `ALLOCATED` must never be
  released on assumption ([Coding rules §1–2](../architecture/coding-rules.md),
  [Specification §3.13](../spec/v2_14.md)).
- PostgreSQL is the authoritative source for inventory and all
  transactional state; Temporal history, Kafka and analytics
  projections never replace it
  ([Specification §2.2](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)).
- `Booking.CONFIRMED` only after confirmed capture, Inventory
  `SOLD` and successful issuance for every order unit; a
  successful capture is never cancelled because of a temporary
  Ticketing error
  ([Specification §3.5.3](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)).
- Delivery is at-least-once plus idempotent processing; no
  end-to-end exactly-once claim. Same idempotency key + same
  request hash returns the original result; same key + different
  hash is a conflict ([Specification §3.6.1](../spec/v2_14.md),
  [Coding rules §1–2](../architecture/coding-rules.md)).
- The purchase critical path must not depend synchronously on
  AI, analytics, notifications, search projections or Kafka
  ([Specification §2.5](../spec/v2_14.md)).
- Release boundary: MVP is PostgreSQL, Temporal, Keycloak,
  Outbox/Inbox, PSP emulator, core ticket lifecycle,
  reconciliation, observability and tests; a real PSP is decided
  separately (`OPEN — OQ-05`) and no vendor is selected here
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).

## Options

### Option 1 — Two-phase authorize/capture with per-operation outcome handling and a PSP emulator first (chosen)

- Advantages:
  - Authorization reserves funds without capturing them, so a
    definitive failure or a late authorize can be reversed with
    `VOID` before money moves, and `ALLOCATED` is only entered
    on a trustworthy authorize result
    ([Specification §3.5.3](../spec/v2_14.md)).
  - Every outcome — success, definitive failure, `UNKNOWN`,
    `REQUIRES_ACTION` — has one prescribed action, recorded in
    the outcome → action table in Decision; no stage may invent
    its own recovery.
  - The vendor-neutral adapter contract can be built and
    fault-tested against the PSP emulator before any real PSP
    is chosen, keeping `OPEN — OQ-05` open without blocking
    Payment domain work.
- Disadvantages / risks:
  - Authorize/capture adds a second PSP round trip and a
    `VOID` compensation path that must be kept correct under
    expiry races.
  - `UNKNOWN` states deliberately keep inventory locked
    (`HELD` until TTL, `ALLOCATED` until a trustworthy result),
    which can hold capacity longer than a fail-fast design.
- Consequences for modules, data, operations and delivery:
  - `payment` owns `payment_attempts`, `payment_operations`,
    `provider_webhook_inbox` and `payment_cancel_intents`
    ([Specification §3.6.4](../spec/v2_14.md)); Booking and
    Inventory change only through their own public contracts.
  - Reconciliation cases for `UNKNOWN` authorize/capture and
    unexecuted `VOID` intents are part of the MVP
    ([Specification §3.12](../spec/v2_14.md)).

### Option 2 — Single-step charge (capture-only)

- Advantages:
  - One PSP call per purchase; no `VOID` path.
- Disadvantages / risks:
  - A definitive failure after the call is indistinguishable
    from an unknown outcome without a second phase to reverse;
    a late or erroneous charge can only be refunded, which
    requires `SOLD`-first handling and ticket annulment instead
    of a pre-capture `VOID`.
  - Violates the specified authorize → allocate → capture
    sequence and the `ALLOCATED → AVAILABLE` rule, which is
    defined only via confirmed capture failure or successful
    `VOID` ([Specification §3.4.3](../spec/v2_14.md),
    [Specification §3.5.3](../spec/v2_14.md)).
- Consequences for modules, data, operations and delivery:
  - Rejected. It contradicts the approved specification and
    the invariants in [Coding rules §1–2](../architecture/coding-rules.md).

### Option 3 — Treat transport errors as failures and release immediately

- Advantages:
  - Fastest recovery of inventory on PSP trouble.
- Disadvantages / risks:
  - Directly violates the unknown-outcome invariant: a timeout
    after a request was sent can mean the PSP actually
    authorized or captured. Releasing `ALLOCATED` on assumption
    risks overselling and duplicate capture effects
    ([Coding rules §1–2](../architecture/coding-rules.md),
    risk `R-02` / `R-03`).
  - A later successful authorize would have to recreate an
    expired hold, which [Specification §3.4.4](../spec/v2_14.md)
    forbids.
- Consequences for modules, data, operations and delivery:
  - Rejected. Unknown outcome is a distinct state with its own
    inquiry, `VOID`-intent and reconciliation path (Decision).

## Decision

**Chosen: Option 1.** Authorize and capture are separate
Payment operations with separate stable IDs, idempotency keys
and request hashes. Every outcome is handled exactly as in the
outcome → action table below. Options 2 and 3 are rejected.

### Authorize/capture sequence and invariants

1. Payment creates the `AUTHORIZE` operation durably
   (`CREATED`, then `SENT` recorded before the network call)
   and calls the PSP adapter outside any database transaction
   ([Specification §3.6.1](../spec/v2_14.md),
   [Coding rules §4](../architecture/coding-rules.md)).
2. On a trustworthy successful authorize, the Booking Workflow
   moves Inventory `HELD → ALLOCATED` with the conditional
   allocate command (same `reservationId`, hold still valid,
   sales open). If allocate is rejected because the hold
   expired or sales closed, Payment executes `VOID` — a late
   authorize never recreates a hold
   ([Specification §3.4.4](../spec/v2_14.md),
   [Specification §3.5.3](../spec/v2_14.md)).
3. Only after confirmed `ALLOCATED` does Payment run `CAPTURE`.
   On a trustworthy successful capture, Inventory moves
   `ALLOCATED → SOLD` before any refund path is considered;
   Ticketing then issues idempotently, and Booking becomes
   `CONFIRMED` only after `SOLD` plus issuance of every unit
   ([Specification §3.5.3](../spec/v2_14.md)).
4. **Unknown outcome ≠ failure.** A timeout, connection reset,
   crash or lost response after an operation may have been sent
   sets the operation to `UNKNOWN` (then `RECONCILIATION_REQUIRED`
   at the §3.13 thresholds). The result is obtained only via
   `getOperationStatus` / `getPaymentStatus` inquiry or a
   verified webhook. Retry reuses the same operation ID and
   idempotency key; a transport timeout never creates a new
   operation ID ([Specification §3.6.1](../spec/v2_14.md),
   [Specification §3.13](../spec/v2_14.md)).
5. **"Not sent" ≠ `UNKNOWN`.** If the PSP call was rejected
   before sending — for example by an outbound concurrency or
   rate limit — the operation has not been sent and may be
   retried as not-sent; only a call that may have reached the
   PSP becomes `UNKNOWN` (risk `R-07`; limits themselves are
   decided in ADR-014, sprint 5.5).
6. **`ALLOCATED` stays until a trustworthy result.** While
   capture is `UNKNOWN` / `CAPTURE_UNKNOWN`, Inventory stays
   `ALLOCATED`; release happens only after a definitively
   established capture failure or a successful `VOID`
   ([Specification §3.4.3](../spec/v2_14.md),
   [Specification §3.5.4](../spec/v2_14.md)).
7. **Late authorize is voided, never re-held.** A successful
   authorize arriving after hold expiry, after a confirmed
   release, or after sales close is reversed with `VOID`; the
   old hold is not restored and another reservation is not
   touched ([Specification §3.4.4](../spec/v2_14.md),
   [Specification §3.6.2](../spec/v2_14.md)).
8. **Capture success fixes `SOLD` before refund.** Once capture
   is confirmed successful, the workflow fixes `ALLOCATED →
   SOLD` and then, if cancellation is required, runs the refund
   path; Inventory stays unavailable until a confirmed refund
   and annulment of issued tickets
   ([Specification §3.5.4](../spec/v2_14.md)).
9. **Successful capture is never cancelled for a temporary
   Ticketing error.** Issuance is retried; the capture stands
   ([Specification §3.5.3](../spec/v2_14.md)).
10. Payment and the Outbox event change in one local
    transaction; the PSP call itself happens after durable
    intent exists and outside the transaction
    ([Coding rules §4](../architecture/coding-rules.md),
    [Specification §3.6.3](../spec/v2_14.md)).

### 3-D Secure / SCA

- Payment stores `REQUIRES_ACTION`, the action deadline and the
  PSP challenge ID. The client receives only safe
  URL/redirect metadata and a payment reference — never PSP
  secrets, which must not enter Booking, logs or AI context
  ([Specification §3.6.2](../spec/v2_14.md)).
- **Deadline = min(challenge deadline, `hold_expires_at`)**. At
  the deadline without a trustworthy result, Payment is
  `UNKNOWN`, the Inventory sweeper releases `HELD` by TTL,
  Booking becomes `EXPIRED` after a confirmed release, and a
  `VOID` intent is preserved for a late successful authorize
  ([Specification §3.5.3](../spec/v2_14.md),
  [Specification §3.6.2](../spec/v2_14.md)).
- The browser return URL is UX only. The trustworthy result
  comes only from a signed webhook or server-to-server inquiry.
  A repeated callback/challenge creates no new authorize
  ([Specification §3.6.2](../spec/v2_14.md)).
- **No hold TTL extension in the MVP.** Challenge time does not
  change `hold_expires_at`; if the challenge finishes after
  expiry, Inventory does not allocate and the late authorize is
  `VOID`ed. TTL extension is a separate business decision and
  ADR ([Specification §3.5.3](../spec/v2_14.md),
  [Specification §3.6.2](../spec/v2_14.md)).

### Deadlines and reconciliation cadence

Values are configuration defaults from
[Specification §3.13](../spec/v2_14.md); tests shorten them via
configuration, never by hard-coding waits.

| Parameter | Value |
|---|---|
| PSP call timeout | 30 s |
| Operation deadline (`authorize`, `capture`, `void`, `refund`) | 35 s |
| Unknown-result inquiry cadence | 10 s, 30 s, 1, 2, 5 min, then every 15 min; a webhook at any moment ends the wait |
| `authorize` `UNKNOWN` | alert 15 min, manual queue 1 h; `HELD` released by TTL, `VOID` intent preserved |
| `capture` `UNKNOWN` | alert 15 min, manual queue 1 h; stays `ALLOCATED` |
| Unexecuted `VOID` | alert 1 h, manual queue 24 h; authorize stays under control |

An open reconciliation case never stops automatic checks and
never permits releasing `ALLOCATED` without a trustworthy
payment state ([Specification §3.12](../spec/v2_14.md)).

### Outcome → action table

The table below is the normative decision for this ADR. "Trustworthy
result" means a verified webhook or a server-to-server inquiry
result — never a browser return, a client callback alone, or an
assumption from a timeout. Inventory effects are only those
committed by Inventory transactions; an expiry timestamp alone
never changes a state.

| # | Trigger | Inventory effect | Payment action | Booking state | Recovery path |
|---|---|---|---|---|---|
| 1 | Authorize definitively succeeded, hold still valid | `HELD → ALLOCATED` (conditional allocate, same `reservationId`) | Mark operation `SUCCEEDED`; Payment `AUTHORIZED` | `PAYMENT_PENDING` → proceed to capture | Continue with `CAPTURE` (row 6) |
| 2 | Authorize definitively failed (decline / definitive PSP failure) | `HELD → AVAILABLE` (release by Inventory) | Mark operation `FAILED`; Payment `FAILED` | `FAILED` (or `CANCELLED` if a cancel was already recorded) | User retries as a new payment attempt; no automatic re-authorize |
| 3 | Authorize `UNKNOWN` (timeout / reset / lost response after send) | Stays `HELD` until TTL; then `HELD → AVAILABLE` by sweeper only | Operation `UNKNOWN`; inquiry cadence (§3.13); `VOID` intent preserved | `PAYMENT_PENDING` (stays until a trustworthy result) | `getOperationStatus` inquiry / verified webhook; if success is confirmed late, `VOID` (row 9); if definitive failure is confirmed, close the `VOID` intent |
| 4 | Authorize `REQUIRES_ACTION` (3-D Secure / SCA) | Stays `HELD`; deadline = min(challenge, `hold_expires_at`) | Store `REQUIRES_ACTION`, deadline, challenge ID; return only safe redirect metadata | `REQUIRES_ACTION` | Wait for signed webhook / inquiry; repeated callback/challenge creates no new authorize |
| 5 | `REQUIRES_ACTION` deadline expires without a trustworthy result | `HELD → AVAILABLE` by sweeper on TTL | Payment becomes/stays `UNKNOWN`; preserve `VOID` intent | `EXPIRED` after confirmed release | Inquiry continues; late success → `VOID` (row 9) |
| 6 | Capture definitively succeeded | `ALLOCATED → SOLD` | Mark operation `SUCCEEDED`; Payment `CAPTURED` | Proceed to issuance; `CONFIRMED` only after `SOLD` + issuance of every unit | Idempotent Ticketing issuance; temporary Ticketing error → retry issuance, never cancel the capture |
| 7 | Capture definitively failed | `ALLOCATED → AVAILABLE` only after the definitive failure is established | Mark operation `FAILED`; `VOID` / release in the order allowed by §3.5.4 | `COMPENSATION_PENDING`, then terminal per compensation outcome | Compensation via owner-module commands; new purchase requires a new hold |
| 8 | Capture `UNKNOWN` (`CAPTURE_UNKNOWN`) | Stays `ALLOCATED` — never released on assumption | Operation `UNKNOWN`; inquiry cadence (§3.13); escalate to `RECONCILIATION_REQUIRED` at thresholds | `PAYMENT_PENDING` / `RECONCILIATION_REQUIRED`; cancel becomes `CANCEL_REQUESTED` | `getOperationStatus` inquiry / verified webhook; confirmed success → row 6; confirmed failure → row 7 |
| 9 | `VOID` succeeded | `ALLOCATED → AVAILABLE` (or `HELD` already released by TTL) | Mark `VOID` operation `SUCCEEDED`; Payment `VOIDED` | Terminal per stage (`CANCELLED` / `EXPIRED`) | None — compensation complete |
| 10 | `VOID` definitively failed | No release on assumption; `ALLOCATED` stays until a trustworthy `VOID` or capture result | Mark `VOID` operation `FAILED`; keep intent, retry `VOID` with the same operation ID | `COMPENSATION_PENDING` | Retry `VOID` / inquiry; unexecuted `VOID` alerts at 1 h, manual queue at 24 h |
| 11 | `VOID` `UNKNOWN` | Stays `ALLOCATED` (or `HELD` until TTL) | Operation `UNKNOWN`; inquiry cadence; intent preserved | `COMPENSATION_PENDING` | `getOperationStatus` inquiry / verified webhook; confirmed success → row 9; confirmed failure → row 10 |
| 12 | Late authorize succeeds after hold expiry (before release committed) | No allocate; hold is released by TTL (`HELD → AVAILABLE`) | Execute `VOID` for the late authorize | `EXPIRED` after confirmed release | `VOID` completion closes the case; another reservation is not touched |
| 13 | Late authorize succeeds after confirmed release | No state change; the released reservation stays `CANCELLED` | Execute `VOID`; never recreate the hold | `EXPIRED` / `CANCELLED` (already terminal) | `VOID` completion closes the case |
| 14 | Cancel before authorize sent | `HELD → AVAILABLE` (release by Inventory) | No operation created (or operation stays `CREATED`, never sent) | `CANCELLED` | None |
| 15 | Cancel during authorize `UNKNOWN` (including `REQUIRES_ACTION` after deadline) | No release on assumption; `HELD` released only by TTL | Keep `VOID` intent; Payment resolves the authorize via inquiry/webhook; late success → `VOID` | `CANCEL_REQUESTED` until the outcome is resolved | Inquiry/webhook resolution, then `VOID` if needed; Booking terminal only after confirmed release / `VOID` |
| 16 | Cancel after authorize, before capture | Release allocation only after a trustworthy `VOID` result | Execute `VOID` | `CANCEL_REQUESTED` until `VOID` confirmed | `VOID` completion → `CANCELLED`; `VOID` unknown/failed → rows 10–11 |
| 17 | Cancel after capture sent / `CAPTURE_UNKNOWN` | Stays `ALLOCATED` until capture outcome is confirmed | No `VOID`; resolve capture first via inquiry/webhook | `CANCEL_REQUESTED` | Confirmed capture success → fix `SOLD`, then refund path (row 18); confirmed capture failure → row 7 |
| 18 | Cancel after confirmed capture (`CAPTURED`) | Stays `SOLD` until a confirmed refund and annulment of issued tickets | Refund via `RefundWorkflow` (`WorkflowId = refund-{bookingId}`) | `CANCEL_REQUESTED` → `CANCELLED` only after successful refund | Refund path; `SOLD → AVAILABLE` only after successful refund, ticket annulment and open sales; if the ticket is `USED`, automatic refund is prohibited without separate business policy |
| 19 | Webhook duplicate (same `provider_event_id`) | No state change | Durable inbox insert is idempotent on `provider_event_id`; async processing applies the effect once | No change | Second delivery is acknowledged after the durable save and skipped on processing |
| 20 | Webhook out of order (older event after a newer one) | No regression: a newer committed state is never reverted | Check the allowed transition and temporal sequence; reject/regress nothing; no second posting | No regression | Status inquiry remains the authoritative result path if the order is ambiguous |

### PSP adapter boundary

- The MVP is built against the PSP emulator first. The adapter
  contract is vendor-neutral: `authorize`, `capture`, `void`,
  `refund`, `getPaymentStatus`, `getOperationStatus` and
  `handleProviderWebhook` ([Specification §3.6.1](../spec/v2_14.md)).
- No real PSP is selected by this ADR. Real PSP choice and its
  specifics (authorize/capture, 3-D Secure, idempotency, status
  inquiry, webhook signing, refund, settlement files) remain
  `OPEN — OQ-05`, owner `02-backend-engineer`.
- Exact PSP API field mapping is adapter implementation, not
  this ADR.

### Deferred (not decided by this ADR)

- **Real PSP choice and specifics** — `OPEN — OQ-05` (owner
  `02-backend-engineer`). This ADR fixes the vendor-neutral
  contract and outcome handling only.
- **Hold TTL extension for a 3-DS challenge** — a separate
  business decision and ADR
  ([Specification §3.5.3](../spec/v2_14.md)).
- **Settlement, Ledger accounts and revenue recognition** —
  ADR-012 ([Specification §16](../spec/v2_14.md)); this ADR
  decides only that capture success fixes `SOLD` before any
  refund, not how amounts are posted.
- **PSP protection (bulkhead, rate limits, connection pools)**
  and the webhook-inbox / PSP operation-state mechanics —
  ADR-014 (sprint 5.5); this ADR only requires the
  "not sent" vs `UNKNOWN` distinction.
- **Booking state-transition table** — ADR-010; this ADR uses
  the §5.1 public statuses and does not re-canonicalize them.

## Consequences

### Positive

- Every Payment outcome, including `UNKNOWN` and
  `REQUIRES_ACTION`, has exactly one prescribed action; the
  Booking Workflow and reconciliation workers implement the
  table instead of inventing recovery behaviour.
- `ALLOCATED` is never released on assumption, so a capture
  timeout cannot oversell or duplicate a capture effect
  (risks `R-02`, `R-03`).
- Late authorizes are always `VOID`ed, so an expired hold can
  never be resurrected by a slow PSP
  ([Specification §3.4.4](../spec/v2_14.md)).
- The vendor-neutral emulator-first contract lets Payment
  domain work proceed while `OPEN — OQ-05` stays open.

### Negative / trade-offs

- `UNKNOWN` states deliberately keep inventory locked
  (`HELD` until TTL, `ALLOCATED` until a trustworthy result),
  reducing sellable capacity during PSP incidents.
- Authorize/capture plus `VOID` adds a second PSP round trip
  and a compensation path that must stay correct under expiry
  and cancel races.
- The outcome → action table couples Payment, Booking and
  Inventory behaviour tightly; a change to one row needs
  review of the other two modules' tests.

### Neutral / follow-up

- Sprints 5.3–5.4 build the emulator and Payment domain,
  sprint 5.6 the webhook inbox, sprint 5.8 the `VOID`-intent
  and inquiry handling, sprint 5.13 the Booking Workflow
  activities; each verifies its rows of the table.
- ADR-010 (Booking Workflow), ADR-012 (Ledger) and ADR-014
  (webhook inbox / PSP protection) build on this ADR without
  re-deciding its outcome table.

## Constraints

- A timeout, connection reset, crash or lost response after an
  operation may have been sent is **unknown outcome, not
  failure**; while capture is unknown, Inventory stays
  `ALLOCATED` until a trustworthy result
  ([Coding rules §1–2](../architecture/coding-rules.md),
  [Specification §3.6.1](../spec/v2_14.md)).
- `ALLOCATED → AVAILABLE` only after a definitively established
  capture failure or a successful `VOID`; if capture succeeds,
  `SOLD` is fixed first
  ([Specification §3.4.3](../spec/v2_14.md)).
- A hold expiry timestamp does not release inventory; release
  is committed by a conditional Inventory transaction, and a
  late successful authorize is `VOID`ed, never re-held
  ([Specification §3.4.4](../spec/v2_14.md)).
- `Booking.CONFIRMED` only after confirmed capture, Inventory
  `SOLD` and issuance of every order unit; a successful capture
  is never cancelled for a temporary Ticketing error
  ([Specification §3.5.3](../spec/v2_14.md)).
- Payment owns its tables (`payment_attempts`,
  `payment_operations`, `provider_webhook_inbox`,
  `payment_cancel_intents`, `outbox_events`); Booking and
  Inventory change only through their own public contracts, and
  a module transaction never spans a PSP or network call
  ([Specification §3.6.4](../spec/v2_14.md),
  [Coding rules §3–4](../architecture/coding-rules.md)).
- Webhook handling verifies the original request bytes /
  signature, timestamp/replay window and merchant account, and
  durably saves to the inbox before acknowledging `2xx`
  ([Specification §3.6.3](../spec/v2_14.md),
  [Coding rules §4](../architecture/coding-rules.md)).
- 3-D Secure: result only via signed webhook or server-to-server
  inquiry; deadline = min(challenge deadline,
  `hold_expires_at`); no hold TTL extension in the MVP
  ([Specification §3.6.2](../spec/v2_14.md),
  [Specification §3.5.3](../spec/v2_14.md)).
- Money is integer minor units; no `float`/`double`
  ([Coding rules §4](../architecture/coding-rules.md)).
- Release boundary: PSP emulator first; Kafka is not required
  to complete an MVP purchase; no real PSP vendor selection in
  this ADR (`OPEN — OQ-05`)
  ([Coding rules §3](../architecture/coding-rules.md),
  [Specification §1.4](../spec/v2_14.md)).
- This ADR must be accepted before implementation of behaviour
  that depends on it; do not edit an accepted ADR to change its
  decision — record a superseding ADR instead
  ([Specification §16](../spec/v2_14.md)).

## Invariant and compatibility impact

This ADR **ratifies existing invariants** from the approved
specification and [Coding rules §1–2](../architecture/coding-rules.md);
it does not change them. Explicitly: **no business invariant,
state machine, API, event, delivery semantics or idempotency
rule changes** with this ADR. It introduces no new table,
column, DDL, endpoint, status value or configuration key. The
operation statuses, Payment flow states and Inventory states
are exactly as specified in
[Specification §3.4.3](../spec/v2_14.md),
[Specification §3.6.1](../spec/v2_14.md) and
[Specification §5.2](../spec/v2_14.md). The outcome → action
table adds a normative decision gate only: it changes no
runtime behaviour. Refund, Ledger and PSP-protection decisions
remain with ADR-012 and ADR-014 and must not re-decide the
outcome table.

## Migration

Greenfield: no existing production data migrates. Payment is
built in sprint 5.4 against the PSP emulator (sprint 5.3),
with the webhook inbox in sprint 5.6 and Booking Workflow
activities in sprint 5.13; each step is a new module
implementation, not a migration of existing behaviour. No data
backfill, dual-write or cutover is needed for this decision.
When a real PSP is later chosen under `OPEN — OQ-05`, its
adapter is added behind the vendor-neutral contract; the
outcome → action table, operation statuses and idempotency
semantics do not change.

## Rollback

This is a decision-level record, not a deployable change, so
there is no runtime rollback. If the decision proves wrong,
the forward-fix path is a superseding ADR that records the new
decision, its evidence and its migration; this ADR is then
marked `SUPERSEDED`, never edited in place. Once Payment code
exists, committed inventory transitions, confirmed captures
and posted Ledger entries are **never rolled back** — any
correction is made by compensating entries and owner-module
commands through public APIs, under reconciliation where
applicable ([Coding rules §1–2](../architecture/coding-rules.md),
[Specification §3.12](../spec/v2_14.md)).

## Verification tests

No Payment code exists yet; the tests below are the required
evidence before this decision is considered implemented.
**No test is recorded as passed in this ADR** — each must be
run and its observed result recorded in the implementing
task's handoff. The table names, for each claim, the concrete
test, the sprint/task that will write it and the CI job that
will enforce it. CI jobs are the sprint 2.8 jobs established
for the repository (2.8-01 build and unit tests on PR, 2.8-02
ArchUnit, 2.8-03 Testcontainers integration and migration
tests, 2.8-07 Markdown check) unless a row states otherwise;
payment-specific fault-injection tests run in the sprint that
writes them.

| Claim | Concrete test | Sprint / task | CI job |
|---|---|---|---|
| Operation state machine: `CREATED`, `SENT`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, `RECONCILIATION_REQUIRED`, no regression | PaymentOperation transition-matrix unit test (deliberate illegal transitions must fail) | Sprint 5.4, tasks 5.4-02, 5.4-03 | Job 2.8-01 |
| Authorize outcomes: success, decline, `REQUIRES_ACTION`, unknown — each with its table row | `authorize` outcome unit tests | Sprint 5.4, task 5.4-08 | Job 2.8-01 |
| Capture only from `AUTHORIZED`; success / definitive failure / unknown | `capture` unit tests | Sprint 5.4, task 5.4-09 | Job 2.8-01 |
| Idempotent operation creation: same key + same hash → previous result; same key + different hash → conflict | Operation idempotency unit tests | Sprint 5.4, task 5.4-04 | Job 2.8-01 |
| `CREATED`/`SENT` recorded before the network call; PSP call outside a DB transaction | Durability and no-open-connection tests | Sprint 5.4, tasks 5.4-05, 5.4-06 | Job 2.8-01, 2.8-03 |
| Transport timeout/reset after send → `UNKNOWN`, not `FAILED`; no new operation ID | Timeout/reset unit tests | Sprint 5.4, task 5.4-12 | Job 2.8-01 |
| Operation deadline 35 s and PSP timeout 30 s from configuration (shortened in tests) | Deadline configuration tests | Sprint 5.4, task 5.4-13 | Job 2.8-01 |
| `VOID` of a known authorize is idempotent | `void` unit tests | Sprint 5.4, task 5.4-10 | Job 2.8-01 |
| PSP emulator behaviour: success, decline, `REQUIRES_ACTION` with deadline, timeout with actual success, timeout with actual failure, duplicate and out-of-order webhooks | Emulator scenario tests (PostgreSQL Testcontainers where state matters) | Sprint 5.3, tasks 5.3-11–5.3-16 | Job 2.8-03 |
| Webhook: raw bytes, signature, timestamp/replay window, merchant check, durable inbox before `2xx`, idempotent async processing, no status regression | Webhook signature / duplicate / out-of-order tests | Sprint 5.6, tasks 5.6-01–5.6-10 | Job 2.8-01, 2.8-03 |
| `VOID` intent for unknown authorize: saved idempotently, executed on late success, closed on definitive failure | `VOID`-intent unit and integration tests | Sprint 5.8, tasks 5.8-01–5.8-03 | Job 2.8-01, 2.8-03 |
| Inquiry cadence 10 s, 30 s, 1, 2, 5 min, then 15 min; webhook ends the wait | Inquiry-schedule tests (configuration-driven) | Sprint 5.8, tasks 5.8-04, 5.8-05 | Job 2.8-01 |
| Booking Workflow: authorize → `allocate`, allocate rejected (expiry / sales close) → `VOID`, late authorize after expiry → `VOID` without touching another reservation | Workflow activity tests with fault injection | Sprint 5.13, tasks 5.13-01, 5.13-04–5.13-06 | Job 2.8-03 |
| `UNKNOWN` capture holds `ALLOCATED` (no release called); successful capture → `SOLD`; definitive capture failure → `void`/`release` | Workflow capture tests | Sprint 5.13, tasks 5.13-07–5.13-10 | Job 2.8-03 |
| `RECONCILIATION_REQUIRED` transition at §3.13 thresholds | Threshold unit tests | Sprint 5.13, task 5.13-11 | Job 2.8-01 |
| Cancel at each stage (before send, authorize unknown, after authorize, after capture sent, after confirmed capture) follows the table | Cancel-arbitration tests | Sprint 5.13 (cancel tasks) and sprint 5.8 | Job 2.8-03 |
| Payment metrics `payment_authorize_total`, `capture_total`, `duplicate_requests_total`, `unknown_status_total`, `operation_unknown_age` grow in tests | Metrics tests | Sprint 5.4, task 5.4-15 | Job 2.8-01 |
| Payment tables and migrations (`payment_attempts`, `payment_operations`, `provider_webhook_inbox`, `payment_cancel_intents`, `outbox_events`) | Migration tests on empty DB and previous-release schema | Sprint 5.2 | Job 2.8-03 |
| Module boundaries: Payment imports no other module's persistence; `domain` free of Spring/JPA/Temporal | ArchUnit boundary tests | Sprint 2, block 2.3; re-run with Payment in sprint 5.4 | Job 2.8-02 |

Commands, once the implementing code exists:

```bash
./gradlew test
```

Documentation verification for this ADR itself:

```bash
python tools/check_markdown_links.py
```

Observed results of these checks for this draft are recorded
in the task handoff, not claimed here.

## Approval record

`ACCEPTED` — approved by the project owner after line-by-line
review (🔍 gate, task 1.6-04), recorded 2027-01-01 on Kanban
card `t_a157babc`. The flip from `PROPOSED` was made in a
separate Orchestrator integration commit after the approval.
