# Unified Error Format and Domain Error Codes

Status: DRAFT

This document defines the unified error envelope and the domain error
code list for all bounded contexts (`catalog`, `inventory`, `booking`,
`payment`, `ticketing`). It is not implemented: no endpoint emits this
format yet, and the five OpenAPI drafts in this directory still use a
generic `Error` schema (HTTP status and message only) with domain error
codes deferred to this task. Migrating the drafts onto this format is a
later task; do not treat the drafts as evidence that this envelope is
in use.

Sources of truth (section numbers refer to
[docs/spec/v2_14.md](../spec/v2_14.md) unless a draft is named):

- §3.1.2 item 3 — every mutating operation must have explicit retry
  semantics and domain error codes.
- §7.1.2 — a domain outcome (declined, requires action, unknown,
  sold out) is separated from a transport error; timeout, connection
  reset, deadline exceeded, or process crash after sending a command
  means an UNKNOWN outcome, not a refusal.
- §7.6 — error classification: transient, downstream unavailable,
  invalid payload, unknown/incompatible schema, permanent business
  rejection.
- §3.6.1 and §5.5 (Idempotency) — a repeat with the same idempotency
  key and the same request hash returns the stored result; the same
  key with a different request hash is a conflict.
- The five drafts in this directory as the only concrete anchors:
  [ticketing](ticketing.openapi.yaml) (`ACCEPTED` / `ALREADY_USED`,
  409), and the 400/401/403/404/409/422 responses used across all
  five drafts.

No register entries are mapped for task 1.7-06 in
`tools/risks_task_map.json`.

## 1. Unified error envelope

Pinned decision (DRAFT): one JSON shape is used by every bounded
context. Consumers branch on `code` only; `message` is human-readable
text and is never the contract; `httpStatus` mirrors the HTTP status
line and must never be used alone to decide what happened (see §2 for
the two kinds of 409).

Required fields — exactly these three, no optional fields in this
DRAFT. Retryability is derived from the code list (§3–§4), not carried
in the envelope, and no field may contain secrets, PSP payloads, stack
traces, or personal/payment data.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `code` | string | yes | Stable machine-readable code from §3 or §4. The only authoritative field. |
| `message` | string | yes | Human-readable explanation for operators and debugging. Never branch on it. |
| `httpStatus` | integer | yes | HTTP status of the response, mirroring the status line. |

Success responses (200, 201, 202 in the drafts) carry no error
envelope.

### Worked example — domain refusal

```json
{
  "code": "ALREADY_USED",
  "message": "Ticket is already USED; the repeat attempt changed no state.",
  "httpStatus": 409
}
```

### Worked example — transport error

```json
{
  "code": "SERVICE_UNAVAILABLE",
  "message": "The service is temporarily unavailable; retry with the same Idempotency-Key.",
  "httpStatus": 503
}
```

## 2. Transport outcomes vs domain outcomes

Transport errors and domain outcomes are different kinds of result and
must never be conflated.

| Kind | Examples | What it means | Consumer action |
|---|---|---|---|
| Transport error | Request never reached the service, or the outcome is unknown: timeout, connection reset, deadline exceeded, 429, 5xx | The operation may or may not have been applied. It is NOT a domain refusal and never implies the operation failed. | Retry only with the same idempotency key, or inquire about status (§4). |
| Domain outcome | Declined, requires action, unknown, sold out, already used, state conflict | A business result reached by the owning context after the request was processed. Not a transport fault. | Handle per the specific `code` in §3; do not retry as-is unless the row says retryable. |

Rules:

- A timeout, connection reset, deadline, or crash after sending a
  command means UNKNOWN outcome (spec §7.1.2), never a domain failure.
  Resolve it by status inquiry or by repeating the command with the
  same idempotency key — never by inventing a domain failure.
- There are two distinct 409 kinds, distinguished by `code`, not by
  the status alone:
  - Idempotency-hash conflict — same idempotency key, different
    request hash/payload (`IDEMPOTENCY_KEY_CONFLICT`, §3 common).
  - Domain state conflict — the aggregate is in a state that forbids
    the operation (e.g. `ALREADY_USED`, §3 ticketing).
- No domain code maps to 400, 401, 403, or 404. In all five drafts
  those statuses are transport/authentication/authorization or
  not-found outcomes (§4), not business rejections.

## 3. Domain error code list

Each row has six columns: code, owning context, HTTP status, meaning,
retryable, source. The source column is mandatory. A code with no
spec/draft anchor for its name or status is marked
`proposed (DRAFT, no spec anchor)` in its source — such rows are
proposals for review, never spec quotes. Only `ALREADY_USED` is
anchored by name in a draft.

### common

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `IDEMPOTENCY_KEY_CONFLICT` | common | 409 | Same idempotency key reused with a different request hash/payload; no new operation is created. | No | spec §3.6.1; §5.5 (Idempotency); all five drafts' 409 descriptions |

### catalog

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `EVENT_NOT_IN_DRAFT` | catalog | 409 | Event is not in `DRAFT` status, so the operation is not allowed. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [catalog draft](catalog.openapi.yaml) 409 descriptions |
| `EVENT_ALREADY_CANCELLED` | catalog | 409 | Event is already `CANCELLED`. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [catalog draft](catalog.openapi.yaml) 409 descriptions |

### inventory

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `SOLD_OUT` | inventory | 409 | No capacity remains for the requested seat or ticket type. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in spec §7.1.2 (sold out) |
| `SEAT_NOT_AVAILABLE` | inventory | 409 | Seat is not `AVAILABLE`. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [inventory draft](inventory.openapi.yaml) 409 description |
| `SALES_CLOSED` | inventory | 409 | Sales are already closed for the event. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [inventory draft](inventory.openapi.yaml) 409 description |

