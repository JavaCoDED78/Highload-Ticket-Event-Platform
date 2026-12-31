#!/usr/bin/env python3
"""Validate the OQ/R register in docs/architecture/risks.md.

Checks every ``| OQ-<nn> |`` / ``| R-<nn> |`` table row for:

- duplicate IDs;
- IDs within a prefix not strictly increasing in file order;
- numeric IDs not contiguous from ``01`` within a prefix;
- rows not having exactly 6 cells;
- Owner empty or not a backticked profile (e.g. `` `02-backend-engineer` ``);
- Status other than ``Open``, ``In progress`` or ``Closed``;
- an empty closing-gate cell;
- a ``Closed`` row whose closing-gate cell contains ``TBD``.

The task-to-entry map in ``tools/risks_task_map.json`` (``--map``) is
validated against the register IDs: malformed JSON, a non-object top
level, a missing ``tasks`` object, bad task keys, non-non-empty-list
values, duplicate entry IDs within a list, and entry IDs not present
in the register are violations.

Exit code: 0 = register (and map, when present) is valid, 1 = one or
more violations (each listed). On success prints ``RESULT: OK`` with
the OQ and R counts. Stdlib only.
"""

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = "docs/architecture/risks.md"
DEFAULT_MAP_PATH = "tools/risks_task_map.json"
ROW_RE = re.compile(r"^\|\s*(OQ|R)-(\d+)\s*\|")
OWNER_RE = re.compile(r"^`[^`\s]+`$")
TASK_KEY_RE = re.compile(r"^\d+\.\d+-\d+$")
VALID_STATUSES = {"Open", "In progress", "Closed"}
EXPECTED_CELLS = 6


def split_cells(line: str) -> list[str]:
    """Split a Markdown table row into stripped cells.

    Leading/trailing pipes produce empty outer segments that are
    discarded; a trailing pipe is the norm for register rows.
    """
    parts = line.split("|")
    if parts and not parts[0].strip():
        parts = parts[1:]
    if parts and not parts[-1].strip():
        parts = parts[:-1]
    return [part.strip() for part in parts]


def validate_text(text: str) -> list[str]:
    """Return one violation string per problem found in ``text``."""
    violations: list[str] = []
    seen: set[tuple[str, int]] = set()
    max_seen: dict[str, int] = {}
    numbers: dict[str, list[int]] = {"OQ": [], "R": []}

    for lineno, line in enumerate(text.splitlines(), start=1):
        match = ROW_RE.match(line)
        if not match:
            continue
        prefix, digits = match.group(1), match.group(2)
        number = int(digits)
        entry_id = f"{prefix}-{digits}"
        key = (prefix, number)
        if key in seen:
            violations.append(
                f"line {lineno}: duplicate ID {entry_id}")
        seen.add(key)
        previous_max = max_seen.get(prefix)
        if previous_max is not None and number <= previous_max:
            violations.append(
                f"line {lineno}: {prefix} IDs not strictly increasing "
                f"in file order: {entry_id} follows {prefix}-{previous_max:02d}")
        max_seen[prefix] = max(previous_max or 0, number)
        numbers[prefix].append(number)

        cells = split_cells(line)
        if len(cells) != EXPECTED_CELLS:
            violations.append(
                f"line {lineno}: {entry_id} row has {len(cells)} cells, "
                f"expected exactly {EXPECTED_CELLS}")
            continue
        owner, status, closing_gate = cells[3], cells[4], cells[5]
        if not owner:
            violations.append(
                f"line {lineno}: {entry_id} Owner is empty")
        elif not OWNER_RE.match(owner):
            violations.append(
                f"line {lineno}: {entry_id} Owner {owner!r} is not a "
                "backticked profile")
        if status not in VALID_STATUSES:
            violations.append(
                f"line {lineno}: {entry_id} Status {status!r} is not "
                "'Open', 'In progress' or 'Closed'")
        if not closing_gate:
            violations.append(
                f"line {lineno}: {entry_id} closing-gate cell is empty")
        elif status == "Closed" and "tbd" in closing_gate.lower():
            violations.append(
                f"line {lineno}: {entry_id} is Closed but closing-gate "
                "cell contains 'TBD'")

    for prefix in ("OQ", "R"):
        found = numbers[prefix]
        if found:
            missing = sorted(set(range(1, max(found) + 1)) - set(found))
            if missing:
                violations.append(
                    f"{prefix} IDs are not contiguous from 01: "
                    f"missing {', '.join(f'{prefix}-{n:02d}' for n in missing)}")
    return violations


