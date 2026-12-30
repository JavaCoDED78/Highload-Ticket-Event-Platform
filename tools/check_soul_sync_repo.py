#!/usr/bin/env python3
"""Repo-only SOUL bundle consistency check (CI-safe).

tools/check_soul_sync.sh compares repo SOULs with Hermes runtime profile
copies, which do not exist on a CI runner. This check covers what a
runner can verify:

  1. Every agents/<id>/SOUL.md is embedded verbatim in SOULS_ALL.md
     between its <!-- BEGIN <id> --> / <!-- END <id> --> markers.
  2. Every agent directory is listed in agents/SOULS_INDEX.md.

Exit code: 0 = consistent, 1 = drift.
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = REPO_ROOT / "agents"


def normalize(text: str) -> str:
    return text.strip()


def main() -> int:
    bundle = (REPO_ROOT / "SOULS_ALL.md").read_text(encoding="utf-8")
    index = (AGENTS_DIR / "SOULS_INDEX.md").read_text(encoding="utf-8")
    sections = dict(re.findall(
        r"<!-- BEGIN (\S+) -->\n(.*?)\n<!-- END \1 -->", bundle,
        flags=re.DOTALL))

    failures = []
    agent_dirs = sorted(p.name for p in AGENTS_DIR.iterdir()
                        if p.is_dir() and (p / "SOUL.md").exists())
    if not agent_dirs:
        print("FAIL: no agents/*/SOUL.md found", file=sys.stderr)
        return 1

    for agent_id in agent_dirs:
        if agent_id not in sections:
            failures.append(f"{agent_id}: missing BEGIN/END section "
                            f"in SOULS_ALL.md")
            continue
        canonical = normalize(
            (AGENTS_DIR / agent_id / "SOUL.md").read_text(encoding="utf-8"))
        if normalize(sections[agent_id]) != canonical:
            failures.append(f"{agent_id}: SOULS_ALL.md section differs "
                            f"from agents/{agent_id}/SOUL.md")
        if f"agents/{agent_id}/SOUL.md" not in index:
            failures.append(f"{agent_id}: not listed in "
                            f"agents/SOULS_INDEX.md")

    extra = sorted(set(sections) - set(agent_dirs))
    for agent_id in extra:
        failures.append(f"{agent_id}: section in SOULS_ALL.md has no "
                        f"agents/{agent_id}/SOUL.md")

    for failure in failures:
        print(f"FAIL {failure}", file=sys.stderr)
    if failures:
        print(f"RESULT: {len(failures)} SOUL bundle inconsistency(ies)",
              file=sys.stderr)
        return 1
    print(f"OK: {len(agent_dirs)} SOULs embedded in SOULS_ALL.md "
          f"and listed in SOULS_INDEX.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
