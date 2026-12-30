# Kanban Tool Integration Guide

This kit is tool-agnostic. Configure the selected Kanban product to preserve the workflow and permissions below.

## Required capabilities

1. Parent/child cards or an equivalent relation.
2. Custom fields for plan reference, primary owner, dependencies, allowed paths, source version and acceptance state.
3. Status transition history and timestamps.
4. Comments or linked artifacts for handoffs, QA evidence and review findings.
5. Notifications to the specifically assigned agent.
6. Permissions or an enforceable convention that prevents workers from self-assigning unowned work.
7. Search/filter for active parent, owner, blocked cards and aging cards.
8. API/webhook support if dispatch and status automation will be implemented.

## Minimal board setup

Create the columns in `KANBAN_BOARD_POLICY.md`. Keep the sprint plan as the backlog authority; do not bulk-import all future tasks unless there is a clear reason and the imported cards are read-only/unclaimable by workers.

Use a single board for the current active parent and its child assignments. If the platform requires a backlog view, make the plan mirror read-only and ensure workers cannot claim from it.

## Assignment automation

The safe automation sequence is:

1. Orchestrator selects the next source-plan item.
2. Orchestrator creates/updates the parent card.
3. Orchestrator creates child cards with bounded scope.
4. Orchestrator assigns a named agent to each child card.
5. The integration sends only that agent the assignment context.
6. The worker reports progress, handoff or blocker on its own card.
7. Orchestrator checks the handoff, coordinates integration and explicitly dispatches QA (independent review on demand).
8. Orchestrator closes the parent and updates the source plan marker after DoD.

Never implement an automation that lets workers query the plan, list unassigned tasks and claim one.

## Permission fallback

If the board tool cannot enforce roles:

- disable public self-assignment where possible;
- instruct each worker that only a direct dispatch from `00-tech-lead-orchestrator` authorizes work;
- record dispatch IDs in the card;
- have the Orchestrator reject unassigned commits/changes;
- audit transitions during every Orchestrator cycle (in this repository: `tools/audit_permissions.py` replays board events against `config/agent-permissions.yaml` and posts the report on the parent card).

## Repository integration

The canonical plan path is `docs/plan/sprints_v2_14.md`. The Orchestrator should verify that the file exists in the checked-out repository and record the Git commit SHA used for selection. Do not assume local paths or line numbers remain stable across branches; store the source text/heading and commit reference as well.

The kit does not assume Jira, GitHub Projects, Linear, Trello or any specific vendor. Map the statuses and fields to the chosen provider without changing the authority model.
