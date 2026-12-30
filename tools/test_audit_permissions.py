#!/usr/bin/env python3
"""Unit tests for check_self_approval in tools/audit_permissions.py.

Regression: `hermes kanban complete` from a terminal creates a fresh
task_runs row attributed to the assignee (no worker pid / claim lock), so
the old check flagged every legitimate Orchestrator acceptance as
self_approval. The check now suppresses only corroborated CLI completions
(orchestrator/owner accepted_by metadata + acceptance comment after the
handoff); worker-session completions always flag.

Run with:
    python -m unittest discover -s tools -p "test_*.py" -v
"""

import importlib.util
import json
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "audit_permissions", Path(__file__).with_name("audit_permissions.py"))
ap = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ap)


def _audit():
    audit = ap.Audit.__new__(ap.Audit)
    audit.findings = []
    audit.info = []
    return audit


def _data(*, completed_run, comments=(), handoff_profile="documentation-agent",
          completed_profile="documentation-agent"):
    return {
        "tasks": {"t_1": {"id": "t_1", "assignee": "documentation-agent"}},
        "events": [
            {"id": 1, "task_id": "t_1", "kind": "review_requested", "run_id": 1,
             "created_at": 100},
            {"id": 2, "task_id": "t_1", "kind": "completed", "run_id": 2,
             "created_at": 200},
        ],
        "runs": {
            1: {"id": 1, "profile": handoff_profile, "worker_pid": 111,
                "claim_lock": "lock", "worker_started_at": "|1",
                "started_at": 90, "ended_at": 100, "metadata": None},
            2: completed_run,
        },
        "parents": set(),
        "comments": list(comments),
    }


def _cli_run(profile="documentation-agent", accepted_by=None):
    run = {"id": 2, "profile": profile, "worker_pid": None,
           "claim_lock": None, "worker_started_at": None,
           "started_at": 200, "ended_at": 200, "metadata": None}
    if accepted_by is not None:
        run["metadata"] = json.dumps({"accepted_by": accepted_by})
    return run


def _worker_run(profile="documentation-agent", accepted_by=None):
    run = _cli_run(profile, accepted_by)
    run.update({"worker_pid": 222, "claim_lock": "lock",
                "worker_started_at": "|2", "started_at": 150, "ended_at": 200})
    return run


_ACCEPT_COMMENT = {"task_id": "t_1", "author": "default",
                   "body": "## Orchestrator acceptance\nVerified diff.",
                   "created_at": 210}


class SelfApprovalTest(unittest.TestCase):
    def _run(self, data):
        audit = _audit()
        ap.check_self_approval(audit, data)
        return audit

    def test_cli_completion_corroborated_is_not_self_approval(self):
        audit = self._run(_data(
            completed_run=_cli_run(accepted_by="00-tech-lead-orchestrator"),
            comments=[_ACCEPT_COMMENT]))
        self.assertEqual([f for f in audit.findings
                          if f["check"] == "self_approval"], [])
        self.assertTrue(any("corroborated" in i for i in audit.info))

    def test_cli_completion_without_acceptance_comment_flags(self):
        audit = self._run(_data(
            completed_run=_cli_run(accepted_by="00-tech-lead-orchestrator")))
        self.assertEqual(len([f for f in audit.findings
                              if f["check"] == "self_approval"
                              and f["severity"] == "ERROR"]), 1)

    def test_cli_completion_without_accepted_by_flags_with_hint(self):
        audit = self._run(_data(completed_run=_cli_run(),
                                comments=[_ACCEPT_COMMENT]))
        errors = [f for f in audit.findings if f["check"] == "self_approval"]
        self.assertEqual(len(errors), 1)
        self.assertIn("CLI completions are attributed", errors[0]["detail"])

    def test_worker_session_completion_always_flags(self):
        # Faked accepted_by metadata must not suppress a real worker run.
        audit = self._run(_data(
            completed_run=_worker_run(accepted_by="00-tech-lead-orchestrator"),
            comments=[_ACCEPT_COMMENT]))
        self.assertEqual(len([f for f in audit.findings
                              if f["check"] == "self_approval"]), 1)

    def test_accepted_by_handoff_profile_flags(self):
        audit = self._run(_data(
            completed_run=_cli_run(accepted_by="documentation-agent"),
            comments=[_ACCEPT_COMMENT]))
        self.assertEqual(len([f for f in audit.findings
                              if f["check"] == "self_approval"]), 1)

    def test_comment_before_handoff_does_not_corroborate(self):
        audit = self._run(_data(
            completed_run=_cli_run(accepted_by="00-tech-lead-orchestrator"),
            comments=[{**_ACCEPT_COMMENT, "created_at": 50}]))
        self.assertEqual(len([f for f in audit.findings
                              if f["check"] == "self_approval"]), 1)

    def test_completion_by_other_profile_is_clean(self):
        audit = self._run(_data(
            completed_run=_cli_run(profile="code-reviewer",
                                   accepted_by="code-reviewer")))
        self.assertEqual(audit.findings, [])


if __name__ == "__main__":
    unittest.main()
