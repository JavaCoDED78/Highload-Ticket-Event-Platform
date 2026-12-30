#!/usr/bin/env python3
"""Provision Hermes worker profiles from the repo kit (idempotent).

Reproduces the runtime worker setup that used to live only in
$HERMES_HOME/profiles: profile existence, canonical SOUL (repo is
canonical for agents 01-10), model/provider, and the least-privilege
toolset applied to the workers. Agent 00 (orchestrator) is skipped:
its runtime hermes/SOUL.md is canonical and it runs in the `default`
profile.

Canonical model/provider/base_url assume the local basalt endpoint
used by this project; override with --model/--provider/--base-url
for other environments.

Usage:
    python tools/provision_profiles.py --dry-run
    python tools/provision_profiles.py
    python tools/provision_profiles.py --hermes-home <path> --only backend-engineer

Exit code: 0 = provisioned and verified, 1 = verification failure,
2 = usage/environment error.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_MODEL = "Muse-Glimmer-1.5-30B-STQ-3.50bpw-Attn4.00"
DEFAULT_PROVIDER = "basalt"
DEFAULT_BASE_URL = "http://127.0.0.1:9033/v1"

BASE_TOOLSETS = ["code_execution", "file", "memory", "session_search",
                 "skills", "terminal", "todo"]
# Extra toolsets required per profile on top of BASE_TOOLSETS.
# (context_engine / web-search-plus are tolerated but not required:
# fresh profiles do not enable them by default.)
EXTRA_TOOLSETS = {
    "documentation-agent": ["web"],
    "domain-system-architect": ["web"],
    "security-engineer": ["security"],
}
# Toolsets that must never be enabled for workers (least privilege).
FORBIDDEN_TOOLSETS = ["browser", "clarify", "computer_use", "connections",
                      "cronjob", "delegation", "homeassistant", "image_gen",
                      "mobile_device", "tts", "vision", "web", "web-search-plus",
                      "security"]

DESCRIPTIONS = {
    "domain-system-architect": "Domain / system architect: DDD, modular monolith, architecture design and ADRs.",
    "backend-engineer": "Backend engineer: Java/Spring Boot services, Gradle, JUnit.",
    "workflow-engineer": "Workflow engineer: Temporal workflows and Activities.",
    "database-engineer": "Database engineer: PostgreSQL schema, migrations, query tuning.",
    "qa-test-engineer": "QA / test engineer: unit and integration tests, invariant coverage.",
    "code-reviewer": "Code reviewer: on-demand independent review of high-risk changes.",
    "platform-devops-engineer": "Platform / DevOps engineer: Docker, observability, deployment.",
    "security-engineer": "Security engineer: security review, secrets, access control.",
    "performance-engineer": "Performance engineer: load profiles, p95/p99, bottlenecks.",
    "documentation-agent": "Documentation agent: OpenAPI, runbooks, ADRs, diagrams.",
}


def resolve_hermes_home(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    env = os.environ.get("HERMES_HOME")
    if env:
        return Path(env)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "hermes"
    return Path.home() / ".hermes"


def create_profile(home: Path, profile: str, dry_run: bool) -> bool:
    """Create the profile; 'already exists' is tolerated (the CLI checks
    the default home regardless of HERMES_HOME, so a clean target home
    can still report a clash with an existing profile)."""
    if dry_run:
        print(f"DRY-RUN: hermes profile create {profile} "
              f"--description {DESCRIPTIONS[profile]}")
        return True
    env = dict(os.environ)
    env["HERMES_HOME"] = str(home).replace("\\", "/")
    res = subprocess.run(["hermes", "profile", "create", profile,
                          "--description", DESCRIPTIONS[profile]],
                         capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    if res.returncode != 0 and "already exists" not in (
            res.stdout + res.stderr):
        print(f"ERROR: profile create {profile} failed: "
              f"{res.stderr.strip() or res.stdout.strip()}", file=sys.stderr)
        return False
    return True


def ensure_plugin_toolset(home: Path, profile: str, toolset: str,
                          dry_run: bool) -> bool:
    """Add a plugin toolset (e.g. `security`) to platform_toolsets.cli.

    `hermes tools enable` only knows builtin toolsets; plugin toolsets
    are enabled by listing them in the profile's config.yaml. Insert
    the entry right under the `cli:` key, preserving the rest of the
    file (comments, ordering)."""
    config_path = home / "profiles" / profile / "config.yaml"
    if not config_path.exists():
        print(f"FAIL {profile}: {config_path} missing", file=sys.stderr)
        return False
    text = config_path.read_text(encoding="utf-8")
    if f"    - {toolset}\n" in text:
        return True
    marker = "platform_toolsets:\n  cli:\n"
    if marker not in text:
        print(f"FAIL {profile}: platform_toolsets.cli not found in "
              f"{config_path}", file=sys.stderr)
        return False
    if dry_run:
        print(f"DRY-RUN: add {toolset} to platform_toolsets.cli "
              f"in {config_path}")
        return True
    config_path.write_text(
        text.replace(marker, marker + f"    - {toolset}\n", 1),
        encoding="utf-8")
    return True


def run_hermes(home: Path, args: list[str], dry_run: bool) -> bool:
    cmd = ["hermes", *args]
    if dry_run:
        print(f"DRY-RUN: {' '.join(cmd)}")
        return True
    env = dict(os.environ)
    env["HERMES_HOME"] = str(home).replace("\\", "/")
    res = subprocess.run(cmd, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    if res.returncode != 0:
        print(f"ERROR: {' '.join(cmd)} failed: "
              f"{res.stderr.strip() or res.stdout.strip()}",
              file=sys.stderr)
        return False
    return True


def provision_one(home: Path, agent_dir: str, profile: str, model: str,
                  provider: str, base_url: str, dry_run: bool) -> bool:
    ok = True
    profile_dir = home / "profiles" / profile
    if not profile_dir.exists():
        print(f"CREATE {profile}")
        ok &= create_profile(home, profile, dry_run)
    else:
        print(f"EXISTS {profile}")

    source_soul = REPO_ROOT / "agents" / agent_dir / "SOUL.md"
    target_soul = profile_dir / "SOUL.md"
    if not dry_run and target_soul.exists() and \
            target_soul.read_bytes() == source_soul.read_bytes():
        print(f"  SOUL in sync")
    else:
        print(f"  COPY SOUL {source_soul} -> {target_soul}")
        if not dry_run:
            target_soul.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_soul, target_soul)

    for key, value in [("model.default", model), ("model.provider", provider),
                       ("model.base_url", base_url),
                       ("model.api_mode", "chat_completions")]:
        ok &= run_hermes(home, ["-p", profile, "config", "set", key, value],
                         dry_run)

    disable = [t for t in FORBIDDEN_TOOLSETS
               if t not in EXTRA_TOOLSETS.get(profile, [])]
    ok &= run_hermes(home, ["-p", profile, "tools", "disable",
                            "--platform", "cli", *disable], dry_run)
    # Fresh profiles do not enable role extras by default. `web` is a
    # builtin toolset (CLI enable); `security` is a plugin toolset and
    # must be listed in config.yaml directly.
    for extra in EXTRA_TOOLSETS.get(profile, []):
        if extra == "security":
            ok &= ensure_plugin_toolset(home, profile, extra, dry_run)
        else:
            ok &= run_hermes(home, ["-p", profile, "tools", "enable",
                                    "--platform", "cli", extra], dry_run)

    if dry_run:
        return ok

    env = dict(os.environ)
    env["HERMES_HOME"] = str(home).replace("\\", "/")
    res = subprocess.run(["hermes", "-p", profile, "config", "get",
                          "platform_toolsets", "--json"],
                         capture_output=True, text=True, env=env)
    try:
        enabled = json.loads(res.stdout)["cli"]
    except (json.JSONDecodeError, KeyError, IndexError):
        print(f"FAIL {profile}: cannot read platform_toolsets",
              file=sys.stderr)
        return False
    required = BASE_TOOLSETS + EXTRA_TOOLSETS.get(profile, [])
    leaked = [t for t in enabled
              if t in FORBIDDEN_TOOLSETS and t not in required]
    missing = [t for t in required if t not in enabled]
    if leaked or missing:
        print(f"FAIL {profile}: toolsets {enabled} "
              f"(forbidden enabled: {leaked}, missing required: {missing})",
              file=sys.stderr)
        return False
    if target_soul.read_bytes() != source_soul.read_bytes():
        print(f"FAIL {profile}: SOUL differs after provisioning",
              file=sys.stderr)
        return False
    print(f"  VERIFIED {profile}: toolsets and SOUL OK")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hermes-home", default=None,
                    help="Hermes home (default: $HERMES_HOME, "
                         "$LOCALAPPDATA/hermes, or ~/.hermes)")
    ap.add_argument("--only", action="append", default=[],
                    help="provision only this profile (repeatable)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--provider", default=DEFAULT_PROVIDER)
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    home = resolve_hermes_home(args.hermes_home)
    print(f"Hermes home: {home}")
    if not (REPO_ROOT / "agents").is_dir():
        print("ERROR: agents/ not found next to tools/", file=sys.stderr)
        return 2

    failures = 0
    for agent_path in sorted((REPO_ROOT / "agents").iterdir()):
        if not agent_path.is_dir() or not (agent_path / "SOUL.md").exists():
            continue
        if agent_path.name.startswith("00-"):
            print(f"SKIP {agent_path.name} (orchestrator: runtime "
                  f"hermes/SOUL.md is canonical, runs in `default`)")
            continue
        profile = agent_path.name.split("-", 1)[1]
        if args.only and profile not in args.only:
            continue
        if not provision_one(home, agent_path.name, profile, args.model,
                             args.provider, args.base_url, args.dry_run):
            failures += 1

    if args.dry_run:
        print("(dry run: nothing written)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
