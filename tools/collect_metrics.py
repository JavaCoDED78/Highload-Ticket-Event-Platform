#!/usr/bin/env python3
"""Collect kanban flow metrics into timestamped snapshots (KANBAN_METRICS.md).

Reads the kanban board database directly (`hermes kanban stats` / `runs` are
CLI views over the same data; the DB gives exact event timestamps without
parsing fragility) and computes the metrics defined in KANBAN_METRICS.md that
the board data supports:

- board status counts (WIP) and work-item age of active cards
- lead time per card (created -> completed), plus a plan-item subset
  (idempotency_key 'sprint-*', non-review) as the parent lead-time proxy
- child cycle time (first dispatch -> first review handoff)
- queue time (ready transition -> first dispatch)
- throughput (completed events per window)
- rework rate / first-pass yield (>= 2 review handoffs on one card, or a run
  recording a changes_required/changes_requested outcome)
- blocked time from blocked/unblocked event pairs (null when the platform
  does not record 'blocked' events)

Run it once per Orchestrator cycle (guides/ORCHESTRATOR_RUNBOOK.md section 1)
and at parent acceptance (section 9). Each run appends one JSON line to
docs/metrics/kanban_metrics.jsonl and prints a human summary:

    python tools/collect_metrics.py               # collect + append + summary
    python tools/collect_metrics.py --json        # print snapshot JSON
    python tools/collect_metrics.py --no-append   # inspect without writing
    python tools/collect_metrics.py --db PATH --out PATH

Exit codes: 0 = snapshot collected, 2 = could not run (db missing/locked).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "docs" / "metrics" / "kanban_metrics.jsonl"

# Event kinds that mean "the card became dispatchable (ready)".
READY_KINDS = {"specified", "promoted", "promoted_manual", "assigned"}
# Event kinds that mean "a worker session ran on this card".
DISPATCH_KINDS = {"claimed", "spawned", "worker_bound"}
ACTIVE_STATUSES = {"triage", "todo", "scheduled", "ready", "running", "blocked", "review"}
REWORK_OUTCOMES = {"changes_required", "changes_requested"}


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


def summarize(values: list[float]) -> dict:
    """n/p50/p95/mean/max of duration values in hours (nearest-rank p50/p95)."""
    if not values:
        return {"n": 0, "p50": None, "p95": None, "mean": None, "max": None}
    ordered = sorted(values)

    def pct(p: float) -> float:
        k = max(0, math.ceil(p / 100.0 * len(ordered)) - 1)
        return round(ordered[k], 2)

    return {
        "n": len(ordered),
        "p50": pct(50),
        "p95": pct(95),
        "mean": round(sum(ordered) / len(ordered), 2),
        "max": round(ordered[-1], 2),
    }


def fmt_agg(agg: dict) -> str:
    if agg["n"] == 0:
        return "n=0 (no data)"
    def v(x):
        return "-" if x is None else x
    return (f"n={agg['n']} p50={v(agg['p50'])} p95={v(agg['p95'])} "
            f"mean={v(agg['mean'])} max={v(agg['max'])}")


class Collector:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA query_only = ON")
        self.notes: list[str] = []
        self.excluded_nonpositive = 0

    def collect(self) -> dict:
        now = time.time()
        tasks = {row["id"]: row for row in self.conn.execute(
            "SELECT id, title, status, assignee, idempotency_key, created_at, "
            "started_at, completed_at, block_kind FROM tasks")}

        # Per-card event timeline (events ordered by time).
        first: dict[str, dict[str, int]] = {}   # task_id -> kind -> earliest ts
        counts: dict[str, dict[str, int]] = {}  # task_id -> kind -> count
        blocked_total = 0.0
        blocked_windows = 0
        stray_unblocks = 0
        saw_blocked_event = False
        for row in self.conn.execute(
                "SELECT task_id, kind, created_at FROM task_events "
                "ORDER BY task_id, created_at, id"):
            tid, kind, ts = row["task_id"], row["kind"], row["created_at"]
            f = first.setdefault(tid, {})
            if kind not in f:
                f[kind] = ts
            c = counts.setdefault(tid, {})
            c[kind] = c.get(kind, 0) + 1
            if kind == "blocked":
                saw_blocked_event = True
            # blocked/unblocked pairing (sequential per card)
            if kind == "blocked" and "_blocked_open" not in f:
                f["_blocked_open"] = ts
            elif kind == "unblocked":
                open_ts = f.pop("_blocked_open", None)
                if open_ts is not None:
                    blocked_total += ts - open_ts
                    blocked_windows += 1
                else:
                    stray_unblocks += 1
        # Still-open blocks at snapshot time.
        for f in first.values():
            open_ts = f.pop("_blocked_open", None)
            if open_ts is not None:
                blocked_total += now - open_ts
                blocked_windows += 1

        # Runs: rework signals.
        rework_run_tasks: set[str] = set()
        for row in self.conn.execute(
                "SELECT task_id, outcome, metadata FROM task_runs"):
            outcome = (row["outcome"] or "").lower()
            meta = (row["metadata"] or "").lower()
            if outcome in REWORK_OUTCOMES or "changes_required" in meta \
                    or "changes_requested" in meta:
                rework_run_tasks.add(row["task_id"])

        # Per-card derived durations.
        lead_all: list[float] = []
        lead_plan: list[float] = []
        cycle: list[float] = []
        queue: list[float] = []
        reviewed = 0
        reworked = 0
        completed_ts: list[int] = []

        def add(target: list[float], value: float | None) -> None:
            if value is None:
                return
            if value <= 0:
                self.excluded_nonpositive += 1
                return
            target.append(value)

        for tid, task in tasks.items():
            f = first.get(tid, {})
            t_created = f.get("created") or task["created_at"]
            t_done = f.get("completed") or task["completed_at"]
            if "completed" in f:
                completed_ts.append(f["completed"])

            ready_ts = [f[k] for k in READY_KINDS if k in f]
            t_ready = min(ready_ts) if ready_ts else None
            dispatch_ts = [f[k] for k in DISPATCH_KINDS if k in f]
            t_running = min(dispatch_ts) if dispatch_ts else None
            t_review = f.get("review_requested")

            add(lead_all, None if t_done is None or t_created is None
                else (t_done - t_created) / 3600.0)
            key = task["idempotency_key"] or ""
            is_plan_item = key.startswith("sprint-") and not key.endswith("-review")
            if is_plan_item:
                add(lead_plan, None if t_done is None or t_created is None
                    else (t_done - t_created) / 3600.0)
            add(cycle, None if t_review is None or t_running is None
                else (t_review - t_running) / 3600.0)
            add(queue, None if t_ready is None or t_running is None
                else (t_running - t_ready) / 3600.0)

            review_count = counts.get(tid, {}).get("review_requested", 0)
            if review_count >= 1:
                reviewed += 1
                if review_count >= 2 or tid in rework_run_tasks:
                    reworked += 1

        # WIP + work-item age (active cards only).
        status_counts = {row["status"]: row["c"] for row in self.conn.execute(
            "SELECT status, COUNT(*) AS c FROM tasks GROUP BY status")}
        active_cards = []
        for task in tasks.values():
            if task["status"] not in ACTIVE_STATUSES:
                continue
            base = task["started_at"] or task["created_at"]
            active_cards.append({
                "task_id": task["id"],
                "title": (task["title"] or "")[:80],
                "status": task["status"],
                "assignee": task["assignee"],
                "block_kind": task["block_kind"],
                "age_hours": round((now - base) / 3600.0, 2) if base else None,
            })
        active_cards.sort(key=lambda c: c["age_hours"] or 0, reverse=True)

        # Blocked time.
        if not saw_blocked_event:
            blocked: dict | None = None
            self.notes.append(
                "blocked_time_hours is null: no 'blocked' events in history "
                "(block overlay is not recorded as an event kind); only "
                "'unblocked' pairs can be measured when 'blocked' appears.")
        else:
            blocked = {"total_hours": round(blocked_total / 3600.0, 2),
                       "windows": blocked_windows}
        if stray_unblocks:
            self.notes.append(f"{stray_unblocks} 'unblocked' event(s) had no "
                              "open 'blocked' window and were ignored.")
        if self.excluded_nonpositive:
            self.notes.append(f"{self.excluded_nonpositive} non-positive "
                              "duration(s) excluded from aggregates (event "
                              "ordering/skew).")
        self.notes.append(
            "plan_item_lead_time uses the idempotency_key convention "
            "'sprint-*' (non-review) as the parent lead-time proxy; the board "
            "has no explicit parent-role column.")
        self.notes.append(
            "source: kanban.db read directly (same data as `hermes kanban "
            "stats`/`runs`, with exact event timestamps).")

        rate = round(reworked / reviewed, 3) if reviewed else None
        snapshot = {
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source_db": str(self.db_path),
            "board_status_counts": status_counts,
            "active_cards_count": len(active_cards),
            "work_item_age": active_cards,
            "cards_total": len(tasks),
            "lead_time_hours": summarize(lead_all),
            "plan_item_lead_time_hours": summarize(lead_plan),
            "cycle_time_hours": summarize(cycle),
            "queue_time_hours": summarize(queue),
            "throughput_completed": {
                "last_7d": sum(1 for t in completed_ts if t >= now - 7 * 86400),
                "last_30d": sum(1 for t in completed_ts if t >= now - 30 * 86400),
                "all_time": len(completed_ts),
            },
            "rework": {
                "reviewed": reviewed,
                "reworked": reworked,
                "rate": rate,
                "first_pass_yield": round(1 - rate, 3) if rate is not None else None,
                "signals": ["review_requested events >= 2 on one card",
                            "run outcome/metadata changes_required|changes_requested"],
            },
            "blocked_time_hours": blocked,
            "notes": self.notes,
        }
        return snapshot


def print_summary(snap: dict, out_path: Path | None) -> None:
    r = snap["rework"]
    print(f"KANBAN METRICS SNAPSHOT — {snap['ts']}")
    counts = " ".join(f"{k}={v}" for k, v in sorted(snap["board_status_counts"].items()))
    print(f"board:   {counts or '(empty)'} | active(WIP)={snap['active_cards_count']}")
    print(f"cards:   total={snap['cards_total']} reviewed={r['reviewed']} "
          f"reworked={r['reworked']} rate={r['rate'] if r['rate'] is not None else '-'} "
          f"first-pass={r['first_pass_yield'] if r['first_pass_yield'] is not None else '-'}")
    print(f"lead time h (all):       {fmt_agg(snap['lead_time_hours'])}")
    print(f"lead time h (plan-item): {fmt_agg(snap['plan_item_lead_time_hours'])}")
    print(f"cycle time h:            {fmt_agg(snap['cycle_time_hours'])}")
    print(f"queue time h:            {fmt_agg(snap['queue_time_hours'])}")
    tp = snap["throughput_completed"]
    print(f"throughput completed:    7d={tp['last_7d']} 30d={tp['last_30d']} "
          f"all-time={tp['all_time']}")
    bt = snap["blocked_time_hours"]
    print(f"blocked time:            "
          f"{'n/a (no blocked events recorded)' if bt is None else str(bt)}")
    if snap["work_item_age"]:
        print("work-item age (active):")
        for c in snap["work_item_age"]:
            print(f"  {c['task_id']} [{c['status']}] {c['age_hours']}h "
                  f"assignee={c['assignee']} {c['title']}")
    else:
        print("work-item age:            no active cards")
    for note in snap["notes"]:
        print(f"note: {note}")
    if out_path is not None:
        print(f"snapshot appended: {out_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=None, help="kanban.db path")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help=f"JSONL snapshot file (default: {DEFAULT_OUT})")
    parser.add_argument("--json", action="store_true",
                        help="print the snapshot JSON instead of the summary")
    parser.add_argument("--no-append", action="store_true",
                        help="do not write the snapshot file (inspect only)")
    args = parser.parse_args()

    db_path = args.db or default_db_path()
    if not db_path.exists():
        print(f"ERROR: kanban db not found: {db_path}", file=sys.stderr)
        return 2
    try:
        collector = Collector(db_path)
        snapshot = collector.collect()
    except sqlite3.Error as exc:
        print(f"ERROR: cannot read kanban db: {exc}", file=sys.stderr)
        return 2

    if args.no_append:
        print_summary(snapshot, None) if not args.json else print(
            json.dumps(snapshot, ensure_ascii=False, indent=2))
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    line_no = 0
    if args.out.exists():
        with args.out.open("r", encoding="utf-8") as fh:
            line_no = sum(1 for _ in fh)
    with args.out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(snapshot, ensure_ascii=False) + "\n")
    line_no += 1

    if args.json:
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
    else:
        print_summary(snapshot, args.out)
        print(f"(line {line_no} in {args.out})")
    return 0


if __name__ == "__main__":
    sys.exit(main())