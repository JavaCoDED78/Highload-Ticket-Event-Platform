#!/usr/bin/env python3
"""Seed Kanban cards for sprint-plan work.

Default granularity is BLOCK: one worktree card per plan block (the plan
defines a block as "one PR or several small ones"; tasks inside a block run
top-down). Per-task cards add ceremony overhead across 810 atomic tasks, so
task-level seeding is opt-in via --granularity task.

Creates worktree cards via the Hermes Kanban CLI (tool-API cards have no
branch and are non-spawnable), specifies them out of triage, and subscribes
the current chat for notifications.

Project policy (commit 1441359): no mandatory agent-review gate. The worker
submits handoff with request-review; the Orchestrator verifies the diff and
evidence before integration and PR. Tasks flagged 🔍 additionally require
the project owner's line-by-line review recorded on the card before Done.

Usage:
    python tools/seed_tasks.py --block 1.1 --assignee documentation-agent
    python tools/seed_tasks.py --block 3.5 --block 3.6 --assignee X
    python tools/seed_tasks.py --granularity task --task 1.1-01 --assignee X
    python tools/seed_tasks.py --block 1.1 --assignee X --dry-run

Requirements:
    - tools/plan_manifest.json (regenerated automatically if missing/stale)
    - dispatch gate stays manual (kanban.dispatch_in_gateway=false); this
      script never dispatches. Use `hermes kanban dispatch --max 1`.
"""

import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = TOOLS_DIR / "plan_manifest.json"
PLAN_PATH = REPO_ROOT / "docs" / "plan" / "sprints_v2_14.md"
TRANSLATIONS_PATH = TOOLS_DIR / "plan_en.json"
RISKS_TASK_MAP_PATH = TOOLS_DIR / "risks_task_map.json"

_translations: dict = {}
_risks_task_map: dict | None = None


def load_translations() -> dict:
    """Load English translations for card text (tools/plan_en.json)."""
    global _translations
    if not _translations and TRANSLATIONS_PATH.exists():
        _translations = json.loads(TRANSLATIONS_PATH.read_text(encoding="utf-8"))
    return _translations


def load_risks_task_map() -> dict:
    """Load the task -> register-entry map (tools/risks_task_map.json).

    Returns the ``tasks`` mapping (task ID -> list of entry IDs). A
    missing file returns ``{}``; malformed JSON prints a WARN to
    stderr and returns ``{}``. The result is cached.
    """
    global _risks_task_map
    if _risks_task_map is not None:
        return _risks_task_map
    if not RISKS_TASK_MAP_PATH.exists():
        _risks_task_map = {}
        return _risks_task_map
    try:
        data = json.loads(RISKS_TASK_MAP_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"WARN: could not load {RISKS_TASK_MAP_PATH}: {exc}; "
              f"no register entries will be injected", file=sys.stderr)
        _risks_task_map = {}
        return _risks_task_map
    tasks = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(tasks, dict):
        print(f"WARN: {RISKS_TASK_MAP_PATH} has no 'tasks' object; "
              f"no register entries will be injected", file=sys.stderr)
        _risks_task_map = {}
        return _risks_task_map
    _risks_task_map = tasks
    return _risks_task_map


def _entry_sort_key(entry_id: str) -> tuple[str, int, str]:
    prefix, _, digits = entry_id.partition("-")
    try:
        number = int(digits)
    except ValueError:
        number = 0
    return (prefix, number, entry_id)


def related_entries_section(task_ids: list[str]) -> str:
    """Return a ``## Related register entries`` section for ``task_ids``.

    Aggregates the union over all given task IDs, deduplicated and
    sorted by prefix then number. When nothing is mapped, the section
    still states explicitly that no entries are mapped.
    """
    mapping = load_risks_task_map()
    entries: set[str] = set()
    for task_id in task_ids:
        entries.update(mapping.get(task_id, []))
    if not entries:
        return ("## Related register entries\n"
                "No register entries mapped for this task in "
                "`tools/risks_task_map.json`.")
    bullets = "\n".join(
        f"- `{entry_id}` — see `docs/architecture/risks.md`: "
        f"do not decide an Open OQ silently; mark `OPEN — {entry_id}`."
        for entry_id in sorted(entries, key=_entry_sort_key)
    )
    return f"## Related register entries\n{bullets}"


