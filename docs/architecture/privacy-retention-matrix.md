# Privacy / Retention Matrix — Template

> Status: DRAFT — requirements template, no legal decisions, no implementation evidence

This is a requirements template for sprint plan block **1.7**
(task **1.7-13**). It transfers the privacy, retention, and
cryptographic-key requirements of [specification §8.5](../spec/v2_14.md)
and the pre-production approval requirement of
[specification §20, item 3](../spec/v2_14.md) into a fillable
matrix shape. It adds no legal decisions, no retention periods,
no jurisdictions, and no implementation evidence: **no cell in
the Legal basis or Retention period columns is decided here**,
and no implementation is claimed to exist or conform.

## Purpose

Provide the single template that a completed privacy/retention
matrix must fill: for each grounded data category, its purpose,
owner, legal basis, retention period, deletion/anonymization
method, and financial/audit retention exceptions. The template
defines the shape and the fences only. Filling it is the
pre-production work tracked by `OQ-03` in
[risks.md](risks.md) (owner `08-security-engineer`, status
`Open`).

## Sources

- [Specification §8.5](../spec/v2_14.md) — "Privacy, retention и
  криптографические ключи": the only source for the requirements
  in [Requirements](#requirements) and for the row categories
  derived from it. Every requirement below traces to one of the
  nine §8.5 bullets.
- [Specification §20, item 3](../spec/v2_14.md) — jurisdictions,
  legal basis, and retention periods for PII, orders, financial
  postings, and audit records must be approved before
  production. The only source for the §20.3 row categories and
  for the approval gate in [Completion rules](#completion-rules).
- [modules.md](modules.md) — data-ownership table (§2.2): the
  only source for the `Owner` column. Only the module names
  `catalog`, `inventory`, `booking`, `payment`, `ticketing`, and
  `operations` are used, exactly as listed there. Where the
  table assigns no single owner to a category, the `Owner` cell
  is `TBD — OPEN OQ-03` instead of an invented owner.
- [risks.md](risks.md) — `OQ-03` (owner `08-security-engineer`,
  status `Open`, gate `TBD — privacy/retention matrix
  (task 1.7-13)`). `OQ-03` stays `Open` until the completed
  matrix is approved; this task does not decide or close it.
- `docs/plan/sprints_v2_14.md` — block 1.7, task 1.7-13
  (dependency on block 1.6 satisfied: all 1.6 tasks are marked
  done).

## Requirements

Transferred from specification §8.5, paraphrased without
changing meaning. Each requirement is a constraint on the
completed matrix or on the system; none of them is decided by
this template.

1. **Data minimization.** Collect only personal data necessary
   for the order, notification, security, and legal obligations.
   (§8.5, bullet 1)
2. **Per-category fields.** For each data category, define the
   purpose, owner, legal basis, retention period, deletion /
   anonymization method, and exceptions for financial / audit
   retention. GDPR requirements apply where the processing falls
   under its scope ("применяется там, где обработка подпадает
   под его действие"); applicability is not decided here.
   (§8.5, bullet 2)
3. **Jurisdiction-specific matrix, no universal term.** Before
   production, fix the retention matrix for the applicable
   jurisdiction. Do not set a single retention term for all
   data. (§8.5, bullet 3)
4. **No sensitive data in logs or traces.** Logs and traces
   must not contain full email, phone, or name, payment
   credentials, authorization headers, QR tokens, or PSP
   secrets. Use pseudonymized identifiers for correlation.
   (§8.5, bullet 4)
5. **Encryption and key storage.** Encrypt transport;
   encrypt sensitive fields at application / storage level
   where necessary; store keys in a KMS / secret manager.
   (§8.5, bullet 5)
6. **QR / signing key rotation and revocation.** Provide
   rotation and revocation of QR / signing keys with `key_id`;
   old public keys remain available only for a documented
   period for checking already-issued tickets. The period
   itself is `TBD — ADR-013`. (§8.5, bullet 6)
7. **QR / token form.** The QR / token must be random and
   unpredictable, contain no PII and no payment data; store
   only the token hash in the database (for example, SHA-256)
   for index lookup, or `jti` / hash for a signed format.
   Fixed in `ADR-013`. (§8.5, bullet 7)
8. **Profile deletion without destroying financial audit.**
   Provide deletion / anonymization of the user profile
   without destroying accounting audit and mandatory order
   records; the linkage and the terms are determined by the
   retention policy. (§8.5, bullet 8)
9. **No real card data.** The platform does not store real
   cardholder data; use hosted fields / PSP tokenization if a
   real provider is connected. (§8.5, bullet 9)

In addition, [specification §20, item 3](../spec/v2_14.md)
requires that jurisdictions, legal basis, and retention
periods for PII, orders, financial postings, and audit
records be approved before production. Until then every such
value in the matrix below is `TBD — OPEN OQ-03`.

## Matrix template

Columns, in this exact order: `Category` | `Purpose` |
`Owner` | `Legal basis` | `Retention period` |
`Deletion / anonymization` | `Exceptions (financial / audit
retention)` | `Source`.

Column rules:

- `Category` — only categories that appear in specification
  §8.5, §20 item 3, or the data-ownership table in
  [modules.md](modules.md). No other category may be added
  without a source. Every row cites its source in `Source`.
- `Purpose` — paraphrase of the §8.5 purpose wording (order,
  notification, security, legal obligations) or the §20.3
  category purpose. No purpose beyond the source wording.
- `Owner` — only from the [modules.md](modules.md)
  data-ownership table. If the table assigns no single owner,
  the cell is `TBD — OPEN OQ-03`.
- `Legal basis` — always `TBD — OPEN OQ-03` (owner
  `08-security-engineer`). Never a legal basis, never a
  jurisdiction, never a statement that GDPR applies.
- `Retention period` — always `TBD — OPEN OQ-03`. Never a
  period, and never a single universal term for all data.
- `Deletion / anonymization` — always `TBD — OPEN OQ-03`
  (or `TBD — ADR-013` where §8.5 defers the decision to
  ADR-013, as for QR keys). No deletion mechanics are
  decided here.
- `Exceptions (financial / audit retention)` — only the
  §8.5 bullet 8 principle is stated (profile deletion /
  anonymization must not destroy accounting audit and
  mandatory order records). All exception scope and terms
  are `TBD — OPEN OQ-03`.

All rows below are template rows. There are no example rows
with real values; every undecided cell carries its `TBD`
fence.

| Category | Purpose | Owner | Legal basis | Retention period | Deletion / anonymization | Exceptions (financial / audit retention) | Source |
|---|---|---|---|---|---|---|---|
| Personal data (PII) necessary for the order, notification, security, and legal obligations (e.g. email, phone, name) | Order, notification, security, and legal obligations; only data necessary for those purposes | booking | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | §8.5, bullets 1–2; §20, item 3 (PII); modules.md data-ownership row 4 (order state and customer checkout) |
| Order records (booking / booking items) | Order and mandatory order records | booking | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | Mandatory order records are not destroyed by profile deletion / anonymization (§8.5, bullet 8); scope and terms TBD — OPEN OQ-03 | §8.5, bullets 2 and 8; §20, item 3 (orders); modules.md data-ownership row 4 |
| Payment attempts, PSP operations, and financial postings (including the Ledger) | Payment operations and financial postings | payment | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | Financial / audit retention may override deletion; scope and terms TBD — OPEN OQ-03. Real card data is not stored (hosted fields / PSP tokenization) | §8.5, bullets 2 and 9; §20, item 3 (financial postings); modules.md data-ownership row 5 |
| Issued tickets and use fact; QR / token (stored as hash only) | Ticket issuance and use | ticketing | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | §8.5, bullets 2 and 7; modules.md data-ownership row 6 (issued tickets and use fact) |
| QR / signing keys and `key_id` metadata; old public keys | Signing and checking already-issued tickets | ticketing | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — ADR-013 | TBD — OPEN OQ-03. Old public keys remain available only for a documented period; the period is TBD — ADR-013 | §8.5, bullet 6; ADR-013 (fenced, not decided) |
| Audit records | Security and legal obligations; accounting audit | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | Accounting audit is not destroyed by profile deletion / anonymization (§8.5, bullet 8); scope and terms TBD — OPEN OQ-03 | §8.5, bullets 2 and 8; §20, item 3 (audit records) |
| Logs and traces (pseudonymized identifiers only) | Correlation using pseudonymized identifiers | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03 | TBD — OPEN OQ-03. Must not contain full email, phone, or name, payment credentials, authorization headers, QR tokens, or PSP secrets | §8.5, bullet 4 |

Non-personal catalog and inventory data (events, venues,
publication prices, seat status and quota, active offers and
sales status) is owned in [modules.md](modules.md) rows 1–3,
but §8.5 and §20 item 3 state no privacy or retention
requirement for it. No rows are added for it here; add rows
only if a source requirement appears.

## Completion rules

The matrix is complete only when all of the following hold:

1. Every `TBD — OPEN OQ-03` cell (legal basis, retention
   period, jurisdiction, deletion / anonymization mechanics,
   exception scope) is decided by `08-security-engineer` and
   the completed matrix is approved for the applicable
   jurisdiction. No cell may be filled by another owner or
   by inference from this template.
2. `OQ-03` stays `Open` until that approval exists. Closing
   `OQ-03` requires the approved completed matrix (or an
   accepted ADR / specification change) recorded in
   [risks.md](risks.md); this template alone does not close
   it.
3. There is no single universal retention term for all data
   (specification §8.5, bullet 3). Each row carries its own
   retention period.
4. The QR-key retention period and the token format remain
   `TBD — ADR-013` until ADR-013 decides them; they are not
   decided by filling this matrix.
5. Owners remain exactly those from the [modules.md](modules.md)
   data-ownership table. A row whose owner is
   `TBD — OPEN OQ-03` must be assigned an owner from that
   table (or the table itself must be corrected by an
   approved decision) before completion.
6. This template alone is not a privacy / retention policy.
   It is a requirements template. A completed, approved
   matrix (and, where required, an accepted ADR) is the
   policy evidence; until then no legal basis, period, or
   jurisdiction is decided anywhere in this repository on
   the basis of this file.

## Verification

Run from the repository root:

- `python tools/check_markdown_links.py` — relative Markdown
  links must resolve (exit code 0).
- A column audit of the matrix table proving that every
  `Legal basis` and every `Retention period` cell is
  `TBD — OPEN OQ-03` (no other value in those columns), and
  that `OQ-03` is referenced in the document. The exact
  commands and observed results are recorded in the task
  handoff for 1.7-13.

No build or test suite exists for this docs-only change; no
test is claimed to pass. The template is verified by the
link check and the column audit above only.