### booking

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `HOLD_NOT_ACTIVE` | booking | 409 | Booking is not `HELD` with sufficient remaining hold TTL. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [booking draft](booking.openapi.yaml) 409 description |
| `BOOKING_STATE_CONFLICT` | booking | 409 | Booking cannot be cancelled in its current state. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [booking draft](booking.openapi.yaml) 409 description |

### payment

Payment domain outcomes are business results of an operation, not
transport faults (spec §7.1.2). In the drafts they surface as
operation statuses (`PaymentStatus`, spec §3.6.1) resolved by status
inquiry; the envelope codes below are the DRAFT representation for
when they are returned as errors. HTTP statuses for these three rows
are proposed.

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `PAYMENT_DECLINED` | payment | 422 | Payment was declined by the provider. | No | proposed (DRAFT, no spec anchor) for the code name and HTTP status; outcome anchored in spec §7.1.2 (declined) and §3.6.1 |
| `PAYMENT_REQUIRES_ACTION` | payment | 422 | The authorize/payment flow needs a client action (e.g. 3-D Secure) before it can proceed. | No | proposed (DRAFT, no spec anchor) for the code name and HTTP status; outcome anchored in spec §7.1.2 (requires action) and §3.6.1 (`REQUIRES_ACTION`) |
| `PAYMENT_OUTCOME_UNKNOWN` | payment | 409 | The outcome of the operation is unknown; resolve by status inquiry (`getPaymentStatus` / `getOperationStatus`), never by assuming failure. | No | proposed (DRAFT, no spec anchor) for the code name and HTTP status; outcome anchored in spec §7.1.2 (unknown) and §3.6.1 |

### ticketing

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `ALREADY_USED` | ticketing | 409 | Ticket is already `USED`; the repeat or concurrent attempt changes no state. | No | [ticketing draft](ticketing.openapi.yaml) `validateTicket` 409 (`ALREADY_USED`); spec §5.5 (Validation) |
| `TICKET_NOT_VALIDATABLE` | ticketing | 422 | Ticket cannot be validated in its current state: it is not `ISSUED` for a reason other than already being used. | No | proposed (DRAFT, no spec anchor) for the code name; outcome anchored in [ticketing draft](ticketing.openapi.yaml) 422 description |

## 4. Transport-only codes and retryability

The following codes describe transport, authentication, authorization,
or not-found outcomes only. They carry no domain meaning and must
never be treated as business rejections.

| Code | Context | HTTP status | Meaning | Retryable | Source |
|---|---|---|---|---|---|
| `INVALID_REQUEST` | common | 400 | Invalid payload, pagination, or filter parameters. | No | spec §7.6 (invalid payload); 400 descriptions in [catalog](catalog.openapi.yaml), [inventory](inventory.openapi.yaml), [payment](payment.openapi.yaml) drafts |
| `UNAUTHENTICATED` | common | 401 | Authentication required. | No | 401 descriptions in all five drafts |
| `FORBIDDEN` | common | 403 | Caller lacks the required scope or resource-level authorization. | No | 403 descriptions in all five drafts |
| `NOT_FOUND` | common | 404 | Resource not found, or not visible to the caller. | No | 404 descriptions in all five drafts |
| `RATE_LIMITED` | common | 429 | Too many requests; retry with the same idempotency key after backoff. | Yes | proposed (DRAFT, no spec anchor) |
| `SERVICE_UNAVAILABLE` | common | 503 | Downstream unavailable or transient server failure; retry with the same idempotency key and backoff. | Yes | proposed (DRAFT, no spec anchor); retryability supported by spec §7.6 (transient / downstream unavailable) |

Retryability rule:

- Transient transport errors (429, 503, timeout, connection reset,
  deadline) are retryable with the same idempotency key and backoff
  (spec §7.1.2, §7.6). A repeat with the same key and request hash
  returns the stored result and creates no new operation (§3.6.1).
- Permanent business rejections (§3 domain codes, 400/401/403/404)
  are not retryable as-is; fix the request or the business state
  first (spec §7.6: permanent business rejection).
- `UNKNOWN` is neither retryable nor a failure: it requires status
  inquiry, or repeating the command with the same idempotency key
  after checking state (spec §7.1.2, §3.6.1). Never release
  inventory or void on assumption while a capture outcome is unknown.

## 5. Unresolved

Open points, flagged deferred and not decided by this document:

- Final code naming for every proposed row in §3–§4, except
  `ALREADY_USED` (anchored) and `IDEMPOTENCY_KEY_CONFLICT` (outcome
  anchored; name proposed).
- HTTP statuses for the payment domain outcomes (`PAYMENT_DECLINED`,
  `PAYMENT_REQUIRES_ACTION`, `PAYMENT_OUTCOME_UNKNOWN`) and whether
  they are returned as error envelopes or only as operation statuses
  via status inquiry.
- Aggregation of this envelope into the public OpenAPI specification
  and replacement of the generic `Error` schemas in the five drafts
  (currently `status` + `message` only).
- Whether any optional envelope fields are ever needed; none are
  defined in this DRAFT.

No open `OQ-<nn>` decision from `docs/architecture/risks.md` is
decided here, and no register entry is mapped for this task in
`tools/risks_task_map.json`. Deferred decisions: none deferred as
`OQ-<nn>`; the open points above are task-local DRAFT questions for
review by the Orchestrator and the follow-up task that migrates the
drafts.