def task_en(task_id: str) -> tuple[str, str] | None:
    """Return (text, done) in English, or None if no translation exists."""
    tr = load_translations().get("tasks", {}).get(task_id)
    if tr:
        return tr.get("text", ""), tr.get("done", "")
    return None


def block_title_en(block_id: str) -> str | None:
    return load_translations().get("block_titles", {}).get(block_id)


def sprint_title_en(sprint_title: str) -> str:
    """English sprint title when translated, else the plan text."""
    return load_translations().get("sprint_titles", {}).get(
        sprint_title, sprint_title)


def task_title(task: dict) -> str:
    """Card title text for a task: English when translated, else plan text."""
    en = task_en(task["id"])
    return en[0] if en else task["text"]


def block_title(block: dict) -> str:
    title_en = block_title_en(block["id"])
    return title_en if title_en is not None else block["title"]


def warn_missing_translations(block_id: str | None, task_ids: list[str]) -> None:
    """Emit one WARN per missing translation (block title + task texts)."""
    if block_id is not None and block_title_en(block_id) is None:
        print(f"WARN: no English block title for {block_id} in tools/plan_en.json; "
              f"falling back to plan text", file=sys.stderr)
    missing = [tid for tid in task_ids if task_en(tid) is None]
    if missing:
        print(f"WARN: no English translations for {', '.join(missing)} in "
              f"tools/plan_en.json; falling back to plan text", file=sys.stderr)


def ensure_manifest() -> dict:
    """Load manifest; regenerate if missing or older than the plan file."""
    if (not MANIFEST_PATH.exists()
            or MANIFEST_PATH.stat().st_mtime < PLAN_PATH.stat().st_mtime):
        subprocess.run([sys.executable, str(TOOLS_DIR / "parse_plan.py")],
                       check=True)
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def index_manifest(manifest: dict):
    """Return (blocks_by_id, tasks_by_id) with sprint/deps context attached."""
    blocks_by_id = {}
    tasks_by_id = {}
    for sprint in manifest["sprints"]:
        for block in sprint["blocks"]:
            binfo = {"id": block["id"], "title": block["title"],
                     "deps": block["deps"], "sprint": sprint["title"],
                     "tasks": block["tasks"]}
            blocks_by_id[block["id"]] = binfo
            for task in block["tasks"]:
                tasks_by_id[task["id"]] = {**task, "block": block["id"],
                                           "block_title": block["title"],
                                           "block_deps": block["deps"],
                                           "sprint": sprint["title"]}
    return blocks_by_id, tasks_by_id


def current_chat_id() -> str | None:
    """Chat id of the session that is running this seed.

    Prefer the session env vars set by the desktop/gateway
    (``HERMES_SESSION_CHAT_ID`` / ``HERMES_SESSION_ID``): they identify
    the chat that actually invoked the seed. Guessing from the most
    recently active row in state.db is unreliable when several chats
    are open — the most active chat is not necessarily the one that
    assigned the task, and a notify+wake subscription then wakes the
    wrong Orchestrator session. Only when no session env is present
    (bare shell / cron) fall back to the latest local session row.
    """
    import os
    for var in ("HERMES_SESSION_CHAT_ID", "HERMES_SESSION_ID"):
        value = os.environ.get(var)
        if value:
            return value
    hermes_home = Path(os.environ.get("HERMES_HOME",
                                      Path(os.environ.get("LOCALAPPDATA",
                                                          Path.home())) / "hermes"))
    db_path = hermes_home / "state.db"
    if not db_path.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        row = con.execute(
            "SELECT chat_id FROM sessions "
            "WHERE source='local' AND chat_id IS NOT NULL AND archived=0 "
            "ORDER BY last_activity_at DESC LIMIT 1").fetchone()
        con.close()
        return row[0] if row else None
    except sqlite3.Error:
        return None


