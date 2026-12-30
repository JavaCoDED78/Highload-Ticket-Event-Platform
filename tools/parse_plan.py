#!/usr/bin/env python3
"""Parse docs/plan/sprints_v2_14.md into a machine-readable manifest.

Output: tools/plan_manifest.json (or --json to stdout).
Regenerate after any plan edit; never hand-edit the manifest.

Usage:
    python tools/parse_plan.py            # write tools/plan_manifest.json
    python tools/parse_plan.py --json     # print manifest to stdout
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_PATH = REPO_ROOT / "docs" / "plan" / "sprints_v2_14.md"
MANIFEST_PATH = Path(__file__).resolve().parent / "plan_manifest.json"

SPRINT_RE = re.compile(r"^## (.+)$")
BLOCK_RE = re.compile(r"^### (\d+(?:\.\d+)*)\.?\s*(.*)$")
DEPS_RE = re.compile(r"^\*Зависит от:\s*(.+?)\s*·\s*задач:\s*(\d+)\*$")
TASK_RE = re.compile(r"^- \[( |x)\] \*\*(\d+(?:\.\d+)*-\d+)\*\*\s*(.*)$")
REVIEW_MARK = "\U0001F50D"  # 🔍
DONE_SPLIT = "*Готово:*"


def parse_plan(text: str) -> dict:
    sprints = []
    sprint = None
    block = None

    for line in text.splitlines():
        sprint_m = SPRINT_RE.match(line)
        if sprint_m:
            title = sprint_m.group(1).strip()
            if title == "Карта спринтов":
                sprint, block = None, None
                continue
            sprint = {"title": title, "blocks": []}
            sprints.append(sprint)
            block = None
            continue

        block_m = BLOCK_RE.match(line)
        if block_m and sprint is not None:
            block = {
                "id": block_m.group(1),
                "title": block_m.group(2).strip(),
                "deps": [],
                "tasks": [],
            }
            sprint["blocks"].append(block)
            continue

        if block is not None:
            deps_m = DEPS_RE.match(line.strip())
            if deps_m:
                deps_raw = deps_m.group(1).strip()
                block["deps"] = [] if deps_raw == "—" else [
                    d.strip() for d in deps_raw.split(",") if d.strip()
                ]
                continue

            task_m = TASK_RE.match(line)
            if task_m:
                checked, task_id, rest = task_m.groups()
                review = REVIEW_MARK in rest
                text_body = rest.replace(REVIEW_MARK, " ").strip()
                if DONE_SPLIT in text_body:
                    task_text, done_criterion = text_body.split(DONE_SPLIT, 1)
                    task_text = task_text.strip().rstrip(".")
                    done_criterion = done_criterion.strip()
                else:
                    task_text, done_criterion = text_body, ""
                block["tasks"].append({
                    "id": task_id,
                    "text": task_text,
                    "done_criterion": done_criterion,
                    "review": review,
                    "checked": checked == "x",
                })

    return {"source": str(PLAN_PATH.relative_to(REPO_ROOT)).replace("\\", "/"), "sprints": sprints}


def git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
    except Exception:
        return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="print manifest to stdout")
    args = ap.parse_args()

    if not PLAN_PATH.exists():
        print(f"ERROR: plan not found: {PLAN_PATH}", file=sys.stderr)
        return 2

    manifest = parse_plan(PLAN_PATH.read_text(encoding="utf-8"))
    manifest["source_commit"] = git_sha()

    n_blocks = sum(len(s["blocks"]) for s in manifest["sprints"])
    n_tasks = sum(len(b["tasks"]) for s in manifest["sprints"] for b in s["blocks"])
    n_review = sum(1 for s in manifest["sprints"] for b in s["blocks"]
                   for t in b["tasks"] if t["review"])
    n_done = sum(1 for s in manifest["sprints"] for b in s["blocks"]
                 for t in b["tasks"] if t["checked"])

    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        MANIFEST_PATH.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {MANIFEST_PATH.relative_to(REPO_ROOT)}")

    print(f"sprints: {len(manifest['sprints'])}, blocks: {n_blocks}, "
          f"tasks: {n_tasks} (done: {n_done}, review: {n_review})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())