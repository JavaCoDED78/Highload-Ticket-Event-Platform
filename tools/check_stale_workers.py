#!/usr/bin/env python3
"""Detect stale (hung-looking) running workers from kanban heartbeat freshness.

Workers on long operations (Testcontainers, builds, migrations) are instructed
to emit a liveness heartbeat every few minutes (`kanban_heartbeat` tool or
`hermes kanban heartbeat <id> --note`; see guides/WORKER_RUNBOOK.md section 3
and the card execution contract). The platform records heartbeats per run
(`task_events` kind='heartbeat', `tasks.last_heartbeat_at`,
`task_runs.last_heartbeat_at`).

This tool replays the board and flags every `running` card whose freshest
liveness signal (heartbeat or worker start) is older than the threshold — a
hung-worker candidate. Cards with a `block_kind` overlay are excluded (an
intentional pause, not a hang).

Read-only detection: a silent worker is not automatically dead. The
Orchestrator inspects evidence (board events, handoff comments) first and
only then reclaims (`hermes kanban reclaim <id>`) and re-dispatches.

    python tools/check_stale_workers.py                     # default 15 min
    python tools/check_stale_workers.py --stale-minutes 10
    python tools/check_stale_workers.py --json
    python tools/check_stale_workers.py --db PATH

Exit codes: 0 = no stale running workers, 1 = stale found,
2 = could not run (db missing/locked, bad args).
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

DEFAULT_STALE_MINUTES = 15.0


def default_db_path() -> Path:
    override = os.environ.get("HERMES_KANBAN_DB")
    if override:
        return Path(override)
    local = os.environ.get("LOCALAPPDATA")
    hermes_home = Path(local) / "hermes" if local else Path.home() / ".hermes"
    # Per-board DBs live under kanban/boards/<slug>/kanban.db; the active
    # board is recorded in kanban/current. The legacy `default` board
    # still uses the root kanban.db.
    slug = os.environ.get("HERMES_KANBAN_BOARD")
    current_file = hermes_home / "kanban" / "current"
    if not slug and current_file.exists():
        try:
            slug = current_file.read_text(encoding="utf-8").strip() or None
        except OSError:
            pass
    slug = slug or "default"
    if slug != "default":
        board_db = hermes_home / "kanban" / "boards" / slug / "kanban.db"
        if board_db.exists():
            return board_db
    legacy = hermes_home / "kanban.db"
    if legacy.exists():
        return legacy
    return legacy


def fmt_min(minutes: float | None) -> str:
    return "-" if minutes is None else f"{minutes:.1f}m"


class Checker:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA query_only = ON")

    def check(self, stale_minutes: float) -> dict:
        now = time.time()
        # Last heartbeat event per task (any run) — fallback signal.
        hb_events = {row["task_id"]: row["mx"] for row in self.conn.execute(
            "SELECT task_id, MAX(created_at) AS mx FROM task_events "
            "WHERE kind='heartbeat' GROUP BY task_id")}
        runs = {row["id"]: row for row in self.conn.execute(
            "SELECT id, task_id, profile, started_at, worker_started_at, "
            "last_heartbeat_at FROM task_runs")}

        cards: list[dict] = []
        stale_count = 0
        for task in self.conn.execute(
                "SELECT id, title, assignee, created_at, worker_pid, "
                "worker_started_at, last_heartbeat_at, current_run_id, "
                "block_kind, max_runtime_seconds "
                "FROM tasks WHERE status='running'"):
            run = runs.get(task["current_run_id"]) if task["current_run_id"] else None

            hb_signals = [ts for ts in (
                task["last_heartbeat_at"],
                run["last_heartbeat_at"] if run else None,
                hb_events.get(task["id"]),
            ) if ts]
            start_signals = [ts for ts in (
                task["worker_started_at"],
                run["started_at"] if run else None,
            ) if ts]

            hb_age = (now - max(hb_signals)) / 60.0 if hb_signals else None
            start_age = (now - min(start_signals)) / 60.0 if start_signals else None

            freshest_ts = max(hb_signals + start_signals) if (hb_signals or start_signals) else None
            if freshest_ts is None:
                # No worker/liveness data at all: fall back to card creation.
                freshest_ts = task["created_at"]
                source = "no liveness data (fallback: created_at)"
            else:
                latest_hb = max(hb_signals) if hb_signals else 0
                source = ("heartbeat" if latest_hb >= max(start_signals or [0])
                          else "worker start (no heartbeat yet)")

            age_min = (now - freshest_ts) / 60.0 if freshest_ts else None
            blocked = bool(task["block_kind"])
            stale = (not blocked) and age_min is not None and age_min > stale_minutes
            if stale:
                stale_count += 1

            runtime_min = start_age
            budget_min = (task["max_runtime_seconds"] / 60.0
                          if task["max_runtime_seconds"] else None)
            cards.append({
                "task_id": task["id"],
                "title": (task["title"] or "")[:70],
                "profile": (run["profile"] if run else None) or task["assignee"],
                "worker_pid": task["worker_pid"],
                "blocked": blocked,
                "block_kind": task["block_kind"],
                "hb_age_min": round(hb_age, 1) if hb_age is not None else None,
                "start_age_min": round(start_age, 1) if start_age is not None else None,
                "runtime_min": round(runtime_min, 1) if runtime_min is not None else None,
                "max_runtime_min": round(budget_min, 1) if budget_min else None,
                "freshest_source": source,
                "age_min": round(age_min, 1) if age_min is not None else None,
                "stale": stale,
            })

        cards.sort(key=lambda c: c["age_min"] or 0, reverse=True)
        return {
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source_db": str(self.db_path),
            "threshold_minutes": stale_minutes,
            "running_count": len(cards),
            "stale_count": stale_count,
            "cards": cards,
            "notes": [
                f"stale = freshest liveness signal (heartbeat or worker start) "
                f"older than {stale_minutes:g} min; workers are instructed to "
                f"heartbeat every few minutes on long operations.",
                "cards with a block_kind overlay are excluded (intentional pause).",
                "read-only tool: a stale card is a hung-worker CANDIDATE; inspect "
                "board events and handoff comments before reclaiming.",
            ],
        }


def print_summary(snap: dict) -> None:
    print(f"STALE WORKER CHECK — {snap['ts']} "
          f"(threshold: {snap['threshold_minutes']:g} min)")
    print(f"running cards: {snap['running_count']} | stale: {snap['stale_count']}")
    for c in snap["cards"]:
        flag = "STALE" if c["stale"] else ("blocked" if c["blocked"] else "ok")
        profile = c["profile"] or "unassigned"
        pid = c["worker_pid"] if c["worker_pid"] else "-"
        budget = (f" budget={c['max_runtime_min']}m" if c["max_runtime_min"] else "")
        print(f"  {c['task_id']} [{profile}] pid={pid} "
              f"hb={fmt_min(c['hb_age_min'])} start={fmt_min(c['start_age_min'])} "
              f"runtime={fmt_min(c['runtime_min'])}{budget} {flag} "
              f"({c['freshest_source']}, {fmt_min(c['age_min'])} ago)")
        print(f"      {c['title']}")
    if snap["stale_count"]:
        print(f"RESULT: {snap['stale_count']} stale running worker(s) — inspect "
              f"evidence, then `hermes kanban reclaim <id>` if confirmed stuck.")
    else:
        print("RESULT: no stale running workers")
    for note in snap["notes"]:
        print(f"note: {note}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=None, help="kanban.db path")
    parser.add_argument("--stale-minutes", type=float, default=DEFAULT_STALE_MINUTES,
                        help=f"stale threshold in minutes (default: {DEFAULT_STALE_MINUTES:g})")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    if args.stale_minutes <= 0:
        print("ERROR: --stale-minutes must be > 0", file=sys.stderr)
        return 2

    db_path = args.db or default_db_path()
    if not db_path.exists():
        print(f"ERROR: kanban db not found: {db_path}", file=sys.stderr)
        return 2
    try:
        checker = Checker(db_path)
        snapshot = checker.check(args.stale_minutes)
    except sqlite3.Error as exc:
        print(f"ERROR: cannot read kanban db: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
    else:
        print_summary(snapshot)
    return 1 if snapshot["stale_count"] else 0


if __name__ == "__main__":
    sys.exit(main())