REVIEW_GATE = """
## Review gate (plan flag: review required)
- Some tasks in this card carry the line-by-line review flag in the sprint
  plan: the project owner must read the corresponding diffs line by line
  before merge.
- The Orchestrator must NOT tick the plan checkboxes or mark this card/parent
  Done until the owner's review approval is recorded as a card comment.
- Flow: worker handoff (`review`) -> Orchestrator verifies diff -> owner
  line-by-line review recorded -> merge via PR -> only then Done + checkboxes.
"""


def task_line(task: dict) -> str:
    flag = " 🔍" if task["review"] else ""
    en = task_en(task["id"])
    # missing-translation warnings are emitted once per block by the caller
    text, done = en if en else (task["text"], task["done_criterion"])
    done_part = f" *Done when:* {done}" if done else ""
    mark = "x" if task["checked"] else " "
    return f"- [{mark}] **{task['id']}**{flag} {text}.{done_part}"


def card_body_block(block: dict, tasks: list[dict], branch: str) -> str:
    review = REVIEW_GATE if any(t["review"] for t in tasks) else ""
    deps = ", ".join(block["deps"]) if block["deps"] else "none"
    title_en = block_title(block)
    task_list = "\n".join(task_line(t) for t in tasks)
    return f"""# Block {block['id']} — {title_en}

## Source of truth
- Plan: `docs/plan/sprints_v2_14.md`, sprint "{sprint_title_en(block['sprint'])}", block {block['id']}
- Block dependencies: {deps}
- Root `AGENTS.md`, `docs/architecture/coding-rules.md`, `docs/architecture/risks.md` and your local `AGENTS.md` are mandatory reading.

## Tasks in this block (execute top-down; block = one PR)
{task_list}

{related_entries_section([t["id"] for t in tasks])}

## Scope
- Work only inside this block's boundary. Report out-of-scope findings to the Orchestrator instead of fixing them.
- Do not change acceptance tests, ArchUnit rules, ADRs or CI without explicit developer permission.
- Do not modify the sprint plan wording, order or completion markers.
{review}
## Execution contract
- Workspace: isolated worktree, branch `{branch}`.
- Commit per task (small reviewable commits); the whole block lands as one PR.
- Do not push, do not open a PR, do not merge — the Orchestrator handles integration after acceptance.
- Run the verification implied by each task's "Done when"; record exact commands and observed results in the handoff.
- During long-running operations (Testcontainers, builds, migrations), emit a liveness heartbeat every few minutes: `kanban_heartbeat` tool or `hermes kanban heartbeat <this-card-id> --note "<phase>"`.
- Never claim unrun tests passed.

## Handoff (required)
When all tasks are done and verified:
1. Commit on the worktree branch.
2. Run `hermes kanban request-review <this-card-id>` with a comment containing, per task:
   - Task id and "Done when" evidence (commands executed and observed results).
   - Changed files (list) and concise diff summary.
   - Contract/schema/state changes (or "none").
   - Tests not run and why; assumptions, known issues, risks.
   - Deferred decisions: any decision deferred from this task must be listed as an `OQ-<nn>` that exists in `docs/architecture/risks.md`, or explicitly stated as "none deferred" — never decide an Open OQ silently.
   - Suggested follow-up owner (if any).
3. Do NOT run `hermes kanban complete` on this card — the Orchestrator verifies
   the actual diff and evidence, then accepts (done) or requests changes.

The card moves `running` → `review`; acceptance moves it `review` → `done`.
"""


