# Event State Diagram

> Status: design-phase artifact for sprint plan block **1.4**
> (task **1.4-10**). The diagram below is derived from the
> event sales-state list of Technical Specification v2.14
> §3.3, the publication flow of §4.7, the event
> cancellation flow of §4.8, and the close-sales command
> of §3.4.4.1. No Catalog event state machine has been
> implemented yet; this file is not evidence of
> implementation.

## Purpose

Show the lifecycle of one event's sales state — the
Catalog event sales-state machine — from creation
through publication, sale, and closure, so that every
allowed transition, its guard, its initiator, and the
terminality of each state are unambiguous for
implementation. In particular, `ON_SALE` is reached
**only after Inventory confirms** inventory creation,
and `CANCELLED` is the only terminal state.

## Sources

- `docs/plan/sprints_v2_14.md` — block 1.4 (depends on
  block 1.2), task 1.4-10: state diagram of the Event,
  `DRAFT → PUBLISHING → ON_SALE → SALES_CLOSED /
  CANCELLED`; done criterion: transitions and
  initiators are stated.
- [docs/spec/v2_14.md](../spec/v2_14.md) — §3.3
  (Catalog & Event Management Module; the only event
  sales-state definition: `DRAFT → PUBLISHING →
  ON_SALE → SALES_CLOSED` or `CANCELLED`; publication
  is an idempotent Inventory command keyed
  `(eventId, version)`; `ON_SALE` only after Inventory
  confirmation; Catalog is not the source of truth for
  free-ticket counts), §4.7 (publication: (1) the
  organizer starts publication and Catalog sets
  `PUBLISHING`; (2) Catalog sends the seat schema,
  quotas, and offer keyed `(eventId, version)`; (3)
  Inventory creates the inventory with one idempotent
  operation and confirms; (4) Catalog sets `ON_SALE`;
  on failure the command is safely retried), §4.8
  (event cancellation: (1) Catalog records the
  cancellation, Inventory atomically closes sales and
  forbids new hold/allocate, current `HELD` go to safe
  release; (2) unfinished authorize/capture are driven
  to a trustworthy state, unknown capture keeps the
  resource `ALLOCATED`; (3) per-order compensation
  units; (4) buyer notifications; (5) resumable, no
  duplicate refunds), §3.4.4.1 (close-sales command:
  first atomically changes `event_sales_state`, then
  new hold/allocate are rejected; active `HELD` are
  released by separate idempotent commands; `ALLOCATED`
  is not auto-released on an unknown payment result),
  §3.4.6 (publication creates inventory idempotently by
  `(eventId, version)`; a repeated command duplicates
  neither seats nor quotas; after sales close, new
  hold/allocate are rejected).
- [docs/architecture/coding-rules.md](../architecture/coding-rules.md)
  — §1–§2 (PostgreSQL is the inventory authority;
  idempotent processing; unknown outcome is not
  failure; `ALLOCATED` is held until a trustworthy
  result).
