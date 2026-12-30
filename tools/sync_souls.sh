#!/usr/bin/env bash
# Sync canonical SOULs from the repo (agents/<id>/SOUL.md) into Hermes
# runtime profiles (HERMES_HOME/profiles/<name>/SOUL.md).
#
# Scope:
#   - agents 01-10: copied repo -> profile (repo is canonical).
#   - agent 00 (orchestrator): NOT touched here. The runtime
#     hermes/SOUL.md is canonical for it; if check_soul_sync.sh reports
#     drift for 00, copy runtime -> repo manually after review.
#
# Usage:
#   bash tools/sync_souls.sh          # apply sync
#   bash tools/sync_souls.sh --dry-run # show what would change
#
# After syncing, restart worker sessions (or profiles) so they pick up
# the new SOUL at session start.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HERMES_HOME="${HERMES_HOME:-$LOCALAPPDATA/hermes}"
HERMES_HOME="${HERMES_HOME//\\//}"

AGENTS_DIR="$REPO_ROOT/agents"
PROFILES_DIR="$HERMES_HOME/profiles"

dry_run=0
[ "${1:-}" = "--dry-run" ] && dry_run=1

changed=0
skipped=0

for agent_path in "$AGENTS_DIR"/*/; do
  dir_name="$(basename "$agent_path")"
  repo_soul="$agent_path/SOUL.md"
  [ -f "$repo_soul" ] || continue

  if [ "$dir_name" = "00-tech-lead-orchestrator" ]; then
    echo "SKIP  00-tech-lead-orchestrator (runtime hermes/SOUL.md is canonical; handle manually)"
    skipped=$((skipped + 1))
    continue
  fi

  profile_name="${dir_name#*-}"
  profile_soul="$PROFILES_DIR/$profile_name/SOUL.md"

  if [ ! -d "$PROFILES_DIR/$profile_name" ]; then
    echo "ERR   $dir_name: profile '$profile_name' not found under $PROFILES_DIR"
    exit 2
  fi

  if [ -f "$profile_soul" ] && diff -q "$repo_soul" "$profile_soul" >/dev/null 2>&1; then
    echo "OK    $dir_name (already in sync)"
    continue
  fi

  if [ "$dry_run" -eq 1 ]; then
    echo "WOULD COPY  $repo_soul -> $profile_soul"
  else
    cp "$repo_soul" "$profile_soul"
    echo "COPIED  $dir_name -> profiles/$profile_name/SOUL.md"
  fi
  changed=$((changed + 1))
done

echo "---"
echo "changed: $changed, skipped: $skipped"
[ "$dry_run" -eq 1 ] && echo "(dry run: nothing written)"
exit 0