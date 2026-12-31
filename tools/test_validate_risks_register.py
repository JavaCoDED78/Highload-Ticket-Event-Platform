#!/usr/bin/env python3
"""Unit tests for tools/validate_risks_register.py.

Run with:
    python -m unittest discover -s tools -p "test_*.py" -v
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "validate_risks_register", _TOOLS / "validate_risks_register.py")
validator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validator)


def make_row(entry_id, owner="`02-backend-engineer`", status="Open",
             gate="TBD — ADR"):
    return (f"| {entry_id} | Question | Spec §20.1 | {owner} "
            f"| {status} | {gate} |")


VALID_DOC = "\n".join([
    "# Open Questions and Risks Register",
    "",
    "| ID | Question | Source | Owner | Status | Closing ADR / evidence |",
    "|---|---|---|---|---|---|",
    make_row("OQ-01"),
    make_row("OQ-02"),
    "",
    "| ID | Risk | Invariant at stake | Owner | Status | Mitigation / verification |",
    "|---|---|---|---|---|---|",
    make_row("R-01"),
    "",
])


def run_cli(path, map_path=None):
    # Isolate register-only CLI tests from the real default map: a
    # non-existent --map is skipped, so these tests exercise only the
    # register in ``path`` regardless of tools/risks_task_map.json.
    if map_path is None:
        map_path = Path(path).parent / "no-such-map.json"
    return subprocess.run(
        [sys.executable, str(_TOOLS / "validate_risks_register.py"),
         "--path", str(path), "--map", str(map_path)],
        capture_output=True, text=True, encoding="utf-8")


class ValidateTextTest(unittest.TestCase):
    def test_valid_register_passes(self):
        self.assertEqual(validator.validate_text(VALID_DOC), [])

    def test_duplicate_id_fails(self):
        doc = "\n".join([make_row("OQ-01"), make_row("OQ-01")])
        violations = validator.validate_text(doc)
        self.assertTrue(any("duplicate" in v and "OQ-01" in v
                            for v in violations), violations)

    def test_gap_fails(self):
        doc = "\n".join([make_row("OQ-01"), make_row("OQ-03")])
        violations = validator.validate_text(doc)
        self.assertTrue(any("contiguous" in v and "OQ-02" in v
                            for v in violations), violations)

    def test_five_cell_row_fails(self):
        doc = "| OQ-01 | Question | Spec §20.1 | `02-backend-engineer` | Open |"
        violations = validator.validate_text(doc)
        self.assertTrue(any("5 cells" in v for v in violations), violations)

    def test_empty_owner_fails(self):
        violations = validator.validate_text(make_row("OQ-01", owner=""))
        self.assertTrue(any("Owner is empty" in v for v in violations),
                        violations)

    def test_non_backticked_owner_fails(self):
        violations = validator.validate_text(
            make_row("OQ-01", owner="02-backend-engineer"))
        self.assertTrue(any("not a backticked profile" in v
                            for v in violations), violations)

    def test_in_progress_status_passes(self):
        violations = validator.validate_text(
            make_row("OQ-01", status="In progress"))
        self.assertEqual(violations, [])

    def test_bad_status_fails(self):
        violations = validator.validate_text(
            make_row("OQ-01", status="Pending"))
        self.assertTrue(any("Status" in v for v in violations), violations)

    def test_empty_closing_gate_fails(self):
        violations = validator.validate_text(make_row("OQ-01", gate=""))
        self.assertTrue(any("closing-gate" in v for v in violations),
                        violations)

    def test_non_increasing_order_fails(self):
        doc = "\n".join([make_row("OQ-02"), make_row("OQ-01")])
        violations = validator.validate_text(doc)
        self.assertTrue(any("strictly increasing" in v for v in violations),
                        violations)

    def test_closed_with_tbd_gate_fails(self):
        violations = validator.validate_text(
            make_row("OQ-01", status="Closed", gate="TBD — ADR"))
        self.assertTrue(any("Closed" in v and "TBD" in v
                            for v in violations), violations)

    def test_closed_with_lowercase_tbd_gate_fails(self):
        violations = validator.validate_text(
            make_row("OQ-01", status="Closed", gate="tbd — ADR"))
        self.assertTrue(any("Closed" in v and "TBD" in v
                            for v in violations), violations)

    def test_closed_with_real_gate_passes(self):
        violations = validator.validate_text(
            make_row("OQ-01", status="Closed", gate="ADR-010"))
        self.assertEqual(violations, [])


class ValidateMapTest(unittest.TestCase):
    REGISTER_IDS = {"OQ-01", "OQ-02", "R-01"}

    def _map(self, tasks):
        return json.dumps({"tasks": tasks})

    def test_valid_map_passes(self):
        violations = validator.validate_map(
            self._map({"1.4-02": ["OQ-01", "OQ-02"]}), self.REGISTER_IDS)
        self.assertEqual(violations, [])

    def test_unknown_entry_id_fails(self):
        violations = validator.validate_map(
            self._map({"1.4-02": ["OQ-99"]}), self.REGISTER_IDS)
        self.assertTrue(any("OQ-99" in v and "not present" in v
                            for v in violations), violations)

    def test_duplicate_in_list_fails(self):
        violations = validator.validate_map(
            self._map({"1.4-02": ["OQ-01", "OQ-01"]}), self.REGISTER_IDS)
        self.assertTrue(any("duplicate" in v and "OQ-01" in v
                            for v in violations), violations)

    def test_malformed_json_fails(self):
        violations = validator.validate_map("{not json", self.REGISTER_IDS)
        self.assertTrue(any("malformed" in v or "JSON" in v
                            for v in violations), violations)

    def test_non_object_top_level_fails(self):
        violations = validator.validate_map(json.dumps(["tasks"]),
                                            self.REGISTER_IDS)
        self.assertTrue(any("object" in v for v in violations), violations)

    def test_missing_tasks_object_fails(self):
        violations = validator.validate_map(
            json.dumps({"_comment": "only"}), self.REGISTER_IDS)
        self.assertTrue(any("tasks" in v for v in violations), violations)

    def test_bad_task_key_fails(self):
        violations = validator.validate_map(
            self._map({"1.4": ["OQ-01"]}), self.REGISTER_IDS)
        self.assertTrue(any("1.4" in v and "task" in v.lower()
                            for v in violations), violations)

    def test_empty_list_fails(self):
        violations = validator.validate_map(
            self._map({"1.4-02": []}), self.REGISTER_IDS)
        self.assertTrue(any("empty" in v or "non-empty" in v
                            for v in violations), violations)

    def test_non_list_value_fails(self):
        violations = validator.validate_map(
            self._map({"1.4-02": "OQ-01"}), self.REGISTER_IDS)
        self.assertTrue(any("non-empty list" in v for v in violations),
                        violations)


class CliTest(unittest.TestCase):
    def test_valid_file_exits_zero_and_reports_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "risks.md"
            path.write_text(VALID_DOC, encoding="utf-8")
            result = run_cli(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RESULT: OK", result.stdout)
        self.assertIn("OQ: 2", result.stdout)
        self.assertIn("R: 1", result.stdout)

    def test_invalid_file_exits_one_and_lists_violation(self):
        doc = "\n".join([make_row("OQ-01"), make_row("OQ-01")])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "risks.md"
            path.write_text(doc, encoding="utf-8")
            result = run_cli(path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate", result.stderr)


class CliMapTest(unittest.TestCase):
    def test_valid_map_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "risks.md"
            path.write_text(VALID_DOC, encoding="utf-8")
            map_path = Path(tmp) / "map.json"
            map_path.write_text(
                json.dumps({"tasks": {"1.4-02": ["OQ-01", "OQ-02"]}}),
                encoding="utf-8")
            result = run_cli(path, map_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RESULT: OK", result.stdout)
        self.assertIn("MAP: OK", result.stdout)

    def test_unknown_entry_in_map_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "risks.md"
            path.write_text(VALID_DOC, encoding="utf-8")
            map_path = Path(tmp) / "bad_map.json"
            map_path.write_text(
                json.dumps({"tasks": {"1.4-02": ["OQ-99"]}}),
                encoding="utf-8")
            result = run_cli(path, map_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("OQ-99", result.stderr)

    def test_missing_map_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "risks.md"
            path.write_text(VALID_DOC, encoding="utf-8")
            result = run_cli(path, Path(tmp) / "absent.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RESULT: OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
