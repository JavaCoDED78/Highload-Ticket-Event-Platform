#!/usr/bin/env python3
"""Dispatch ready kanban tasks through the manual gate.

The gateway does not auto-dispatch (kanban.dispatch_in_gateway=false); this
wrapper makes the manual step reproducible: shows spawnable state before,
runs `hermes kanban dispatch`, and reports what happened after.

Project policy: no mandatory review lane. Review of high-risk changes is a
separate on-demand assignment (reassign to code-reviewer, then dispatch).

Review-lane guard (fail closed, before any real dispatch):
  Dispatching a task in `review` re-spawns its CURRENT assignee with
  sdlc-review force-loaded. If the assignee is still the handoff author,
  the worker can re-review and self-approve its own work. Therefore:
    * without --review, a real dispatch is refused while any task is in
      `review` -- the review must be handled explicitly;
    * with --review, every `review` task must be assigned to the reviewer
      profile (default: code-reviewer) and the reviewer must differ from
      the handoff author (latest `review_requested` event payload
      `implementer`, falling back to the last `review_requested` run);
      --review also requires --max 1.
  A refusal exits 3 and never calls `hermes kanban dispatch`. The
  wrapper's own --dry-run is always allowed (it spawns nothing).

Usage:
    python tools/dispatch_next.py              # dispatch --max 1
    python tools/dispatch_next.py --max 2
    python tools/dispatch_next.py --review     # review-lane dispatch
    python tools/dispatch_next.py --dry-run    # show spawnable state only
"""

import argparse
import json
import subprocess
import sys

GUARD_REFUSED = 3
BOARD_READ_FAILED = 2


def kanban(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["hermes", "kanban", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def fetch_tasks(status: str) -> list[dict] | None:
    """Return tasks in `status`, or None if the board cannot be read."""
    res = kanban(["list", "--status", status, "--json"])
    if res.returncode != 0:
        print(f"ERROR: kanban list --status {status} failed: "
              f"{res.stderr.strip()}", file=sys.stderr)
        return None
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        print(f"ERROR: kanban list --status {status} returned invalid JSON",
              file=sys.stderr)
        return None
    if isinstance(data, dict):
        data = data.get("tasks", [])
    return data if isinstance(data, list) else None


def handoff_author(task_id: str) -> str | None:
    """Profile that submitted the handoff for `task_id`, or None if unknown."""
    res = kanban(["show", task_id, "--json"])
    if res.returncode != 0:
        return None
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        return None
    for event in reversed(data.get("events", [])):
        if event.get("kind") == "review_requested":
            author = (event.get("payload") or {}).get("implementer")
            if author:
                return author
    for run in reversed(data.get("runs", [])):
        if run.get("outcome") == "review_requested" and run.get("profile"):
            return run["profile"]
    return None


def review_guard(review_tasks: list[dict], review_mode: bool,
                 reviewer: str, max_spawns: int) -> list[str]:
    """Return refusal reasons; empty list means dispatch may proceed."""
    if not review_mode:
        if not review_tasks:
            return []
        return [
            f"{t.get('id')}: task is in `review` (assignee="
            f"{t.get('assignee') or '-'}) -- dispatching now would "
            f"re-spawn the current assignee on its own handoff. Reassign "
            f"to {reviewer} first (`hermes kanban reassign "
            f"{t.get('id')} {reviewer}`), then run "
            f"`python tools/dispatch_next.py --review --max 1`."
            for t in review_tasks
        ]

    problems: list[str] = []
    if max_spawns != 1:
        problems.append("--review requires --max 1 (one review at a time)")
    if not review_tasks:
        problems.append("--review given but no task is in `review`")
        return problems
    for t in review_tasks:
        task_id = t.get("id")
        author = handoff_author(task_id)
        assignee = t.get("assignee") or "-"
        if author is None:
            problems.append(
                f"{task_id}: handoff author could not be determined from "
                f"board events/runs -- refusing to prove reviewer "
                f"independence; inspect `hermes kanban show {task_id}` "
                f"and reassign to {reviewer} before dispatching.")
        elif assignee == author:
            problems.append(
                f"{task_id}: assignee {assignee} is the handoff author "
                f"(self-review) -- reassign first: `hermes kanban "
                f"reassign {task_id} {reviewer}`.")
        elif assignee != reviewer:
            problems.append(
                f"{task_id}: assignee {assignee} is not the reviewer "
                f"{reviewer} -- reassign first: `hermes kanban reassign "
                f"{task_id} {reviewer}`.")
    return problems


def show_list(title: str, status_filter: str | None = None) -> None:
    tasks = fetch_tasks(status_filter) if status_filter else fetch_tasks("ready")
    print(f"--- {title} ---")
    if tasks is None:
        return
    rows = [t for t in tasks
            if not status_filter or t.get("status") == status_filter]
    if not rows:
        print("(none)")
        return
    for t in rows:
        print(f"  {t.get('id')}  [{t.get('status')}]  "
              f"{t.get('assignee') or '-'}  {str(t.get('title'))[:70]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max", type=int, default=1,
                    help="cap spawns this pass (default: 1)")
    ap.add_argument("--review", action="store_true",
                    help="dispatch the review lane (requires reassign to "
                         "--reviewer first; implies --max 1)")
    ap.add_argument("--reviewer", default="code-reviewer",
                    help="reviewer profile for --review (default: "
                         "code-reviewer)")
    ap.add_argument("--dry-run", action="store_true",
                    help="pass --dry-run to the dispatcher too (guard "
                         "does not apply: nothing is spawned)")
    args = ap.parse_args()

    show_list("BEFORE: ready", "ready")
    show_list("BEFORE: review", "review")

    if args.dry_run:
        res = kanban(["dispatch", "--dry-run", "--max", str(args.max)])
        print(res.stdout.strip() or res.stderr.strip())
        return res.returncode

    review_tasks = fetch_tasks("review")
    if review_tasks is None:
        print("REFUSED: cannot read `review` tasks; not dispatching.",
              file=sys.stderr)
        return BOARD_READ_FAILED

    problems = review_guard(review_tasks, args.review, args.reviewer,
                            args.max)
    if problems:
        print("REFUSED by review-lane guard; no dispatch was run:",
              file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return GUARD_REFUSED

    res = kanban(["dispatch", "--max", str(args.max)])
    print(res.stdout.strip())
    if res.stderr.strip():
        print(res.stderr.strip(), file=sys.stderr)

    show_list("AFTER: ready", "ready")
    show_list("AFTER: running", "running")

    if res.returncode != 0:
        print("dispatch reported failure; inspect with: hermes kanban list",
              file=sys.stderr)
    return res.returncode


if __name__ == "__main__":
    sys.exit(main())
