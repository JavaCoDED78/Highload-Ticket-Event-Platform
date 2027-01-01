# Ticket Validation by Two Scanners — Sequence Diagram

> Status: design-phase artifact for sprint plan block **1.5**
> (task **1.5-15**). The diagram below is derived primarily from
> Technical Specification v2.14 §4.6 (ticket validation) and
> §3.7 (issuance and validation), with supporting rules from
> §5.4 and §11.2 scenario 11, and `docs/architecture/coding-rules.md`
> §1–§2 and §4. No implementation code exists; this file is not
> evidence of implementation. Two blocks are drawn, one per winner.
> The winner is decided by commit order only — there is no fixed
> priority; Scanner A is not privileged. Done criterion: a single
> `ACCEPTED`.

## Purpose

Show, from the same precondition — ticket `ISSUED`, Booking
`CONFIRMED`, capture succeeded, issuance complete, and both
scanners presenting the same ticket token for the same ticket,
each with its own `gateId`/`deviceId` — how two concurrent
validation attempts are arbitrated by the Ticketing conditional
atomic transition. Block A: Scanner A validates first and
commits (`ISSUED -> USED`), so Scanner B's later request gets
`ALREADY_USED`. Block B: Scanner B validates first and commits,
so Scanner A's later request gets `ALREADY_USED`. The diagram
makes the commit boundary unambiguous: one local transaction
per boundary in the owning module (Ticketing). The loser's
request changes no state and creates no second boundary. No
transaction spans any message.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.5 (depends on blocks
  1.3 and 1.4), task 1.5-15: ticket validation by two scanners;
  done criterion: a single `ACCEPTED`.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §4.6 (primary:
  validation — the scanner sends the ticket token with
  `gateId`/`deviceId`; Ticketing verifies authenticity and
  state; conditional atomic `ISSUED -> USED`; `ACCEPTED` only
  to the winning request; a repeat or concurrent request gets
  `ALREADY_USED` or another domain refusal; the result is
  audited and published for analytics), §3.7 (issuance and
  validation: unique `ticketId`, stable `ticketIssuanceId`;
  atomic `ISSUED -> USED`; at most one successful transition
  under concurrent checks on several devices; audit of time,
  `gateId`/`deviceId` and result; offline turnstile mode is
  NOT in MVP), §5.4 (the only Ticket status list: `ISSUED`,
  `USED`, `CANCELLED`, `REFUNDED`; `ISSUED -> USED` is a
  one-time operation), §11.2 scenario 11 (one QR scanned on
  several devices — at most one `ACCEPTED`).
- [docs/diagrams/ticket-state.md](ticket-state.md) — the
  Ticket state machine (1.4-09): `USED` is terminal.
- [docs/diagrams/refund-vs-validation.md](refund-vs-validation.md)
  — the competing-exit format (1.5-12): the same conditional
  atomic `ISSUED -> USED` guard arbitrates validation against
  refund annulment.
- `docs/architecture/coding-rules.md` — §1–§2 (PostgreSQL is
  the authoritative source; `ISSUED -> USED` at most once
  including under concurrent scans; at-least-once delivery
  with idempotent processing — a repeated request must not
  repeat its business effect), §4 (local transactions only;
  no transaction across a call).
- `docs/architecture/risks.md` — no register entry is mapped
  for 1.5-15 in `tools/risks_task_map.json` (unmapped).
  Related entries `OPEN — OQ-09` and `R-04` are cited, not
  decided, in
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

Two `sequenceDiagram` blocks, one per winner. Each block
declares exactly 3 participants, in order: `ScannerA`,
`ScannerB`, `Ticketing`. No other participant is declared or
auto-created in either block. Both blocks use an enlarged 18px
font via the top-level `fontSize` in the `%%{init}%%`
directive, as the first line, followed by `sequenceDiagram`.
`Note` texts carry only the key fact and stay at or under 140
characters (full line, indent included); exhaustive detail
stays in the Message order and Commit boundaries tables
below. There is no `alt` / `else` and no `activate` /
`deactivate` in either block. No transaction spans any
message.

