# Financial Model — Ledger and MVP Accounts

> Status: **DRAFT — final in ADR-012**
>
> This is a draft for sprint plan block **1.7** (task **1.7-09**).
> It transfers, without adding decisions, the MVP financial model
> from [specification §3.6.4](../spec/v2_14.md) and the refund-cap
> invariant from [specification §5.5](../spec/v2_14.md). Every
> account name, fee split, rounding rule, currency exponent value,
> revenue-recognition point, payout scheme, and tax rule mentioned
> below is **illustrative / draft only** and is deferred to
> **ADR-012** (tasks 5.1-01, 5.1-02) unless the specification
> explicitly fixes it. Do not treat this document as a final
> accounting policy or as evidence that any Ledger code exists.

## Purpose

Define, at draft level:

1. The Ledger invariants that every posting must satisfy.
2. The minimal logical MVP accounts (illustrative names).
3. One worked capture example and one worked full-refund example
   in integer minor units, with debit/credit tables that balance.
4. The MVP scope fence for refunds, payouts, and chargebacks.
5. The mandatory persistence tables and duplicate-posting guards
   named by the specification.

## Sources

- [Specification §3.6.4](../spec/v2_14.md) — "Ledger и MVP
  финансовая модель": append-only double-entry, balance
  invariant, money representation, minimal accounts, capture
  posting shape, refund as compensating entries, MVP scope,
  mandatory tables, operation reference uniqueness.
- [Specification §5.5](../spec/v2_14.md) — Payment invariant:
  total refunds never exceed successful capture minus prior
  successful refunds.
- [Coding rules](coding-rules.md) — Ledger is
  append-only double-entry; posted entries are immutable; money
  uses integer minor units, never `float`/`double`.
- `docs/plan/sprints_v2_14.md` — block 1.7, task 1.7-09
  (dependency on block 1.6 satisfied: all 1.6 tasks are marked
  done).

## Ledger invariants (draft — from §3.6.4)

- The Ledger is an **append-only double-entry** journal.
  Historical postings are never mutated and never deleted.
  Corrections are made only with **compensating entries** in a
  new transaction; the original transaction is left untouched.
- For each completed ledger transaction and currency:

  `SUM(debit_minor_units) = SUM(credit_minor_units)`.

  A transaction whose debits do not equal its credits for a
  currency is not a valid completed posting.
- Money is stored as **integer minor units + currency code +
  currency exponent**. `float` and `double` are forbidden for
  money values. The currency exponent value for any specific
  currency is **not fixed here** — it is part of the currency
  metadata and is deferred to ADR-012 (OPEN — OQ-04).
- All rounding, fees, and distributions are fixed in **ADR-012**,
  before implementation. This draft fixes no fee rate, no
  rounding rule, and no distribution rule.

## Minimal logical MVP accounts (illustrative names)

The specification names the following minimal logical accounts
for the MVP. The names are **illustrative**; the final chart of
accounts is confirmed by the accounting policy in ADR-012
(OPEN — OQ-04). No account name below is presented as final.