def card_body_task(task: dict, branch: str) -> str:
    review = REVIEW_GATE if task["review"] else ""
    deps = ", ".join(task["block_deps"]) if task["block_deps"] else "none"
    en = task_en(task["id"])
    # missing-translation warning is emitted by task_title() at card creation
    text, done = en if en else (task["text"], task["done_criterion"])
    block_title_text = block_title_en(task["block"]) or task["block_title"]
    return f"""# {task['id']} — {text}

## Source of truth
- Plan: `docs/plan/sprints_v2_14.md`, sprint "{sprint_title_en(task['sprint'])}", block {task['block']} ({block_title_text})
- Block dependencies: {deps}
- Root `AGENTS.md`, `docs/architecture/coding-rules.md`, `docs/architecture/risks.md` and your local `AGENTS.md` are mandatory reading.

## Done when (from plan)
{done or '(see task text)'}

{related_entries_section([task["id"]])}

## Scope
- Work only inside this task's boundary. Report out-of-scope findings to the Orchestrator instead of fixing them.
- Do not change acceptance tests, ArchUnit rules, ADRs or CI without explicit developer permission.
- Do not modify the sprint plan wording, order or completion markers.
{review}
## Execution contract
- Workspace: isolated worktree, branch `{branch}`. One commit for this task.
- Do not push, do not open a PR, do not merge — the Orchestrator handles integration after acceptance.
- Run the verification implied by "Done when"; record exact commands and observed results in the handoff.
- During long-running operations (Testcontainers, builds, migrations), emit a liveness heartbeat every few minutes: `kanban_heartbeat` tool or `hermes kanban heartbeat <this-card-id> --note "<phase>"`.
- Never claim unrun tests passed.

## Handoff (required)
When the work and verification are done:
1. Commit on the worktree branch.
2. Run `hermes kanban request-review <this-card-id>` with a comment containing:
   - Changed files (list) and concise diff summary.
   - Contract/schema/state changes (or "none").
   - Commands executed and observed results; tests not run and why.
   - Assumptions, known issues, risks.
   - Deferred decisions: any decision deferred from this task must be listed as an `OQ-<nn>` that exists in `docs/architecture/risks.md`, or explicitly stated as "none deferred" — never decide an Open OQ silently.
   - Suggested follow-up owner (if any).
3. Do NOT run `hermes kanban complete` on this card — the Orchestrator verifies
   the actual diff and evidence, then accepts (done) or requests changes.

The card moves `running` → `review`; acceptance moves it `review` → `done`.
"""


def run(cmd: list[str], dry_run: bool) -> subprocess.CompletedProcess:
    printable = " ".join(cmd)
    if dry_run:
        print(f"DRY-RUN: {printable}")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
    print(f"RUN: {printable}")
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def extract_task_id(out: str) -> str | None:
    try:
        payload = json.loads(out)
        if isinstance(payload, list):
            payload = payload[0] if payload else {}
        return payload.get("id") or payload.get("task_id")
    except (json.JSONDecodeError, IndexError, AttributeError):
        for token in out.replace(":", " ").split():
            if token.startswith("t_"):
                return token.rstrip(".,)")
    return None