### Block A — Scanner A wins

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant ScannerA
    participant ScannerB
    participant Ticketing

    Note over Ticketing: Precondition - ISSUED, Booking CONFIRMED, capture succeeded, issuance complete, same token
    ScannerA->>Ticketing: validate (ticket token, gateId, deviceId, ticketId)
    Note over Ticketing: Commit boundary - ONE local Ticketing transaction, conditional atomic ISSUED to USED
    Ticketing-->>ScannerA: ACCEPTED (ticketId)
    ScannerB->>Ticketing: validate (ticket token, gateId, deviceId, ticketId)
    Ticketing-->>ScannerB: ALREADY_USED (ticketId)
    Note over Ticketing: Both attempts audited (time, gateId, deviceId, result), published for analytics, USED terminal
```

### Block B — Scanner B wins

```mermaid
%%{init: {"fontSize": 18}}%%
sequenceDiagram
    participant ScannerA
    participant ScannerB
    participant Ticketing

    Note over Ticketing: Precondition - ISSUED, Booking CONFIRMED, capture succeeded, issuance complete, same token
    ScannerB->>Ticketing: validate (ticket token, gateId, deviceId, ticketId)
    Note over Ticketing: Commit boundary - ONE local Ticketing transaction, conditional atomic ISSUED to USED
    Ticketing-->>ScannerB: ACCEPTED (ticketId)
    ScannerA->>Ticketing: validate (ticket token, gateId, deviceId, ticketId)
    Ticketing-->>ScannerA: ALREADY_USED (ticketId)
    Note over Ticketing: Both attempts audited (time, gateId, deviceId, result), published for analytics, USED terminal
