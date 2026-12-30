# AI Agent Engineering Kit — Orchestrator-Led Kanban

**Project:** Highload Ticket & Event Platform + AI Operations  
**Architecture baseline:** [Technical Specification v2.14](docs/spec/v2_14.md)  
**Canonical task source:** `docs/plan/sprints_v2_14.md`  
**Language:** English

## Operating model

This kit implements an **Orchestrator-led, assignment-based Kanban workflow**.

- Only `00-tech-lead-orchestrator` selects the next top-level item from the sprint plan.
- The Orchestrator selects one top-level item at a time, analyzes and decomposes it, then assigns bounded child tasks to named agents.
- Workers never self-select, claim or pull work from the sprint plan or unassigned Kanban cards.
- The next top-level plan item is not selected until the current parent item is accepted and marked Done, unless the project owner explicitly approves a skip/reorder.
- Parallel work is allowed only among independent child tasks under the same active parent, with frozen contracts and non-overlapping write sets.

The sprint plan owns task order. v2.14 and accepted ADRs own technical requirements. Kanban owns execution status and handoffs. Repository/CI evidence owns implementation truth.

## Contents

```text
AGENTS.md                              # mandatory repository-wide instructions
SPRINT_PLAN_EXECUTION_POLICY.md       # exclusive selection and sequencing rules
KANBAN_BOARD_POLICY.md                 # columns, card fields, permissions and WIP
KANBAN_METRICS.md                      # flow metrics
TOOL_INTEGRATION_GUIDE.md              # provider-neutral setup
SPEC_BASELINE.md                       # v2.14 architecture baseline
applications/**/AGENTS.md              # application-specific instructions
modules/**/AGENTS.md                   # bounded-context instructions
contracts/AGENTS.md                    # contract rules
libs/AGENTS.md                         # shared technical-library rules
infrastructure/AGENTS.md               # infrastructure rules
tests/AGENTS.md                        # testing rules
docs/AGENTS.md                         # documentation rules
agents/<agent-id>/SOUL.md              # 11 canonical agent role files
agents/SOULS_INDEX.md                  # role index
SOULS_ALL.md                           # concatenated convenience copy
guides/AGENT_OPERATING_GUIDE.md        # full operating model
guides/ORCHESTRATOR_RUNBOOK.md         # Agent 00 step-by-step runbook
guides/WORKER_RUNBOOK.md               # worker execution contract
guides/KANBAN_WORKFLOW.md              # lifecycle diagram and states
config/kanban-board.yaml               # provider-neutral board mapping
config/agent-permissions.yaml          # logical permission model
templates/kanban/**                    # parent/child cards and evidence reports
templates/prompts/**                   # system prompts and direct assignment prompt
templates/tasks/**                     # engineering task templates
tools/check_soul_sync.sh               # detect repo<->profile SOUL drift (exit 1 on drift)
tools/sync_souls.sh                    # apply repo -> profile SOUL sync (--dry-run supported)
tools/parse_plan.py                    # parse sprint plan -> tools/plan_manifest.json
tools/plan_en.json                     # English translations for card text (task/block titles + done criteria)
tools/seed_tasks.py                    # seed worktree cards; default granularity = block (one card/PR per block), --granularity task for per-task cards; card text in English via plan_en.json
tools/dispatch_next.py                 # manual-gate dispatch wrapper (shows before/after state)
```

## Installation

1. Copy the kit into the project repository root. Merge with existing repository instructions; do not blindly overwrite project-specific content.
2. Keep the root `AGENTS.md` at repository root.
3. Place each scoped `AGENTS.md` at its corresponding path. Adapt paths only to the actual repository structure without weakening root rules.
4. Configure Agent 00 to load its SOUL, root instructions, the Orchestrator runbook and board policy.
5. Configure each worker to load its own SOUL, root/local instructions and only the assignment card dispatched to it.
6. Configure the Kanban board according to `config/kanban-board.yaml` and `KANBAN_BOARD_POLICY.md`.
7. Verify that the runtime does not expose autonomous task-selection to workers.
8. After any change to `agents/*/SOUL.md`, run `bash tools/check_soul_sync.sh` and apply `bash tools/sync_souls.sh` to propagate canonical SOULs to runtime profiles.

## First-run procedure

1. Agent 00 verifies the repository contains `docs/plan/sprints_v2_14.md` and records the current commit SHA.
2. Agent 00 checks whether a parent task is already active.
3. If none exists, Agent 00 selects only the first incomplete item in source order.
4. Agent 00 creates the parent card, inspects the specification/repository, decomposes the item and dispatches named child assignments.
5. Workers execute only their explicit assignments and submit evidence-rich handoffs.
6. Agent 00 integrates, arranges independent QA, verifies acceptance evidence, obtains required approvals and closes the parent.
7. Agent 00 updates the plan completion marker and only then selects the next item.

## Agent roster

| ID | Role |
|---|---|
| 00 | Tech Lead / Orchestrator |
| 01 | Domain / System Architect |
| 02 | Backend Engineer |
| 03 | Workflow Engineer |
| 04 | Database Engineer |
| 05 | QA / Test Engineer |
| 06 | Code Reviewer (on demand) |
| 07 | Platform / DevOps Engineer |
| 08 | Security Engineer |
| 09 | Performance Engineer |
| 10 | Documentation Agent |

Activate specialists based on the selected item; do not activate everyone automatically.

## Architecture baseline

The kit preserves the v2.14 baseline: Modular Monolith for MVP; API and Worker runtime roles; module-owned persistence; PostgreSQL as authority for inventory and financial operations; Temporal as orchestrator rather than business source of truth; Outbox/Inbox and at-least-once plus idempotency; explicit unknown payment outcomes; Inventory state distinctions; release-stage boundaries; PostgreSQL Testcontainers where database semantics matter; deterministic Temporal Workflows.

The kit does not supersede the approved specification or ADRs. A conflict must be escalated.

## Important limitation

The kit defines operating rules, prompts, templates and provider-neutral configuration. It does not by itself create agent runtimes, permissions, webhooks or automated dispatch. Those must be configured and tested in the chosen agent platform and Kanban tool. See `TOOL_INTEGRATION_GUIDE.md`.
