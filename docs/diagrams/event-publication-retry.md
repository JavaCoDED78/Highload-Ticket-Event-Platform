# Event Publication with Command Retry — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-13**). The diagram below is derived primarily from
> Technical Specification v2.14 §4.7 (publication) and §3.3
> (event sales states), with supporting rules from §3.4.6
> (first bullet only) and `docs/architecture/coding-rules.md`
> §1–§2 and §4. No implementation code exists; this file is
> not evidence of implementation. Two blocks are drawn, one
> per first-attempt outcome. Done criterion: inventory is
> not duplicated.

## Purpose

Show, from the same precondition — event `DRAFT`, with seat
schema, quotas and offer (with `version`) known to Catalog —
how publication reaches `ON_SALE` when the idempotent
publish command to Inventory is retried. Block A: the first
attempt fails definitively before Inventory commits, so the
retry performs the single inventory creation. Block B: the
first attempt commits but the confirmation is lost
(timeout / unknown outcome), so the retry returns the
original stored confirmation and creates nothing second.
In both blocks the event stays in `PUBLISHING` across the
retry, `ON_SALE` is set only after an Inventory
confirmation, and exactly one inventory-creation effect
occurs. The commit boundaries are unambiguous: one local
transaction per boundary in the owning module (Catalog for
`PUBLISHING` and `ON_SALE`, Inventory for creation). No
transaction spans the Catalog → Inventory call.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on
  blocks 1.3 and 1.4), task 1.5-13: event publication
  with command retry; done criterion: inventory is not
  duplicated.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.7 (primary:
  publication — (1) the organizer starts publication and
  Catalog sets `PUBLISHING`; (2) Catalog sends the seat
  schema, quotas by ticket type and offer keyed
  `(eventId, version)`; (3) Inventory creates the
  inventory with one idempotent operation and confirms
  the result; (4) Catalog sets `ON_SALE`; on failure the
  command is safely retried), §3.3 (the only event
  sales-state definition:
  `DRAFT → PUBLISHING → ON_SALE → SALES_CLOSED` or
  `CANCELLED`; publication is an idempotent Inventory
  command keyed `(eventId, version)`; `ON_SALE` only
  after Inventory confirmation), §3.4.6, first bullet
  only (publication creates inventory idempotently by
  `(eventId, version)`, including ticket-type quotas; a
  repeated command duplicates neither seats nor quotas).
- [docs/diagrams/event-state.md](event-state.md) — the
  Event state machine (1.4-10): `PUBLISHING → ON_SALE`
  only after Inventory confirmation; a failed publication
  command is safely retried and the event stays in
  `PUBLISHING`; `PUBLISHING → DRAFT` is forbidden.
- `docs/architecture/coding-rules.md` — §1–§2
  (PostgreSQL is the authoritative source; idempotent
  processing — same key + same payload returns the
  original result; unknown outcome is not failure),
  §4 (local transactions only; no transaction across a
  call).
- `docs/architecture/risks.md` — no register entry is
  mapped for 1.5-13 in `tools/risks_task_map.json`
  (unmapped). Offer-version / publication semantics
  beyond the `(eventId, version)` key are pending
  ADR-009 (task 3.1-02); see
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per first-attempt
outcome. Both blocks declare exactly 3 participants, in
order: `Organizer`, `Catalog`, `Inventory`. No other
participant is declared or auto-created in either block.
§4.7 names no other actor for publication, so none is
invented. Both blocks use an enlarged 18px font via the
top-level `fontSize` in the `%%{init}%%` directive, as
the first line, followed by `sequenceDiagram`. `Note`
texts carry only the key fact and stay at or under 140
characters (full line, indent included); exhaustive
detail stays in the Message order and Commit boundaries
tables below. There is no `alt` / `else` and no
`activate` / `deactivate` in either block. No
transaction spans any message.