```

## Message order

One row per numbered step of each block, in execution order.
`Note` rows are marked as `Note`. Operation IDs shown in a
step are the IDs labelled on that message or `Note`. No
stable operation ID for validation exists in §4.6/§3.7, so
messages carry `ticketId` only.

### Block A — Scanner A wins

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Ticketing) | Precondition: ticket `ISSUED`, Booking `CONFIRMED`, capture succeeded, issuance complete; both scanners present the same ticket token for the same ticket, each with its own `gateId`/`deviceId`. Winner = commit order only | `ticketId`, `gateId`, `deviceId`. |
| 2 | ScannerA → Ticketing | `validate` — ticket token with Scanner A's own `gateId`/`deviceId` (§4.6) | `ticketId`, `gateId`, `deviceId`. |
| 3 | — (`Note` over Ticketing) | Commit boundary: ONE local Ticketing transaction, conditional atomic `ISSUED -> USED`. The second request's guard (`ISSUED`) now fails | `ticketId`. |
| 4 | Ticketing → ScannerA | `ACCEPTED` — only the winner (§4.6) | `ticketId`. |
| 5 | ScannerB → Ticketing | `validate` — the same ticket token, with Scanner B's own `gateId`/`deviceId` (§4.6) | `ticketId`, `gateId`, `deviceId`. |
| 6 | Ticketing → ScannerB | `ALREADY_USED` — the loser changes no state and creates no second boundary (§4.6) | `ticketId`. |
| 7 | — (`Note` over Ticketing) | Both attempts audited (time, `gateId`, `deviceId`, result) and published for analytics (§4.6 step 6, §3.7); `USED` is terminal (§5.4) | `ticketId`, `gateId`, `deviceId`. |

Block A draws exactly 4 messages and 3 `Note`s. Exactly one
`ACCEPTED`, to the first request only; exactly two `validate`
requests and exactly two responses. There is no message
between the scanners.

### Block B — Scanner B wins

| # | From → To | Message | Operation IDs / state |
|---|---|---|---|
| 1 | — (`Note` over Ticketing) | Precondition: same as Block A step 1 — ticket `ISSUED`, Booking `CONFIRMED`, capture succeeded, issuance complete; both scanners present the same ticket token, each with its own `gateId`/`deviceId`. Winner = commit order only | `ticketId`, `gateId`, `deviceId`. |
| 2 | ScannerB → Ticketing | `validate` — ticket token with Scanner B's own `gateId`/`deviceId` (§4.6) | `ticketId`, `gateId`, `deviceId`. |
| 3 | — (`Note` over Ticketing) | Commit boundary: ONE local Ticketing transaction, conditional atomic `ISSUED -> USED`. The second request's guard (`ISSUED`) now fails | `ticketId`. |
| 4 | Ticketing → ScannerB | `ACCEPTED` — only the winner (§4.6) | `ticketId`. |
| 5 | ScannerA → Ticketing | `validate` — the same ticket token, with Scanner A's own `gateId`/`deviceId` (§4.6) | `ticketId`, `gateId`, `deviceId`. |
| 6 | Ticketing → ScannerA | `ALREADY_USED` — the loser changes no state and creates no second boundary (§4.6) | `ticketId`. |
| 7 | — (`Note` over Ticketing) | Both attempts audited (time, `gateId`, `deviceId`, result) and published for analytics (§4.6 step 6, §3.7); `USED` is terminal (§5.4) | `ticketId`, `gateId`, `deviceId`. |

Block B draws exactly 4 messages and 3 `Note`s. Exactly one
`ACCEPTED`, to the first request only; exactly two `validate`
requests and exactly two responses. The commit-boundary
`Note` sits after Scanner B's request only. There is no
message between the scanners.

## Commit boundaries

Each boundary is a local transaction in the owning module
(Ticketing). No transaction spans any message. Each block
draws exactly 1 boundary — the winner's validation
transaction. The loser's request changes no state and creates
no second boundary.

| Boundary | Block | Owner | Committed atomically | Diagram mark |
|---|---|---|---|---|
| (a) Ticketing validation transaction | A | Ticketing | ONE local transaction, conditional atomic `ISSUED -> USED`; only the first request gets `ACCEPTED` (§4.6, §3.7) | `Note` over `Ticketing` at Block A step 3. |
| (a) Ticketing validation transaction | B | Ticketing | ONE local transaction, conditional atomic `ISSUED -> USED`; only the first request gets `ACCEPTED` (§4.6, §3.7) | `Note` over `Ticketing` at Block B step 3. |

## Recovery paths

General rule: a crash after a local commit leaves the durable record as the recovery source, and the next step is re-driven from that record (Dispatcher lease takeover, Temporal replay from history, relay re-poll, sweeper re-check, or status inquiry); a crash before any commit leaves no durable intent, so the caller safely retries with the same stable identity and no duplicate effect occurs. Sections cited: §4.6, §3.7.

| Boundary | Crash point | Recovery actor / mechanism | Result / guarantee |
|---|---|---|---|
| (a) Ticketing validation transaction (Block A) | After the Ticketing commit, before the `ACCEPTED` reply to Scanner A (Block A step 4). | Ticketing serves the durable `USED` state; the second scanner's `validate` is answered `ALREADY_USED`, changes no state and creates no second boundary. Both attempts are audited with `gateId` / `deviceId`. | Exactly one `ISSUED → USED` transition; `ACCEPTED` only to the first request. A crash before the commit leaves the ticket `ISSUED`, so the retry races again and the winner is decided by commit order only. |
| (a) Ticketing validation transaction (Block B) | After the Ticketing commit, before the `ACCEPTED` reply to Scanner B (Block B step 4). | Ticketing serves the durable `USED` state; the second scanner's `validate` is answered `ALREADY_USED`, changes no state and creates no second boundary. Both attempts are audited with `gateId` / `deviceId`. | Exactly one `ISSUED → USED` transition; `ACCEPTED` only to the first request. A crash before the commit leaves the ticket `ISSUED`, so the retry races again and the winner is decided by commit order only. |
## Invariants preserved

- At most one successful `ISSUED -> USED` transition per
  ticket, including under concurrent checks on several
  devices (§3.7, §5.4, §11.2 scenario 11); the winner is
  decided by commit order only, with no fixed priority.
- `ACCEPTED` goes only to the winning request; a repeat or
  concurrent request gets `ALREADY_USED` (§4.6). A single
  `ACCEPTED` per race is the done criterion of 1.5-15.
- Each validation attempt is audited (time, `gateId`,
  `deviceId`, result) and the result is published for
  analytics (§4.6 step 6, §3.7). Audit/publication is
  `Note` text only; no analytics participant is drawn.
- `USED` is terminal (§5.4).
- Each boundary is a local transaction in the owning module;
  no transaction spans a message (coding-rules §4).
- No forbidden edge exists: there is no message between the
  scanners, and no other participant is drawn.

## Unresolved / deferred

This diagram decides nothing that is still open. No register
entry is mapped for 1.5-15 in `tools/risks_task_map.json`.
The following are cited only; their owners and closing gates
are in `docs/architecture/risks.md`.

- `OPEN — OQ-09` — target Ticket Validation profile:
  scanners at gates, number of gates, offline requirements.
  Cited, not decided: the diagram assumes the §4.6 validation
  shape (scanner token + `gateId`/`deviceId`, atomic
  `ISSUED -> USED`); the profile itself is not decided here.
  Offline turnstile mode is not in MVP (§3.7) and is not
  drawn.
- `R-04` — duplicate active ticket for one unit/seat, or a
  ticket used more than once under concurrent scans. Cited,
  not decided: the diagram states the invariant (at most one
  `ISSUED -> USED` transition; `ACCEPTED` only to the
  winner); the enforcement evidence is deferred to Ticketing
  implementation — no Ticketing code exists.
- Fenced to sibling tasks, not drawn here: refund vs
  validation (1.5-12); crash recovery at each commit boundary: see
  [Recovery paths](#recovery-paths). No messages are invented for these
  fences.

## Verification

Verification was run in the `wt/1.5-15` worktree for this
task (1.5-15, new file only). The exact commands and observed
results are recorded below.

1. Structural check plus Kroki render (scratch script, not
   committed), POSTing both fenced `mermaid` blocks to
   `https://kroki.io/mermaid/svg` with a browser `User-Agent`:

   ```bash
   python3 <scratch>/verify_1515.py docs/diagrams/ticket-validation-two-scanners.md
   ```

   Observed: `mermaid blocks: 2`. Block 1
   `declared=['ScannerA', 'ScannerB', 'Ticketing']`,
   `used=['ScannerA', 'ScannerB', 'Ticketing']`,
   `messages=4 notes=3 note_lengths=[115, 109, 119]` (all
   <= 140); `Block 1: PASS (commit@8 < ACCEPTED@9 <
   ALREADY_USED@11)`. Block 2
   `declared=['ScannerA', 'ScannerB', 'Ticketing']`,
   `used=['ScannerA', 'ScannerB', 'Ticketing']`,
   `messages=4 notes=3 note_lengths=[115, 109, 119]` (all
   <= 140); `Block 2: PASS (commit@8 < ACCEPTED@9 <
   ALREADY_USED@11)`. `Kroki block 1: HTTP 200, bytes=26541,
   has <svg: True`, all of `ScannerA`, `ScannerB`,
   `Ticketing`, `validate`, `ACCEPTED`, `ALREADY_USED`
   present; `Kroki block 2: HTTP 200, bytes=26541, has
   <svg: True`, same labels present; `KROKI: PASS`;
   `RESULT: PASS`; exit `0`. Message-order rows: 7 (Block A)
   + 7 (Block B) = 14; commit-boundary rows: 2.

2. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`, exit
   `0`.

All checks were re-run after recording these results in this
section and passed again with the same output.

No other tests were run: there is no Ticketing code in this
task (diagram only, block 1.5), so unit / integration /
ArchUnit suites are not applicable and none is claimed as
passed.
