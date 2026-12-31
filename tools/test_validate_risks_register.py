#!/usr/bin/env python3
"""Unit tests for tools/validate_risks_register.py.

Run with:
    python -m unittest discover -s tools -p "test_*.py" -v
"""

import importlib.util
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


def run_cli(path):
    return subprocess.run(
        [sys.executable, str(_TOOLS / "validate_risks_register.py"),
         "--path", str(path)],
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


if __name__ == "__main__":
    unittest.main()