- [docs/architecture/risks.md](../architecture/risks.md)
  — no entries are mapped to task 1.4-10 in
  `tools/risks_task_map.json`. Risk-register context
  named here: OQ-06 (refund policy after event
  start/end and handling of already-used tickets —
  open), OQ-01 (peak business load — open), R-01
  (overselling) and R-02 (release on unknown capture /
  late authorize recreating a hold). See
  [Unresolved / deferred](#unresolved--deferred).

## Diagram

One `stateDiagram-v2` with exactly five event sales
states: `DRAFT`, `PUBLISHING`, `ON_SALE`,
`SALES_CLOSED`, and `CANCELLED`. There is one entry
edge (`[*] → DRAFT`) plus seven state-to-state edges.
`CANCELLED` is the **only terminal state**: it has no
outgoing edges. `SALES_CLOSED` is **not terminal** —
its only exit is `SALES_CLOSED → CANCELLED`.
`PUBLISHING` is not terminal and has no failure exit:
a failed publication command is safely retried and the
event stays in `PUBLISHING`. Each edge is labelled
with its trigger and guard; the initiators and guards
are expanded in the [Transition table](#transition-table).

```mermaid
stateDiagram-v2
    state "DRAFT" as DRAFT
    state "PUBLISHING" as PUBLISHING
    state "ON_SALE" as ON_SALE
    state "SALES_CLOSED" as SALES_CLOSED
    state "CANCELLED" as CANCELLED

    [*] --> DRAFT : event created in Catalog
    DRAFT --> PUBLISHING : organizer starts publication, Catalog sets PUBLISHING
    PUBLISHING --> ON_SALE : Inventory confirms inventory creation, Catalog sets ON_SALE
    ON_SALE --> SALES_CLOSED : close-sales command via Catalog to Inventory
    DRAFT --> CANCELLED : Catalog records the cancellation
    PUBLISHING --> CANCELLED : Catalog records the cancellation
    ON_SALE --> CANCELLED : Catalog records the cancellation, sales closed and HELD released
    SALES_CLOSED --> CANCELLED : Catalog records the cancellation
```

## State definitions

Every state below is a value of the event sales state
(§3.3), one event record owned by Catalog. The states
name the event, not the Inventory resource, Booking,
Payment, or Ticket records: the effects of each edge
on those records are stated in the transition table.

| State | Meaning | Terminal? |
|---|---|---|
| `DRAFT` | Event created in Catalog; not yet published. No inventory exists for the event. | No — outgoing: `PUBLISHING` (publication started), `CANCELLED` (cancellation recorded). |
| `PUBLISHING` | Publication started by the organizer; Catalog has sent the seat schema, quotas, and offer to Inventory and is awaiting Inventory confirmation (§4.7 steps 2–3). A failed publication command is safely retried and the event stays in `PUBLISHING`. | No — outgoing: `ON_SALE` (only after Inventory confirmation), `CANCELLED` (cancellation recorded). No failure exit. |
| `ON_SALE` | Inventory confirmed inventory creation and Catalog set `ON_SALE` (§4.7 steps 3–4, §3.3). Sales are open: hold/allocate are accepted. | No — outgoing: `SALES_CLOSED` (close-sales command), `CANCELLED` (cancellation recorded). |
| `SALES_CLOSED` | The close-sales command atomically changed `event_sales_state`; new hold/allocate are rejected (§3.4.4.1). Active `HELD` are released by separate idempotent commands. | **No** — outgoing: `CANCELLED` only. Not terminal. |
| `CANCELLED` | Catalog recorded the cancellation (§4.8 step 1). From `ON_SALE` / `SALES_CLOSED` the §4.8 flow runs (sales closure, `HELD` release, per-order compensation units); from `DRAFT` / `PUBLISHING` there is no inventory or sales to close. | **Yes** — no outgoing edges. |

## Transition table

One row per diagram edge — 8 rows (1 entry row + 7
state-to-state edges), no omissions and no invented
edges. The `[*]` row is an entry trigger, not a
state-to-state transition. The **Initiator** column
states who or what starts each transition; the spec
names a command actor for publication and
cancellation, and names only the close-sales command
(§3.4.4.1) without an actor, so that edge is recorded
as an organizer/admin command — no system actor is
invented.

| From | Initiator | Trigger / command | Guard | To | Notes |
|---|---|---|---|---|---|
| `[*]` | Organizer (Catalog) | Event creation in Catalog | Event record created in Catalog (§3.3). | `DRAFT` | Entry state; the only `[*]` edge. |
| `DRAFT` | Organizer | Publication started | Organizer starts publication; Catalog sets `PUBLISHING` (§4.7 step 1). | `PUBLISHING` | Catalog then sends the seat schema, quotas, and offer keyed `(eventId, version)` to Inventory (§4.7 step 2). |
| `PUBLISHING` | Catalog | Inventory confirmation | Inventory created the inventory with one idempotent operation keyed `(eventId, version)` and confirms the result (§4.7 steps 3–4, §3.3). On failure the command is safely retried and the event stays in `PUBLISHING` (§4.7 step 4). | `ON_SALE` | Guard, not an edge: `PUBLISHING → ON_SALE` without Inventory confirmation is forbidden. A repeat of the same `(eventId, version)` command duplicates neither seats nor quotas (§3.4.6). |
| `ON_SALE` | Organizer / admin command | Close-sales command via Catalog → Inventory | The close-sales command first atomically changes `event_sales_state`; only then are new hold/allocate rejected (§3.4.4.1). | `SALES_CLOSED` | Active `HELD` are released by separate idempotent commands; `ALLOCATED` is not auto-released on an unknown payment result (§3.4.4.1). |
| `DRAFT` | Catalog | Cancellation recorded | Catalog records the cancellation (§4.8 step 1). | `CANCELLED` | No inventory or sales exist to close. Pin decision: see below. |
| `PUBLISHING` | Catalog | Cancellation recorded | Catalog records the cancellation (§4.8 step 1). | `CANCELLED` | No inventory or sales exist to close. Pin decision: see below. |
| `ON_SALE` | Catalog | Cancellation recorded | Catalog records the cancellation; Inventory atomically closes sales, forbids new hold/allocate, and current `HELD` go to safe release (§4.8 step 1). | `CANCELLED` | Triggers the §4.8 flow: unfinished authorize/capture are driven to a trustworthy state (unknown capture keeps the resource `ALLOCATED`); per-order compensation units; buyer notifications; resumable, no duplicate refunds (§4.8 steps 2–5). Pin decision: see below. |
| `SALES_CLOSED` | Catalog | Cancellation recorded | Catalog records the cancellation (§4.8 step 1). | `CANCELLED` | Sales are already closed; the §4.8 flow still applies to unfinished authorize/capture and per-order compensation (§4.8 steps 2–5). Pin decision: see below. |

**Pin decision (not a spec quote).** The spec attaches
`CANCELLED` to the whole chain — "`DRAFT → PUBLISHING
→ ON_SALE → SALES_CLOSED` или `CANCELLED`" (§3.3) —
without enumerating from which states cancellation is
allowed. This diagram fixes `CANCELLED` as reachable
from all four non-terminal states (`DRAFT`,
`PUBLISHING`, `ON_SALE`, `SALES_CLOSED`); from
`DRAFT` / `PUBLISHING` there is no inventory or sales
to close, while from `ON_SALE` / `SALES_CLOSED` the
§4.8 flow applies. The reachability set is a pin
decision of this task, recorded here, not a quotation
from the specification.

## Forbidden transitions

- **`PUBLISHING → DRAFT` is forbidden.** Publication
  does not regress to `DRAFT`; a failed publication
  command is safely retried and the event stays in
  `PUBLISHING` (§4.7 step 4). `PUBLISHING` has no
  failure exit and no `PUBLISH_FAILED` /
  `PUBLISHING_FAILED` state exists.
- **`PUBLISHING → ON_SALE` without Inventory
  confirmation is forbidden (guard, not an edge).**
  `ON_SALE` is set only after Inventory confirms
  inventory creation (§3.3, §4.7 steps 3–4).
- **`ON_SALE → PUBLISHING` and `ON_SALE → DRAFT` are
  forbidden.** Sales do not reopen into publication
  or draft.
- **`SALES_CLOSED → ON_SALE` and `SALES_CLOSED →
  DRAFT` are forbidden.** `SALES_CLOSED` is not
  terminal, but its only exit is `SALES_CLOSED →
  CANCELLED`; closed sales do not reopen.
- **`CANCELLED → *` is forbidden (all).** `CANCELLED`
  is the only terminal state and has no outgoing
  edges (§3.3, §4.8).
- **No edge skips the chain.** `DRAFT → ON_SALE`,
  `DRAFT → SALES_CLOSED`, and `PUBLISHING →
  SALES_CLOSED` are forbidden: the forward chain is
  `DRAFT → PUBLISHING → ON_SALE → SALES_CLOSED`
  (§3.3), and the only exits from the chain are the
  four `→ CANCELLED` edges above.

## Boundary: other machines are not event states

This diagram is the Catalog event sales-state machine
of §3.3 (task 1.4-10). The Inventory
`event_sales_state` mechanics (§3.4.4.1) are
referenced as edge effects, not merged into this
machine; Booking, Payment, PaymentOperation, and
Ticket statuses are other machines. No `ARCHIVED`,
`EXPIRED`, `SUSPENDED`, `PUBLISH_FAILED`, or
`PUBLISHING_FAILED` state exists in this machine; none
is invented here. Catalog is not the source of truth
for free-ticket counts — dynamic availability is
queried from Inventory (§3.3).

## Invariants preserved

- Exactly five states: `DRAFT`, `PUBLISHING`,
  `ON_SALE`, `SALES_CLOSED`, `CANCELLED` (§3.3).
  The forward chain is
  `DRAFT → PUBLISHING → ON_SALE → SALES_CLOSED`;
  `CANCELLED` is reachable from all four
  non-terminal states (pin decision, above).
- `ON_SALE` only after Inventory confirmation;
  publication is an idempotent Inventory command keyed
  `(eventId, version)`, and a repeat duplicates
  neither seats nor quotas (§3.3, §4.7, §3.4.6).
- Close-sales first atomically changes
  `event_sales_state`, then new hold/allocate are
  rejected; active `HELD` are released by separate
  idempotent commands; `ALLOCATED` is not
  auto-released on an unknown payment result
  (§3.4.4.1, coding-rules §1–§2).
- Cancellation from `ON_SALE` / `SALES_CLOSED` runs
  the §4.8 flow: unfinished authorize/capture are
  driven to a trustworthy state, unknown capture keeps
  the resource `ALLOCATED`, compensation is per order
  and resumable with no duplicate refunds (§4.8).
- `CANCELLED` is the only terminal state; unknown
  outcome is not failure (coding-rules §1–§2).
- PostgreSQL remains the authoritative source for
  inventory state; no state in this diagram is derived
  from a cache, workflow history, or message
  projection (coding-rules §1–§2).

## Unresolved / deferred

The diagram-internal decisions (the five-state set,
the seven state-to-state edges, the initiator of each
edge, and the terminality of `CANCELLED` only) are
fixed by §3.3, §4.7, §4.8, and §3.4.4.1, plus the pin
decision recorded above; no diagram-internal deferral
remains. The following open items in
`docs/architecture/risks.md` are **not decided by
this file** and remain OPEN:

- **OQ-06** — refund policy after event start/end and
  handling of already-used tickets. The §4.8 flow
  shown here defers used-ticket handling to the
  approved organizer/event policy (§4.8 step 3).
- **OQ-01** — peak business load: expected concurrent
  visitors, purchases, and traffic distribution across
  events. No load or capacity figure is asserted by
  this diagram.
- **R-01 / R-02** — overselling under contention, and
  release on an unknown capture / late authorize
  recreating an expired hold. This diagram states the
  guards (Inventory confirmation before `ON_SALE`;
  close/cancel keeps `ALLOCATED` until a trustworthy
  result); enforcement evidence is deferred to
  implementation.

No other decisions are deferred by this file, and no
new `OQ-<nn>` is opened by it.

## Verification

Verification was run in the `wt/1.4-10` worktree; the
exact commands and observed results are recorded
below after the checks were executed.

1. Structural check (scratch script, not committed):
   parse the `stateDiagram-v2` block; assert the
   declared states are exactly `DRAFT`, `PUBLISHING`,
   `ON_SALE`, `SALES_CLOSED`, `CANCELLED`, the
   state-to-state edge set is exactly the 7 edges
   above, BFS from `[*]` reaches all 5 states, the
   terminal set is exactly `{CANCELLED}`, `CANCELLED`
   has no outgoing edges, the State definitions
   section lists exactly 5 states, and the transition
   table has exactly 8 rows (1 entry + 7 edges)
   matching the diagram edges with an initiator on
   every row.

   ```bash
   python3 <scratch>/verify_event_state.py docs/diagrams/event-state.md
   ```

   Observed: `declared: ['CANCELLED', 'DRAFT', 'ON_SALE',
   'PUBLISHING', 'SALES_CLOSED']`, `edges (total): 8`,
   `entry: [('[*]', 'DRAFT')]`, `state-to-state:
   [('DRAFT', 'CANCELLED'), ('DRAFT', 'PUBLISHING'),
   ('ON_SALE', 'CANCELLED'), ('ON_SALE', 'SALES_CLOSED'),
   ('PUBLISHING', 'CANCELLED'), ('PUBLISHING', 'ON_SALE'),
   ('SALES_CLOSED', 'CANCELLED')]`, `reachable:
   ['CANCELLED', 'DRAFT', 'ON_SALE', 'PUBLISHING',
   'SALES_CLOSED']`, `terminal set: ['CANCELLED']`,
   `state definitions: ['DRAFT', 'PUBLISHING', 'ON_SALE',
   'SALES_CLOSED', 'CANCELLED']`, `transition table
   rows: 8`, `table edges == diagram edges: True`,
   `RESULT: PASS - 5 states, 7 state-to-state edges + 1
   entry, terminal {CANCELLED}, definitions and table
   match diagram, initiator on every row`, exit `0`.

2. Kroki render of every mermaid block (scratch
   script, not committed; POST with a browser
   `User-Agent` to `https://kroki.io/mermaid/svg`):

   ```bash
   python3 <scratch>/kroki_render.py docs/diagrams/event-state.md
   ```

   Observed: `mermaid blocks: 1`, `block 1: HTTP 200,
   bytes=18940, has <svg: True, states present:
   {'DRAFT': True, 'PUBLISHING': True, 'ON_SALE': True,
   'SALES_CLOSED': True, 'CANCELLED': True}`, `RESULT:
   PASS - all mermaid blocks rendered via Kroki`,
   exit `0`.

3. Markdown link check:

   ```bash
   python3 tools/check_markdown_links.py
   ```

   Observed: `OK: all relative Markdown links resolve`,
   exit `0`.

All three checks were re-run after recording these
results in this section and passed again with the same
output.

No other tests were run: there is no Catalog
state-machine code in this task (diagram only,
block 1.4), so unit/integration/ArchUnit suites are
not applicable and none is claimed as passed.
