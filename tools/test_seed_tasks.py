#!/usr/bin/env python3
"""Unit tests for current_chat_id in tools/seed_tasks.py.

Regression: seeding must subscribe to the chat that actually invoked
the seed (HERMES_SESSION_CHAT_ID / HERMES_SESSION_ID), not to the
most recently active session in state.db — with several desktop
chats open the latter wakes the wrong Orchestrator session.

Run with:
    python -m unittest discover -s tools -p "test_*.py" -v
"""

import importlib.util
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "seed_tasks", Path(__file__).resolve().parent / "seed_tasks.py"
)
seed_tasks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed_tasks)

SESSION_VARS = ("HERMES_SESSION_CHAT_ID", "HERMES_SESSION_ID")


def _make_state_db(directory: Path, rows):
    """rows: list of (chat_id, last_activity_at)."""
    db = directory / "state.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE sessions (chat_id TEXT, source TEXT,"
        " archived INTEGER, last_activity_at INTEGER)"
    )
    for chat_id, last_activity_at in rows:
        con.execute(
            "INSERT INTO sessions VALUES (?, 'local', 0, ?)",
            (chat_id, last_activity_at),
        )
    con.commit()
    con.close()
    return db


class CurrentChatIdTest(unittest.TestCase):
    def setUp(self):
        self._saved = {var: os.environ.get(var) for var in SESSION_VARS}
        self._saved_home = os.environ.get("HERMES_HOME")
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["HERMES_HOME"] = self._tmp.name
        for var in SESSION_VARS:
            os.environ.pop(var, None)

    def tearDown(self):
        self._tmp.cleanup()
        for var, value in self._saved.items():
            if value is None:
                os.environ.pop(var, None)
            else:
                os.environ[var] = value
        if self._saved_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._saved_home

    def test_env_chat_id_wins_over_more_active_db_row(self):
        _make_state_db(Path(self._tmp.name), [("local-db-active", 9999)])
        os.environ["HERMES_SESSION_CHAT_ID"] = "local-calling-session"
        self.assertEqual(
            seed_tasks.current_chat_id(), "local-calling-session"
        )

    def test_env_session_id_used_when_chat_id_absent(self):
        _make_state_db(Path(self._tmp.name), [("local-db-active", 9999)])
        os.environ["HERMES_SESSION_ID"] = "local-fallback-env"
        self.assertEqual(seed_tasks.current_chat_id(), "local-fallback-env")

    def test_fallback_to_latest_active_db_row_without_env(self):
        _make_state_db(
            Path(self._tmp.name),
            [("local-old", 100), ("local-newest", 300), ("local-mid", 200)],
        )
        self.assertEqual(seed_tasks.current_chat_id(), "local-newest")

    def test_returns_none_without_env_and_without_db(self):
        self.assertIsNone(seed_tasks.current_chat_id())


class CardBodyRisksTest(unittest.TestCase):
    """Seeded card bodies must gate on the OQ/R register."""

    _task = {
        "id": "1.4-01", "text": "Do thing", "done_criterion": "Done",
        "checked": False, "review": False,
        "sprint": "Sprint 1", "block": "1.4",
        "block_title": "Test block", "block_deps": [],
    }
    _block = {
        "id": "1.4", "title": "Test block", "sprint": "Sprint 1",
        "deps": [],
    }

    def _assert_risks_gate(self, body):
        self.assertIn("docs/architecture/risks.md", body)
        self.assertIn("Deferred decisions", body)
        self.assertIn("OQ-<nn>", body)
        self.assertIn("none deferred", body)
        self.assertIn("never decide an Open OQ silently", body)

    def test_block_card_body_references_risks_and_deferred_decisions(self):
        body = seed_tasks.card_body_block(self._block, [self._task],
                                          "wt/block-1.4")
        self._assert_risks_gate(body)

    def test_task_card_body_references_risks_and_deferred_decisions(self):
        body = seed_tasks.card_body_task(self._task, "wt/1.4-01")
        self._assert_risks_gate(body)


if __name__ == "__main__":
    unittest.main()