| Account | Draft meaning (from §3.6.4) |
|---|---|
| `PSP_CLEARING` | Funds received / expected from the PSP. |
| `ORGANIZER_PAYABLE` | Platform obligation to the organizer. |
| `PLATFORM_REVENUE` | Platform fee (commission). |
| `REFUND_PAYABLE` / `CUSTOMER_REFUND` | Obligation to refund the customer. The specification gives both names; which single name is used is **not decided here** and is deferred to ADR-012. |
| Separate technical accounts for PSP fees / chargeback | Only when the corresponding scenarios are enabled. No posting design for these is defined in this draft (see [MVP scope fence](#mvp-scope-fence)). |

## Capture posting (draft shape from §3.6.4)

For a capture on a gross amount, the specification defines the
posting shape as:

- Debit `PSP_CLEARING` — gross amount.
- Credit `ORGANIZER_PAYABLE` — net amount.
- Credit `PLATFORM_REVENUE` — fee amount.

How the gross amount is split into net and fee (fee rate,
rounding, tax treatment) is **not decided here** and is deferred
to ADR-012 (OPEN — OQ-04). The worked example below uses an
illustrative split only.

## Worked example: capture and full refund

All amounts are **integer minor units** in one currency. The
currency code and exponent are intentionally left unnamed: no
exponent value is fixed by this draft (OPEN — OQ-04).

### Illustrative figures (not a fee decision)

| Figure | Minor units |
|---|---:|
| Gross capture amount | 10,000 |
| Platform fee (illustrative split only) | 1,000 |
| Net to organizer (illustrative split only) | 9,000 |

Check: 9,000 + 1,000 = 10,000. The split 10,000 = 9,000 + 1,000
is an arithmetic illustration only. It is **not** a fee rate,
rounding rule, or tax decision, and it is not evidence that the
fee is always retained or always refunded (OPEN — OQ-04).

### Transaction 1 — capture

| Side | Account | Minor units |
|---|---|---:|
| Debit | `PSP_CLEARING` | 10,000 |
| Credit | `ORGANIZER_PAYABLE` | 9,000 |
| Credit | `PLATFORM_REVENUE` | 1,000 |
| **Total debit** | | **10,000** |
| **Total credit** | | **10,000** |

Balance check: `SUM(debit_minor_units) = 10,000 =
SUM(credit_minor_units)`. The transaction balances.

### Transaction 2 — full refund (compensating, separate)

A refund creates **compensating entries in a new transaction**.
It never changes Transaction 1. The example below reverses the
organizer-payable and platform-revenue credits from the capture
and raises the refund obligation to the customer:

| Side | Account | Minor units |
|---|---|---:|
| Debit | `ORGANIZER_PAYABLE` | 9,000 |
| Debit | `PLATFORM_REVENUE` | 1,000 |
| Credit | `REFUND_PAYABLE` / `CUSTOMER_REFUND` | 10,000 |
| **Total debit** | | **10,000** |
| **Total credit** | | **10,000** |

Balance check: `SUM(debit_minor_units) = 10,000 =
SUM(credit_minor_units)`. The transaction balances.

Net effect after both transactions (illustrative only): the
organizer-payable credit of 9,000 and the platform-revenue
credit of 1,000 from the capture are reversed, and a
10,000 refund obligation to the customer stands. Transaction 1
itself is unchanged and remains in the append-only history.

Whether a real refund reverses the fee, retains it, or applies
any other treatment is **not decided here** (OPEN — OQ-04).
The table above shows only that a full reversal of both credits
against the refund obligation is arithmetically balanced.

### Refund-cap rule (§5.5 invariant)

Total refunds never exceed the successful capture minus prior
successful refunds:

> refund total ≤ successful capture − prior successful refunds

A refund request that would breach this cap must not be posted.
The policy for refunds after event start/end and for
already-used tickets is **not decided here** (OPEN — OQ-06,
gate: ADR-015).

## MVP scope fence

Per §3.6.4, the MVP supports only:

- Full order refund.
- Event cancellation.

Outside the MVP (no posting design is given in this draft):

- Partial unit refunds.
- Organizer payouts.
- Automated chargeback / dispute handling.

While organizer payouts are unimplemented, the Ledger must keep
the organizer obligation (`ORGANIZER_PAYABLE`) rather than
treating captured funds as settled with the organizer. Whether
partial refunds, payouts, and chargeback management are needed
in future releases is OPEN — OQ-07.

## Persistence and duplicate-posting guards (from §3.6.4)

Mandatory tables named by the specification:

- `payment_attempts`
- `payment_operations`
- `provider_webhook_inbox`
- `ledger_accounts`
- `ledger_transactions`
- `ledger_entries`
- `payment_idempotency`
- `payment_cancel_intents`
- `outbox_events`

Guards required by the specification:

- Each ledger transaction has an **operation reference** with
  uniqueness that prevents a duplicate posting for one business
  operation. A repeated business operation must not produce a
  second ledger transaction.
- UPDATE / DELETE on posted ledger entries are forbidden at the
  application level and, where possible, by database rights.
  Posted history is append-only (see "Ledger invariants" above).

No schema, column, or key design beyond these named tables and
guards is defined in this draft.

## Open questions (registered, not decided)

| ID | Question | Gate |
|---|---|---|
| OPEN — OQ-04 | Platform fee, tax rules, currency/rounding, revenue-recognition point, and organizer liability scheme. Includes: final account names, fee split, rounding, currency exponent values. | ADR-012 |
| OPEN — OQ-06 | Refund policy after event start/end and handling of already-used tickets. | ADR-015 |
| OPEN — OQ-07 | Whether partial refunds, organizer payouts, and automated chargeback management are needed in future releases. | Future-release decision |

These questions are registered in
[`docs/architecture/risks.md`](risks.md) and are not decided by
this draft. Nothing in this document closes them.

## What this draft does not decide

- Final account names or chart of accounts.
- Fee rate, rounding, tax treatment, or gross/net distribution.
- Currency exponent values.
- Revenue-recognition point.
- Organizer liability scheme or payout scheme.
- Partial-refund, payout, or chargeback posting designs.

All of the above are deferred as listed in
[Open questions](#open-questions-registered-not-decided).
