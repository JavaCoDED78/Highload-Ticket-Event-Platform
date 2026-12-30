#!/usr/bin/env python3
"""Unit tests for the review-lane guard in tools/dispatch_next.py.

The Kanban CLI is stubbed; no board is touched. Run with:
    python -m unittest discover -s tools -p "test_*.py" -v
"""

import importlib.util
import json
import subprocess
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "dispatch_next", Path(__file__).with_name("dispatch_next.py"))
dn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dn)

_SHOW = {
    "t_impl": {"events": [{"kind": "review_requested",
                           "payload": {"implementer": "backend-engineer"}}],
               "runs": []},
    "t_run_fallback": {"events": [], "runs": [
        {"outcome": "review_requested", "profile": "qa-test-engineer"}]},
    "t_unknown": {"events": [], "runs": []},
}


def _fake_kanban(args):
    if args[0] == "show":
        return subprocess.CompletedProcess(
            args, 0, json.dumps(_SHOW[args[1]]), "")
    return subprocess.CompletedProcess(args, 0, "[]", "")


class HandoffAuthorTest(unittest.TestCase):
    def setUp(self):
        dn.kanban = _fake_kanban

    def test_event_implementer(self):
        self.assertEqual(dn.handoff_author("t_impl"), "backend-engineer")

    def test_run_fallback(self):
        self.assertEqual(dn.handoff_author("t_run_fallback"),
                         "qa-test-engineer")

    def test_unknown(self):
        self.assertIsNone(dn.handoff_author("t_unknown"))


class ReviewGuardTest(unittest.TestCase):
    def setUp(self):
        dn.kanban = _fake_kanban

    def test_no_review_mode_blocks_any_review_task(self):
        task = {"id": "t_impl", "assignee": "backend-engineer"}
        self.assertTrue(dn.review_guard([task], False, "code-reviewer", 1))

    def test_no_review_mode_allows_empty_review(self):
        self.assertEqual(dn.review_guard([], False, "code-reviewer", 1), [])

    def test_review_allows_reviewer_not_author(self):
        task = {"id": "t_impl", "assignee": "code-reviewer"}
        self.assertEqual(dn.review_guard([task], True, "code-reviewer", 1), [])

    def test_review_blocks_self_review(self):
        task = {"id": "t_impl", "assignee": "backend-engineer"}
        self.assertTrue(dn.review_guard([task], True, "code-reviewer", 1))

    def test_review_blocks_non_reviewer_assignee(self):
        task = {"id": "t_impl", "assignee": "qa-test-engineer"}
        self.assertTrue(dn.review_guard([task], True, "code-reviewer", 1))

    def test_review_blocks_unknown_author(self):
        task = {"id": "t_unknown", "assignee": "code-reviewer"}
        self.assertTrue(dn.review_guard([task], True, "code-reviewer", 1))

    def test_review_requires_max_1(self):
        task = {"id": "t_impl", "assignee": "code-reviewer"}
        self.assertTrue(dn.review_guard([task], True, "code-reviewer", 2))

    def test_review_requires_a_review_task(self):
        self.assertTrue(dn.review_guard([], True, "code-reviewer", 1))


if __name__ == "__main__":
    unittest.main()