def count_entries(text: str) -> dict[str, int]:
    counts = {"OQ": 0, "R": 0}
    for line in text.splitlines():
        match = ROW_RE.match(line)
        if match:
            counts[match.group(1)] += 1
    return counts


def register_entry_ids(text: str) -> set[str]:
    """Return the set of entry IDs (``OQ-<nn>`` / ``R-<nn>``) in ``text``."""
    ids: set[str] = set()
    for line in text.splitlines():
        match = ROW_RE.match(line)
        if match:
            ids.add(f"{match.group(1)}-{match.group(2)}")
    return ids


def validate_map(map_text: str, register_ids: set[str]) -> list[str]:
    """Return one violation string per problem found in a task map.

    ``map_text`` is the raw JSON of ``tools/risks_task_map.json`` and
    ``register_ids`` the entry IDs present in the register. The map
    must be a JSON object with a ``tasks`` object mapping task IDs
    matching ``^\\d+\\.\\d+-\\d+$`` to non-empty, duplicate-free lists
    of entry IDs present in the register.
    """
    try:
        data = json.loads(map_text)
    except json.JSONDecodeError as exc:
        return [f"malformed JSON in task map: {exc}"]
    if not isinstance(data, dict):
        return ["task map top level is not a JSON object"]
    tasks = data.get("tasks")
    if not isinstance(tasks, dict):
        return ["task map is missing a 'tasks' object"]
    violations: list[str] = []
    for task_id, entry_ids in tasks.items():
        if not isinstance(task_id, str) or not TASK_KEY_RE.match(task_id):
            violations.append(
                f"task map: bad task key {task_id!r} "
                "(expected ^\\d+\\.\\d+-\\d+$)")
            continue
        if not isinstance(entry_ids, list) or not entry_ids:
            violations.append(
                f"task map: {task_id} value is not a non-empty list")
            continue
        seen: set[str] = set()
        for entry_id in entry_ids:
            if not isinstance(entry_id, str):
                violations.append(
                    f"task map: {task_id} entry ID {entry_id!r} "
                    "is not a string / not present in the register")
                continue
            if entry_id in seen:
                violations.append(
                    f"task map: {task_id} duplicate entry ID {entry_id} "
                    "within its list")
            seen.add(entry_id)
            if entry_id not in register_ids:
                violations.append(
                    f"task map: {task_id} entry ID {entry_id} "
                    "is not present in the register")
    return violations


def resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--path", default=DEFAULT_PATH,
                    help="register path (default: %(default)s, "
                         "relative to the repo root)")
    ap.add_argument("--map", default=DEFAULT_MAP_PATH,
                    help="task map path (default: %(default)s, "
                         "relative to the repo root); skipped if absent")
    args = ap.parse_args(argv)
    path = resolve_path(args.path)
    if not path.exists():
        print(f"ERROR: register not found: {path}", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    violations = validate_text(text)
    if violations:
        for violation in violations:
            print(f"ERROR: {violation}", file=sys.stderr)
        print(f"RESULT: FAIL — {len(violations)} violation(s)",
              file=sys.stderr)
        return 1
    counts = count_entries(text)
    print(f"RESULT: OK — OQ: {counts['OQ']}, R: {counts['R']}")
    map_path = resolve_path(args.map)
    if not map_path.exists():
        print(f"MAP: skipped — map not found: {map_path}")
        return 0
    map_violations = validate_map(map_path.read_text(encoding="utf-8"),
                                  register_entry_ids(text))
    if map_violations:
        for violation in map_violations:
            print(f"ERROR: {violation}", file=sys.stderr)
        print(f"MAP: FAIL — {len(map_violations)} violation(s)",
              file=sys.stderr)
        return 1
    try:
        task_count = len(json.loads(map_path.read_text(encoding="utf-8"))
                         .get("tasks", {}))
    except json.JSONDecodeError:
        task_count = 0
    print(f"MAP: OK — {task_count} task(s) mapped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