### Block A — first attempt fails before Inventory commits

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Organizer
    participant Catalog
    participant Inventory

    Note over Catalog: Precondition - event DRAFT, seat schema, quotas and offer known to Catalog
    Organizer->>Catalog: start publication (eventId)
    Note over Catalog: Commit boundary - ONE local Catalog transaction, set PUBLISHING
    Catalog->>Inventory: publish (eventId, version) - seat schema, quotas, offer
    Note over Inventory: First attempt failed definitively, no commit, no inventory created
    Note over Catalog: Stays PUBLISHING across retry, no regression to DRAFT
    Catalog->>Inventory: retry publish (eventId, version) - same seat schema, quotas, offer
    Note over Inventory: Commit boundary - ONE local Inventory transaction, create inventory once
    Inventory-->>Catalog: confirmation (eventId, version) - inventory created
    Note over Catalog: Commit boundary - ONE local Catalog transaction, set ON_SALE
    Note over Catalog: Different version is a different command, not a retry
```

### Block B — first attempt commits, confirmation lost

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant Organizer
    participant Catalog
    participant Inventory

    Note over Catalog: Precondition - event DRAFT, seat schema, quotas and offer known to Catalog
    Organizer->>Catalog: start publication (eventId)
    Note over Catalog: Commit boundary - ONE local Catalog transaction, set PUBLISHING
    Catalog->>Inventory: publish (eventId, version) - seat schema, quotas, offer
    Note over Inventory: Commit boundary - ONE local Inventory transaction, create inventory once
    Note over Catalog: Confirmation lost, unknown outcome, stays PUBLISHING, no assumption made
    Catalog->>Inventory: retry publish (eventId, version) - same seat schema, quotas, offer
    Inventory-->>Catalog: confirmation (original stored result, eventId, version) - no second creation
    Note over Catalog: Commit boundary - ONE local Catalog transaction, set ON_SALE
    Note over Catalog: Different version is a different command, not a retry
```

## Message order

One row per numbered step of each block, in execution
order. `Note` rows are marked as `Note`. Operation IDs
shown in a step are the IDs labelled on that message or
`Note`.

### Block A — first attempt fails before Inventory commits

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Catalog) | Precondition: event `DRAFT`; seat schema, quotas and offer (with `version`) known to Catalog (§4.7 steps 1–2) | `eventId`, `version`. |
| 2 | Organizer → Catalog | `start publication` (§4.7 step 1) | `eventId`. |
| 3 | — (`Note` over Catalog) | Commit boundary (a): ONE local Catalog transaction, set `PUBLISHING` (§4.7 step 1) | `eventId`. |
| 4 | Catalog → Inventory | `publish` — seat schema, quotas by ticket type and offer, key `(eventId, version)` (§4.7 step 2, §3.3) | `eventId`, `version`. |
| 5 | — (`Note` over Inventory) | First attempt fails definitively: Inventory did not commit creation; no inventory was created | `eventId`, `version`. |
| 6 | — (`Note` over Catalog) | Catalog stays in `PUBLISHING` across the retry; no regression to `DRAFT` (§4.7 step 4, §3.3) | `eventId`. |
| 7 | Catalog → Inventory | `retry publish` — the SAME command: identical key `(eventId, version)` and identical payload (§4.7 step 4) | `eventId`, `version`. |
| 8 | — (`Note` over Inventory) | Commit boundary (b): ONE local Inventory transaction, create the inventory once, idempotent by `(eventId, version)`, result stored (§4.7 step 3, §3.4.6) | `eventId`, `version`. |
| 9 | Inventory → Catalog | `confirmation` — inventory created, the single creation effect (§4.7 step 3) | `eventId`, `version`. |
| 10 | — (`Note` over Catalog) | Commit boundary (c): ONE local Catalog transaction, set `ON_SALE` — only after step 9 (§4.7 step 4, §3.3) | `eventId`. |
| 11 | — (`Note` over Catalog) | A different `version` is a different command, not a retry (prose only; no version change is drawn) | `version`. |

Block A draws exactly 4 messages and 7 `Note`s. Exactly
two publish commands (steps 4 and 7), both keyed
`(eventId, version)` with the same payload; exactly one
inventory-creation effect (step 8). `ON_SALE` (step 10)
comes strictly after the confirmation (step 9).