def create_card(title: str, body: str, key: str, branch: str, assignee: str,
                chat_id: str | None, dry_run: bool) -> bool:
    body_file = TOOLS_DIR / f".card_body_{key}.md"
    body_file.write_text(body, encoding="utf-8")
    cmd = [
        "hermes", "kanban", "create", title,
        "--body-file", str(body_file),
        "--assignee", assignee,
        "--workspace", "worktree",
        "--branch", branch,
        "--triage",
        "--idempotency-key", key,
        "--json",
    ]
    res = run(cmd, dry_run)
    if dry_run:
        # Echo the body so a dry run is inspectable (e.g. grep for
        # docs/architecture/risks.md) without creating a card.
        print(body)
    body_file.unlink(missing_ok=True)
    if res.returncode != 0:
        print(f"ERROR creating '{title}': {res.stderr.strip()}", file=sys.stderr)
        return False
    if not dry_run:
        out = res.stdout.strip()
        print(out)
        tid = extract_task_id(out)
        if tid:
            run(["hermes", "kanban", "specify", tid], dry_run)
            if chat_id:
                run(["hermes", "kanban", "notify-subscribe", tid,
                     "--platform", "local", "--chat-id", chat_id,
                     "--delivery-mode", "notify+wake"], dry_run)
        else:
            print(f"WARN: could not parse task id from output for '{title}'; "
                  f"specify/subscribe skipped")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--block", action="append", default=[],
                    help="seed plan block(s); one card per block by default (repeatable)")
    ap.add_argument("--task", action="append", default=[],
                    help="seed this exact task as its own card (repeatable; implies --granularity task)")
    ap.add_argument("--granularity", choices=["block", "task"], default="block",
                    help="card granularity for --block selection (default: block)")
    ap.add_argument("--assignee", required=True,
                    help="Hermes profile name (e.g. documentation-agent)")
    ap.add_argument("--include-done", action="store_true",
                    help="also include tasks already checked in the plan")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-subscribe", action="store_true",
                    help="skip chat notification subscription")
    args = ap.parse_args()

    if not args.block and not args.task:
        sys.exit("ERROR: pass --block and/or --task")

    granularity = "task" if args.task and not args.block else args.granularity

    manifest = ensure_manifest()
    blocks_by_id, tasks_by_id = index_manifest(manifest)

    chat_id = None if args.no_subscribe else current_chat_id()
    if not args.no_subscribe and not chat_id:
        print("WARN: no current chat id found; skipping subscription")

    seeded = []

    # Block-level seeding (default): one card per block.
    for block_id in args.block:
        if block_id not in blocks_by_id:
            sys.exit(f"ERROR: block {block_id} not found in plan")
        block = blocks_by_id[block_id]
        # tasks with full context (block_deps, sprint) from the task index
        block_tasks = [tasks_by_id[t["id"]] for t in block["tasks"]]
        if granularity == "task":
            targets = [t for t in block_tasks
                       if args.include_done or not t["checked"]]
            skipped = [t["id"] for t in block_tasks if t["checked"]
                       and not args.include_done]
            if skipped:
                print(f"skipping already-checked tasks in {block_id}: "
                      f"{', '.join(skipped)}")
            if not targets:
                print(f"block {block_id}: nothing to seed")
                continue
            warn_missing_translations(block_id, [t["id"] for t in targets])
            for task in targets:
                if task["review"]:
                    print(f"NOTE: {task['id']} carries the plan review flag "
                          f"(review-gate section embedded in card body)")
                branch = f"wt/{task['id']}"
                title = f"{task['id']}: {task_title(task)}"
                ok = create_card(title, card_body_task(task, branch),
                                 f"sprint-{task['id']}", branch,
                                 args.assignee, chat_id, args.dry_run)
                if not ok:
                    return 1
                seeded.append(task["id"])
            continue

        # granularity == block
        targets = [t for t in block_tasks
                   if args.include_done or not t["checked"]]
        skipped = [t["id"] for t in block_tasks if t["checked"]
                   and not args.include_done]
        if skipped:
            print(f"skipping already-checked tasks in {block_id}: "
                  f"{', '.join(skipped)}")
        if not targets:
            print(f"block {block_id}: nothing to seed")
            continue
        if any(t["review"] for t in targets):
            flagged = ", ".join(t["id"] for t in targets if t["review"])
            print(f"NOTE: block {block_id} contains review-flagged tasks "
                  f"({flagged}) — owner line-by-line review required before Done")
        warn_missing_translations(block_id, [t["id"] for t in targets])
        branch = f"wt/block-{block_id}"
        key = f"sprint-block-{block_id}"
        title = f"Block {block_id}: {block_title(block)} ({len(targets)} tasks)"
        ok = create_card(title, card_body_block(block, targets, branch),
                         key, branch, args.assignee, chat_id, args.dry_run)
        if not ok:
            return 1
        seeded.append(f"block-{block_id}")

    # Explicit task-level seeding.
    for tid in args.task:
        if tid not in tasks_by_id:
            sys.exit(f"ERROR: task {tid} not found in plan")
        task = tasks_by_id[tid]
        if task["checked"] and not args.include_done:
            print(f"skipping already-checked task: {tid}")
            continue
        if task["review"]:
            print(f"NOTE: {tid} carries the plan review flag "
                  f"(review-gate section embedded in card body)")
        warn_missing_translations(None, [tid])
        branch = f"wt/{tid}"
        title = f"{tid}: {task_title(task)}"
        ok = create_card(title, card_body_task(task, branch),
                         f"sprint-{tid}", branch,
                         args.assignee, chat_id, args.dry_run)
        if not ok:
            return 1
        seeded.append(tid)

    print(f"seeded: {len(seeded)} ({', '.join(seeded)})")
    if not args.dry_run:
        print("next step (manual gate): hermes kanban dispatch --max 1")
    return 0


if __name__ == "__main__":
    sys.exit(main())