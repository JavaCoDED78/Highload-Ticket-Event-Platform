#!/usr/bin/env python3
"""Validate the OQ/R register in docs/architecture/risks.md.

Checks every ``| OQ-<nn> |`` / ``| R-<nn> |`` table row for:

- duplicate IDs;
- IDs within a prefix not strictly increasing in file order;
- numeric IDs not contiguous from ``01`` within a prefix;
- rows not having exactly 6 cells;
- Owner empty or not a backticked profile (e.g. `` `02-backend-engineer` ``);
- Status other than ``Open``, ``In progress`` or ``Closed``;
- an empty closing-gate cell.

Exit code: 0 = register is valid, 1 = one or more violations (each
listed). On success prints ``RESULT: OK`` with the OQ and R counts.
Stdlib only.
"""

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = "docs/architecture/risks.md"
ROW_RE = re.compile(r"^\|\s*(OQ|R)-(\d+)\s*\|")
OWNER_RE = re.compile(r"^`[^`\s]+`$")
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


def resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--path", default=DEFAULT_PATH,
                    help="register path (default: %(default)s, "
                         "relative to the repo root)")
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