### Block B — first attempt commits, confirmation lost

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Catalog) | Precondition: same as Block A step 1 — event `DRAFT`; seat schema, quotas and offer (with `version`) known to Catalog | `eventId`, `version`. |
| 2 | Organizer → Catalog | `start publication` (§4.7 step 1) | `eventId`. |
| 3 | — (`Note` over Catalog) | Commit boundary (a): ONE local Catalog transaction, set `PUBLISHING` (§4.7 step 1) | `eventId`. |
| 4 | Catalog → Inventory | `publish` — seat schema, quotas by ticket type and offer, key `(eventId, version)` (§4.7 step 2, §3.3) | `eventId`, `version`. |
| 5 | — (`Note` over Inventory) | Commit boundary (b): ONE local Inventory transaction, create the inventory once, idempotent by `(eventId, version)`, result stored (§4.7 step 3, §3.4.6) | `eventId`, `version`. |
| 6 | — (`Note` over Catalog) | Confirmation response lost (timeout / unknown outcome): Catalog receives no trustworthy result and stays in `PUBLISHING`; no state change on assumption, nothing released or undone | `eventId`. |
| 7 | Catalog → Inventory | `retry publish` — the SAME command: identical key `(eventId, version)` and identical payload (§4.7 step 4) | `eventId`, `version`. |
| 8 | Inventory → Catalog | `confirmation` — the ORIGINAL stored result for the key (same key + same payload returns the original result); no second creation (§3.4.6, coding-rules §1–§2) | `eventId`, `version`. |
| 9 | — (`Note` over Catalog) | Commit boundary (c): ONE local Catalog transaction, set `ON_SALE` — only after step 8 (§4.7 step 4, §3.3) | `eventId`. |
| 10 | — (`Note` over Catalog) | A different `version` is a different command, not a retry (prose only; no version change is drawn) | `version`. |

Block B draws exactly 4 messages and 6 `Note`s. Exactly
two publish commands (steps 4 and 7), both keyed
`(eventId, version)` with the same payload; exactly one
inventory-creation effect (step 5). Step 8 returns the
stored result only — it is not a second creation.
`ON_SALE` (step 9) comes strictly after the confirmation
(step 8).

## Commit boundaries

Each boundary is a local transaction in the owning
module. No transaction spans the Catalog → Inventory
call. Recording that a confirmation was lost (Block B
step 6) creates no new effect operation.

| Boundary | Block | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Catalog sets `PUBLISHING` | A, B | Catalog | ONE local transaction: `DRAFT → PUBLISHING` (§4.7 step 1) | `Note` over `Catalog` at step 3 in both blocks. |
| (b) Inventory creates inventory | A, B | Inventory | ONE local transaction: create inventory idempotently by `(eventId, version)`, including ticket-type quotas; result stored (§4.7 step 3, §3.4.6) | `Note` over `Inventory` at Block A step 8 and Block B step 5. |
| (c) Catalog sets `ON_SALE` | A, B | Catalog | ONE local transaction: `PUBLISHING → ON_SALE`, only after Inventory confirmation (§4.7 step 4, §3.3) | `Note` over `Catalog` at Block A step 10 and Block B step 9. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §4.7, §3.4.6, §3.3.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Catalog sets `PUBLISHING` | After the Catalog commit, before `publish` reaches Inventory (step 4). | Catalog re-issues `publish` with the same key `(eventId, version)` and identical payload; Catalog stays in `PUBLISHING` across the retry and does not regress to `DRAFT`. | Exactly one `DRAFT → PUBLISHING` transition; a crash before this commit leaves the event `DRAFT` with no durable intent, so the organizer retries `start publication`. |
| (b) Inventory creates inventory | After the Inventory commit, before the confirmation reaches Catalog (Block A step 9, Block B step 8). | Catalog retries `publish` with the same key `(eventId, version)` and identical payload; Inventory returns the original stored result for the key and creates nothing second. | Exactly one inventory-creation effect; `ON_SALE` is written only after the confirmation, never on assumption. |
| (c) Catalog sets `ON_SALE` | After the Catalog commit, before any further organizer action. | A retry `publish` with the same key returns the original stored result; Catalog serves the durable `ON_SALE` state and does not regress. | `ON_SALE` is written once, only after Inventory confirmation; a different `version` is a different command, not a retry. |
## Invariants preserved

