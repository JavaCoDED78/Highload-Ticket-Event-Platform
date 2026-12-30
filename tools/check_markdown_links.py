#!/usr/bin/env python3
"""Check that relative Markdown links resolve to existing files.

Only inline links of the form [text](target) are checked. External
(http/https/mailto) and pure-anchor targets are skipped; anchors on
relative targets are stripped before the existence check. Directories
are valid targets. Exit code: 0 = all links resolve, 1 = broken links.
"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SKIP_SCHEMES = {"http", "https", "mailto", "ftp"}


def main() -> int:
    broken = []
    for md in sorted(REPO_ROOT.rglob("*.md")):
        if ".git" in md.parts or ".worktrees" in md.parts:
            continue
        for match in LINK_RE.finditer(md.read_text(encoding="utf-8")):
            target = match.group(1).strip()
            if not target or target.startswith("#"):
                continue
            if urlparse(target).scheme in SKIP_SCHEMES:
                continue
            path_part = unquote(target.split("#", 1)[0])
            if not path_part:
                continue
            if not (md.parent / path_part).exists():
                broken.append(f"{md.relative_to(REPO_ROOT)}: {target}")

    for entry in broken:
        print(f"BROKEN {entry}", file=sys.stderr)
    if broken:
        print(f"RESULT: {len(broken)} broken relative link(s)",
              file=sys.stderr)
        return 1
    print("OK: all relative Markdown links resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main())
