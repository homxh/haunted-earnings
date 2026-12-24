import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import validate_data


class NumericClaimIdTests(unittest.TestCase):
    def test_cli_reports_field_errors_for_numeric_claim_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            finding = {"claim_ids": [1], "quote": ""}
            ticker = {"ticker": "ABC", "findings": [finding]}
            path.write_text(json.dumps({"tickers": [ticker]}))

            for paths, location in [
                ([path], "ABC 1"),
                ([validate_data.DEFAULT, path], "ABC 1 (removed)"),
            ]:
                with self.subTest(location=location):
                    result = subprocess.run(
                        [sys.executable, validate_data.__file__, *paths],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stderr, "")
                    self.assertIn(f"FAIL: {location}: 'quote' missing or empty", result.stdout)