- Exactly two publish commands per block, both carrying
  the same `(eventId, version)` key and identical
  payload; exactly ONE inventory-creation effect per
  block. A repeated command duplicates neither seats nor
  quotas (§3.4.6, §4.7).
- `ON_SALE` appears only after an Inventory confirmation
  message, in both blocks; zero `ON_SALE` before
  confirmation (§3.3, §4.7).
- The event stays in `PUBLISHING` across the retry; no
  `PUBLISHING → DRAFT` edge or message exists in either
  block (§4.7 step 4, event-state 1.4-10).
- The retry reuses the same key and payload. A different
  `version` is a different command (noted in prose only;
  no version change is drawn).
- Block B: unknown outcome is not failure. While the
  confirmation is lost, Catalog makes no state change on
  assumption and releases/undoes nothing; the retry
  returns the original stored result (coding-rules §1–§2).
- No direct edge from `Organizer` to `Inventory` exists;
  the only Catalog → Inventory messages are the two
  publish commands.
- Each boundary is a local transaction in the owning
  module; no transaction spans the Catalog → Inventory
  call (coding-rules §4). PostgreSQL remains the
  authoritative source for inventory state.

## Unresolved / deferred

This diagram decides nothing that is still open. No
register entry is mapped for 1.5-13 in
`tools/risks_task_map.json`; no `OQ-<nn>` is decided or
opened by this file.

- Offer-version / publication semantics beyond the
  `(eventId, version)` key (offer versioning, inventory
  initialization, quota change) are pending **ADR-009**
  (task **3.1-02**). Cited, not decided: this diagram
  uses only the key `(eventId, version)` and states
  that a different `version` is a different command; it
  invents no version rules.
- Fenced to sibling tasks, not drawn here: event
  cancellation / resume with checkpoints (1.5-14);
  quota increase/decrease and new offer price version
  (§3.4.6 other bullets); close-sales / `SALES_CLOSED`
  and `CANCELLED` from `PUBLISHING` (§3.3, §3.4.4.1);
  recovery after a crash at each commit boundary: see
  [Recovery paths](#recovery-paths). No messages are invented for these fences.

## Verification

Verification was run in the `wt/1.5-13` worktree for
this task (1.5-13, new file only). The exact commands
and observed results are recorded below after the
checks were executed.

1. Structural check plus Kroki render (scratch script,
   not committed), POSTing both fenced `mermaid` blocks
   to `https://kroki.io/mermaid/svg` with a browser
   `User-Agent`:

   ```bash
   python3 <scratch>/verify_1513.py docs/diagrams/event-publication-retry.md
   ```

   Observed: `mermaid blocks: 2`. Block 1
   `declared=['Organizer', 'Catalog', 'Inventory']`,
   `used=['Catalog', 'Inventory', 'Organizer']`,
   `messages=4`, `publish commands=2` (both carrying
   `(eventId, version)`), `creation notes=1`, `confirm
   line=14 ON_SALE lines=[15]`, `notes=7
   note_lengths=[97, 86, 91, 76, 97, 83, 76]`; `Kroki
   block 1: HTTP 200, bytes=28172, has <svg: True`,
   `present Organizer/Catalog/Inventory/publish/
   confirmation/PUBLISHING/ON_SALE: True`. Block 2
   `declared=['Organizer', 'Catalog', 'Inventory']`,
   `used=['Catalog', 'Inventory', 'Organizer']`,
   `messages=4`, `publish commands=2` (both carrying
   `(eventId, version)`), `creation notes=1`, `confirm
   line=13 ON_SALE lines=[14]`, `notes=6
   note_lengths=[97, 86, 97, 95, 83, 76]`; `Kroki
   block 2: HTTP 200, bytes=27762, has <svg: True`,
   `present Organizer/Catalog/Inventory/publish/
   confirmation/PUBLISHING/ON_SALE: True`. `RESULT:
   PASS`; `KROKI: PASS`; exit `0`. Message-order rows:
   11 (Block A) + 10 (Block B) = 21; commit-boundary
   rows: 3.

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All checks were re-run after recording these results in
this section and passed again with the same output.

No other tests were run: there is no Catalog / Inventory
code in this task (diagram only, block 1.5), so unit /
integration / ArchUnit suites are not applicable and
none is claimed as passed.
