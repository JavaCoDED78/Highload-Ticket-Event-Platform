#!/usr/bin/env python3
"""Post-hoc permission audit of the kanban board against config/agent-permissions.yaml.

The permission matrix is declarative: any profile can physically run
`hermes kanban complete/archive/edit/reassign` on any card. This script
closes the loop post-hoc by replaying board events (kanban.db `task_events`,
`task_runs`, `tasks`, `task_comments`, `task_links`) and flagging every
action that violates the matrix.

Run it at parent acceptance (mandatory) and optionally each dispatch cycle:

    python tools/audit_permissions.py                     # whole board
    python tools/audit_permissions.py --since-days 7      # recent window
    python tools/audit_permissions.py --task t_xxx        # single card
    python tools/audit_permissions.py --json              # machine-readable
    python tools/audit_permissions.py --post-to t_parent  # comment the report on a card

Exit codes: 0 = no ERROR findings (warnings may exist), 1 = ERROR findings,
2 = audit could not run (db missing/locked, bad args).

Attribution limits (Hermes platform): `archived`, `specified`, `unblocked`
and reassign events do not record the acting profile. They are counted in
the report as "not attributable" instead of being silently passed; the
Orchestrator must record accept/archive/unblock decisions as card comments so the
human-readable trail exists.

Completion attribution: `hermes kanban complete` run from a terminal creates
a fresh `task_runs` row attributed to the card's assignee (no worker pid /
claim lock) and records no actor. That attribution is a platform artifact,
not evidence of self-approval: `check_self_approval` suppresses the finding
only when the completion run is such a CLI artifact AND its metadata names
an orchestrator/owner `accepted_by` different from the handoff author AND
an orchestrator/owner acceptance comment exists after the handoff. A
completion closed inside a real worker session (pid/claim lock present)
always flags, metadata or not.

Parent-card detection: a card with children in `task_links` is only treated
as a true sprint parent (never-dispatch rule) when it carries the
`parent_phase` marker comment mandated by config/kanban-board.yaml. Chain
intermediates (a child that is also a predecessor of another child) are
dispatched legitimately and are not flagged.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

ORCHESTRATOR_PROFILES = {"default", "tech-lead-orchestrator", "00-tech-lead-orchestrator"}
OWNER_PROFILES = {"user", "owner", "project-owner"}
SYSTEM_PROFILES = {"auto-decomposer", "dispatcher", "system", "hermes", "kanban"}

# Event kinds whose actor the platform does not record.
UNATTRIBUTABLE_KINDS = {"archived", "specified", "unblocked", "promoted"}
# Event kinds that mean "a worker session ran on this card".
DISPATCH_KINDS = {"claimed", "spawned", "worker_bound"}


def classify(profile: str | None) -> str:
    if profile is None:
        return "unknown"
    if profile in ORCHESTRATOR_PROFILES:
        return "orchestrator"
    if profile in OWNER_PROFILES:
        return "owner"
    if profile in SYSTEM_PROFILES:
        return "system"
    return "worker"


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


def iso(ts: int | None) -> str:
    if not ts:
        return "-"
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def payload_of(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


class Audit:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA query_only = ON")
        self.findings: list[dict] = []
        self.info: list[str] = []

    def error(self, check: str, task_id: str | None, detail: str, event_id: int | None = None) -> None:
        self.findings.append({"severity": "ERROR", "check": check,
                              "task_id": task_id, "detail": detail, "event_id": event_id})

    def warn(self, check: str, task_id: str | None, detail: str, event_id: int | None = None) -> None:
        self.findings.append({"severity": "WARNING", "check": check,
                              "task_id": task_id, "detail": detail, "event_id": event_id})

    def close(self) -> None:
        self.conn.close()


def load_data(audit: Audit, task_filter: str | None, since_ts: int | None) -> dict:
    conn = audit.conn
    tasks = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM tasks")}
    if task_filter:
        tasks = {k: v for k, v in tasks.items() if k == task_filter}

    q = "SELECT * FROM task_events"
    cond, params = [], []
    if task_filter:
        cond.append("task_id = ?")
        params.append(task_filter)
    if since_ts is not None:
        cond.append("created_at >= ?")
        params.append(since_ts)
    if cond:
        q += " WHERE " + " AND ".join(cond)
    q += " ORDER BY id"
    events = [dict(r) for r in conn.execute(q, params)]

    runs = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM task_runs")}
    # Acceptance corroboration for CLI completions (see check_self_approval).
    cq = "SELECT * FROM task_comments"
    if task_filter:
        cq += " WHERE task_id = ?"
        comments = [dict(r) for r in conn.execute(cq, (task_filter,))]
    else:
        comments = [dict(r) for r in conn.execute(cq)]
    # True sprint parents are marked with a `parent_phase` comment
    # (config/kanban-board.yaml). Cards merely linked as predecessors in a
    # dependency chain are worker cards and may legitimately be dispatched.
    parents = {r["task_id"] for r in conn.execute(
        "SELECT DISTINCT task_id FROM task_comments WHERE body LIKE '%parent_phase%'")}
    return {"tasks": tasks, "events": events, "runs": runs, "parents": parents,
            "comments": comments}


def run_profile(data: dict, event: dict) -> str | None:
    run_id = event.get("run_id")
    if run_id is None:
        return None
    run = data["runs"].get(run_id)
    return run["profile"] if run else None


def check_create_by(audit: Audit, data: dict) -> None:
    # agent-permissions.yaml: parent_card.create / child_assignment.create = orchestrator only.
    # The project owner ('user') may create cards directly - owner authority outranks the matrix.
    for task_id, task in sorted(data["tasks"].items()):
        creator = task.get("created_by")
        role = classify(creator)
        if role == "worker":
            audit.error("create_by_worker", task_id,
                        f"card created by worker profile '{creator}' "
                        f"(only orchestrator/owner may create cards); title={task.get('title')!r}")


def check_claims(audit: Audit, data: dict) -> None:
    # agents must not self-select: the claiming run profile must equal the assignee.
    for ev in data["events"]:
        if ev["kind"] != "claimed":
            continue
        payload = payload_of(ev["payload"])
        profile = run_profile(data, ev)
        assignee = payload.get("assignee")
        task_id = ev["task_id"]

        if profile and assignee and profile != assignee:
            audit.error("claim_mismatch", task_id,
                        f"run profile '{profile}' claimed a card assigned to '{assignee}' "
                        f"(self-selection / wrong-profile dispatch)", ev["id"])

        if payload.get("source_status") == "review":
            handoff_profiles = {
                run_profile(data, other)
                for other in data["events"]
                if other["task_id"] == task_id and other["kind"] == "review_requested"
                and other["id"] < ev["id"]
            }
            handoff_profiles.discard(None)
            if profile in handoff_profiles:
                audit.error("self_review_redispatch", task_id,
                            f"worker '{profile}' re-dispatched onto its own review handoff "
                            f"(approve_own_implementation=false risk; reclaim and reassign "
                            f"to the reviewer before dispatch)", ev["id"])
            elif profile and classify(profile) == "worker":
                # An explicit reassign onto this profile before the claim is the
                # sanctioned on-demand review lane - not a violation.
                reassigned = any(
                    other["task_id"] == task_id and other["kind"] == "assigned"
                    and other["id"] < ev["id"]
                    and payload_of(other["payload"]).get("assignee") == profile
                    for other in data["events"]
                )
                if not reassigned:
                    audit.warn("review_redispatch_worker", task_id,
                               f"worker '{profile}' claimed a card sitting in review handoff "
                               f"without a prior reassign event; verify this was the intended "
                               f"on-demand review lane", ev["id"])


def check_parent_dispatch(audit: Audit, data: dict) -> None:
    # Parent cards are never dispatched; they stay in `todo` for their whole life.
    for ev in data["events"]:
        if ev["kind"] in DISPATCH_KINDS and ev["task_id"] in data["parents"]:
            audit.error("parent_dispatched", ev["task_id"],
                        f"event '{ev['kind']}' on a PARENT card (parents must never be "
                        f"dispatched; they are tracked via parent_phase comments)", ev["id"])


def _is_cli_completion_run(run: dict | None) -> bool:
    # A terminal `hermes kanban complete` creates a fresh run with no worker
    # session behind it; a worker closing its own card reuses its claimed
    # run, which carries a pid / claim lock. Unknown runs are not CLI runs.
    if not run:
        return False
    return (not run.get("worker_pid") and not run.get("claim_lock")
            and not run.get("worker_started_at"))


def _has_acceptance_comment(data: dict, task_id: str, after_ts: int | None) -> bool:
    for comment in data.get("comments", []):
        if comment.get("task_id") != task_id:
            continue
        if after_ts is not None and (comment.get("created_at") or 0) <= after_ts:
            continue
        if classify(comment.get("author")) not in ("orchestrator", "owner"):
            continue
        if "accept" in (comment.get("body") or "").lower():
            return True
    return False


def check_self_approval(audit: Audit, data: dict) -> None:
    # agent-permissions.yaml: qa_and_review.approve_own_implementation = false.
    # CLI completions are attributed to the assignee by the platform (see
    # module docstring): flag them only when the acceptance is not
    # corroborated by an orchestrator/owner `accepted_by` in the run
    # metadata plus an orchestrator/owner acceptance comment after the
    # handoff. Completions from a real worker session always flag.
    handoffs: dict[str, list[tuple[int, str, int | None]]] = {}
    for ev in data["events"]:
        if ev["kind"] != "review_requested":
            continue
        profile = run_profile(data, ev)
        if profile:
            handoffs.setdefault(ev["task_id"], []).append(
                (ev["id"], profile, ev.get("created_at")))

    for task_id, pairs in handoffs.items():
        for ev in data["events"]:
            if ev["task_id"] != task_id or ev["kind"] != "completed":
                continue
            profile = run_profile(data, ev)
            if not profile:
                continue
            run = data["runs"].get(ev.get("run_id")) if ev.get("run_id") else None
            accepted_by = payload_of(run.get("metadata") if run else None).get("accepted_by")
            for handoff_id, handoff_profile, handoff_ts in pairs:
                if ev["id"] <= handoff_id or profile != handoff_profile:
                    continue
                if (_is_cli_completion_run(run)
                        and classify(accepted_by) in ("orchestrator", "owner")
                        and accepted_by != handoff_profile
                        and _has_acceptance_comment(data, task_id, handoff_ts)):
                    audit.info.append(
                        f"completion {task_id} (event #{ev['id']}) attributed to "
                        f"assignee '{profile}' by the platform (CLI complete); "
                        f"acceptance corroborated by metadata accepted_by="
                        f"{accepted_by!r} and an orchestrator acceptance comment "
                        f"after handoff event #{handoff_id}")
                    continue
                if _is_cli_completion_run(run) and not accepted_by:
                    detail = (f"profile '{profile}' both submitted the handoff "
                              f"(event #{handoff_id}) and closed the card run "
                              f"(event #{ev['id']}); approve_own_implementation=false. "
                              f"CLI completions are attributed to the assignee by "
                              f"the platform - if this was an Orchestrator "
                              f"acceptance, record metadata accepted_by and an "
                              f"acceptance comment on the card")
                else:
                    detail = (f"profile '{profile}' both submitted the handoff "
                              f"(event #{handoff_id}) and closed the card run "
                              f"(event #{ev['id']}); approve_own_implementation=false")
                audit.error("self_approval", task_id, detail, ev["id"])


def check_comments(audit: Audit, data: dict) -> None:
    # child_assignment.update_progress = assigned-primary-owner (supporting agents
    # have bounded contributions, so a foreign comment is a warning, not an error).
    for ev in data["events"]:
        if ev["kind"] != "commented":
            continue
        author = payload_of(ev["payload"]).get("author")
        role = classify(author)
        if role != "worker":
            continue
        task = data["tasks"].get(ev["task_id"])
        assignee = task.get("assignee") if task else None
        if assignee and author != assignee:
            audit.warn("comment_by_non_assignee", ev["task_id"],
                       f"comment author '{author}' is not the card assignee '{assignee}' "
                       f"(ok for a declared supporting agent, otherwise a scope signal)", ev["id"])


def check_promotions(audit: Audit, data: dict) -> None:
    for ev in data["events"]:
        if ev["kind"] != "promoted_manual":
            continue
        actor = payload_of(ev["payload"]).get("actor")
        if classify(actor) == "worker":
            audit.error("promote_by_worker", ev["task_id"],
                        f"manual promote actor '{actor}' is a worker profile "
                        f"(todo->ready promotion is an orchestrator flow)", ev["id"])


def log_reassignments(audit: Audit, data: dict) -> None:
    # Reassign events carry no actor on this platform; record the trail as INFO.
    for ev in data["events"]:
        if ev["kind"] != "assigned":
            continue
        payload = payload_of(ev["payload"])
        frm, to = payload.get("from"), payload.get("assignee")
        if frm == to:
            audit.warn("reassign_noop", ev["task_id"],
                       f"reassign event with from == to == '{to}'", ev["id"])
        else:
            audit.info.append(f"reassign {ev['task_id']}: {frm} -> {to} (event #{ev['id']}, "
                              f"{iso(ev['created_at'])}, actor not recorded by platform)")


def count_unattributable(audit: Audit, data: dict) -> None:
    counts: dict[str, int] = {}
    for ev in data["events"]:
        if ev["kind"] in UNATTRIBUTABLE_KINDS:
            counts[ev["kind"]] = counts.get(ev["kind"], 0) + 1
    if counts:
        parts = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
        audit.info.append(
            f"not attributable (platform records no actor): {parts}. "
            f"Orchestrator must record accept/archive/unblock decisions as card comments.")


def render(audit: Audit, data: dict, window: str) -> str:
    errors = [f for f in audit.findings if f["severity"] == "ERROR"]
    warnings = [f for f in audit.findings if f["severity"] == "WARNING"]
    lines = [
        "PERMISSION AUDIT (config/agent-permissions.yaml vs board events)",
        f"db: {audit.db_path}",
        f"window: {window}; events: {len(data['events'])}; tasks in scope: {len(data['tasks'])}",
        f"RESULT: {len(errors)} ERROR, {len(warnings)} WARNING, {len(audit.info)} INFO",
        "",
    ]
    for f in audit.findings:
        tag = "ERROR" if f["severity"] == "ERROR" else "WARN "
        lines.append(f"[{tag}] {f['check']:<26} {f['task_id'] or '-':<12} {f['detail']}")
    if audit.info:
        lines.append("")
        lines.append("--- INFO ---")
        lines.extend(audit.info)
    if not audit.findings and not audit.info:
        lines.append("No findings.")
    return "\n".join(lines)


def post_comment(task_id: str, text: str) -> int:
    body = text if len(text) <= 3500 else text[:3500] + "\n... (truncated)"
    res = subprocess.run(["hermes", "kanban", "comment", task_id, body],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print(f"WARN: could not post comment: {res.stderr.strip()}", file=sys.stderr)
    else:
        print(f"Report posted as comment on {task_id}.")
    return res.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=None, help="kanban.db path "
                    "(default: $HERMES_KANBAN_DB or hermes home)")
    ap.add_argument("--task", default=None, help="audit a single card (and its events)")
    ap.add_argument("--since-days", type=int, default=None, help="only events from the last N days")
    ap.add_argument("--since-ts", type=int, default=None, help="only events at/after this unix ts")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of the text report")
    ap.add_argument("--post-to", default=None, metavar="TASK_ID",
                    help="post the text report as a comment on this card (e.g. the parent)")
    args = ap.parse_args()

    db_path = args.db or default_db_path()
    if not db_path.exists():
        print(f"ERROR: kanban db not found: {db_path}", file=sys.stderr)
        return 2

    since_ts = args.since_ts
    if args.since_days is not None:
        since_ts = int(time.time()) - args.since_days * 86400

    try:
        audit = Audit(db_path)
    except sqlite3.Error as exc:
        print(f"ERROR: cannot open {db_path}: {exc}", file=sys.stderr)
        return 2

    try:
        data = load_data(audit, args.task, since_ts)
        check_create_by(audit, data)
        check_claims(audit, data)
        check_parent_dispatch(audit, data)
        check_self_approval(audit, data)
        check_comments(audit, data)
        check_promotions(audit, data)
        log_reassignments(audit, data)
        count_unattributable(audit, data)
    finally:
        audit.close()

    window = (f"since {iso(since_ts)}" if since_ts else "all events")
    if args.task:
        window += f", task {args.task}"

    if args.json:
        errors = [f for f in audit.findings if f["severity"] == "ERROR"]
        print(json.dumps({"db": str(db_path), "window": window,
                          "events": len(data["events"]), "tasks": len(data["tasks"]),
                          "findings": audit.findings, "info": audit.info},
                         indent=2, ensure_ascii=False))
    else:
        print(render(audit, data, window))

    if args.post_to:
        rc = post_comment(args.post_to, render(audit, data, window))
        if rc != 0:
            return 2

    return 1 if any(f["severity"] == "ERROR" for f in audit.findings) else 0


if __name__ == "__main__":
    sys.exit(main())