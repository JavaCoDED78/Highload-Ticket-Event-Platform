#!/usr/bin/env bash
# Check SOUL drift between repo canonical (agents/<id>/SOUL.md) and Hermes
# runtime profiles (HERMES_HOME/profiles/<name>/SOUL.md).
#
# Direction of truth:
#   - agents 01-10: repo is canonical (repo -> profiles).
#   - agent 00 (orchestrator): runtime hermes/SOUL.md is canonical
#     (runtime -> repo); drift is reported, not auto-fixed here.
#
# Exit code: 0 = in sync, 1 = drift detected, 2 = usage/environment error.
# Run after any kit change: bash tools/check_soul_sync.sh

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HERMES_HOME="${HERMES_HOME:-$LOCALAPPDATA/hermes}"
HERMES_HOME="${HERMES_HOME//\\//}"

AGENTS_DIR="$REPO_ROOT/agents"
PROFILES_DIR="$HERMES_HOME/profiles"
RUNTIME_SOUL="$HERMES_HOME/SOUL.md"

fail=0
checked=0

map_profile() {
  # agents/NN-<name>/SOUL.md -> <name> (strip numeric prefix)
  local dir_name="$1"
  echo "${dir_name#*-}"
}

for agent_path in "$AGENTS_DIR"/*/; do
  dir_name="$(basename "$agent_path")"
  repo_soul="$agent_path/SOUL.md"
  [ -f "$repo_soul" ] || continue

  if [ "$dir_name" = "00-tech-lead-orchestrator" ]; then
    # Orchestrator: runtime is canonical, repo may lag. Report only.
    if [ ! -f "$RUNTIME_SOUL" ]; then
      echo "WARN  00: runtime SOUL not found at $RUNTIME_SOUL (skipped)"
      continue
    fi
    checked=$((checked + 1))
    if diff -q "$repo_soul" "$RUNTIME_SOUL" >/dev/null 2>&1; then
      echo "OK    00-tech-lead-orchestrator == runtime hermes/SOUL.md"
    else
      echo "DRIFT 00-tech-lead-orchestrator: runtime $RUNTIME_SOUL differs from repo (runtime is canonical; copy runtime -> repo)"
      fail=1
    fi
    continue
  fi

  profile_name="$(map_profile "$dir_name")"
  profile_soul="$PROFILES_DIR/$profile_name/SOUL.md"

  if [ ! -d "$PROFILES_DIR/$profile_name" ]; then
    echo "MISS  $dir_name: profile '$profile_name' not found under $PROFILES_DIR"
    fail=1
    continue
  fi
  if [ ! -f "$profile_soul" ]; then
    echo "MISS  $dir_name: $profile_soul does not exist"
    fail=1
    continue
  fi

  checked=$((checked + 1))
  if diff -q "$repo_soul" "$profile_soul" >/dev/null 2>&1; then
    echo "OK    $dir_name == profiles/$profile_name/SOUL.md"
  else
    echo "DRIFT $dir_name != profiles/$profile_name/SOUL.md (repo is canonical; run tools/sync_souls.sh)"
    fail=1
  fi
done

echo "---"
echo "checked: $checked"
if [ "$fail" -ne 0 ]; then
  echo "RESULT: DRIFT DETECTED"
  exit 1
fi
echo "RESULT: all SOULs in sync"