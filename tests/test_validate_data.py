from copy import deepcopy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import validate_data


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.finding = {
            "claim_ids": ["a", "b"],
            "finding": "Lease renewed",
            "category": "leases",
            "quote": "Our lease was renewed.",
            "accession": "sample",
            "char_offset": 0,
            "numbers_covered": [],
        }
        self.current = {
            "meta": {"display_tickers": 1, "display_findings": 1, "categories": {"leases": 1}},
            "tickers": [{"ticker": "ABC", "display_count": 1, "findings": [self.finding]}],
        }
        self.ghost = dict(self.finding, closest_current=None)
        self.match = dict(self.finding, closest_current={"finding": "New terms"})
        self.removed = {
            "meta": {"removed_findings": 2, "no_counterpart": 1},
            "tickers": [{"ticker": "ABC", "removed_count": 2, "findings": [self.ghost, self.match]}],
        }

    def test_valid_records_and_counterparts(self):
        self.assertEqual(validate_data.validate(self.current), [])
        self.assertEqual(validate_data.validate_removed(self.removed, {"leases"}), [])

    def test_repeated_validation_preserves_inputs_and_diagnostics(self):
        self.finding["quote"] = ""
        self.match["quote"] = ""
        for validate, data, location in (
            (validate_data.validate, self.current, "ABC a,b"),
            (validate_data.validate_removed, self.removed, "ABC a,b (removed)"),
        ):
            with self.subTest(dataset=validate.__name__):
                original = deepcopy(data)
                for _ in range(2):
                    self.assertEqual(validate(data), [f"{location}: 'quote' missing or empty"])
                    self.assertEqual(data, original)

    def test_empty_ticker_lists_with_zero_totals(self):
        self.assertEqual(validate_data.validate({
            "tickers": [], "meta": {"display_tickers": 0, "display_findings": 0},
        }), [])
        self.assertEqual(validate_data.validate_removed({
            "tickers": [], "meta": {"removed_findings": 0, "no_counterpart": 0},
        }), [])

    def test_empty_findings_with_zero_counts(self):
        self.current["tickers"][0].update(findings=[], display_count=0)
        self.current["meta"].update(display_findings=0, categories={})
        self.removed["tickers"][0].update(findings=[], removed_count=0)
        self.removed["meta"].update(removed_findings=0, no_counterpart=0)
        self.assertEqual(validate_data.validate(self.current), [])
        self.assertEqual(validate_data.validate_removed(self.removed), [])

    def test_empty_findings_still_check_ticker_and_meta_counts(self):
        self.current["tickers"][0]["findings"] = []
        self.removed["tickers"][0]["findings"] = []
        self.assertEqual(validate_data.validate(self.current), [
            "ABC: display_count 1 != 0 findings",
            "meta: display_findings 1 != sum 0",
        ])
        self.assertEqual(validate_data.validate_removed(self.removed), [
            "ABC: removed_count 2 != 0 findings",
            "removed meta: removed_findings 2 != sum 0",
            "removed meta: no_counterpart 1 != 0 null closest_current",
        ])

    def test_records_sharing_claim_ids_are_validated_independently(self):
        ticker = self.current["tickers"][0]
        ticker["findings"].append(dict(self.finding, quote=""))
        ticker["display_count"] = 2
        self.current["meta"].update(display_findings=2, categories={"leases": 2})
        # The removed fixtures already share the same claim IDs.
        self.match["quote"] = ""
        self.finding["accession"] = ""
        self.ghost["accession"] = ""
        self.assertCountEqual(validate_data.validate(self.current), [
            "ABC a,b: 'accession' missing or empty",
            "ABC a,b: 'quote' missing or empty",
        ])
        self.assertCountEqual(validate_data.validate_removed(self.removed), [
            "ABC a,b (removed): 'accession' missing or empty",
            "ABC a,b (removed): 'quote' missing or empty",
        ])

    def test_counts_include_exact_duplicate_records_and_ghosts(self):
        current_ticker = self.current["tickers"][0]
        current_ticker["findings"].append(dict(self.finding))
        removed_ticker = self.removed["tickers"][0]
        removed_ticker["findings"].append(dict(self.ghost))

        self.assertEqual(validate_data.validate(self.current), [
            "ABC: display_count 1 != 2 findings",
            "meta: display_findings 1 != sum 2",
        ])
        self.assertEqual(validate_data.validate_removed(self.removed), [
            "ABC: removed_count 2 != 3 findings",
            "removed meta: removed_findings 2 != sum 3",
            "removed meta: no_counterpart 1 != 2 null closest_current",
        ])

        current_ticker["display_count"] = self.current["meta"]["display_findings"] = 2
        removed_ticker["removed_count"] = self.removed["meta"]["removed_findings"] = 3
        self.removed["meta"]["no_counterpart"] = 2
        self.assertEqual(validate_data.validate(self.current), [])
        self.assertEqual(validate_data.validate_removed(self.removed), [])

    def test_non_string_claim_ids_use_record_index_for_diagnostics(self):
        self.finding.update(claim_ids=[1], quote="")
        self.match.update(claim_ids=["a", 1], quote="")
        self.assertEqual(validate_data.validate(self.current), [
            "ABC index 0: 'quote' missing or empty",
        ])
        self.assertEqual(validate_data.validate_removed(self.removed), [
            "ABC index 1 (removed): 'quote' missing or empty",
        ])

    def test_duplicate_claim_ids_are_preserved_in_diagnostics(self):
        for record, data, validate, location in [
            (self.finding, self.current, validate_data.validate, "ABC a,a"),
            (self.ghost, self.removed, validate_data.validate_removed, "ABC a,a (removed)"),
        ]:
            with self.subTest(location=location):
                record["claim_ids"] = ["a", "a"]
                self.assertEqual(validate(data), [])
                record["quote"] = ""
                self.assertEqual(validate(data), [f"{location}: 'quote' missing or empty"])

    def test_malformed_filing_date_is_ignored_as_extra_metadata(self):
        # Neither dataset requires a filing date.
        for date in ("2025-02-29", "not-a-date"):
            with self.subTest(date=date):
                self.finding["filing_date"] = date
                self.ghost["filing_date"] = date
                self.assertEqual(validate_data.validate(self.current), [])
                self.assertEqual(validate_data.validate_removed(self.removed), [])

    def test_non_numeric_claim_values_only_require_a_list(self):
        for record, data, validate, location in [
            (self.finding, self.current, validate_data.validate, "ABC a,b"),
            (self.ghost, self.removed, validate_data.validate_removed, "ABC a,b (removed)"),
        ]:
            with self.subTest(location=location):
                record["numbers_covered"] = [10, "N/A", None]
                self.assertEqual(validate(data), [])
                record["numbers_covered"] = "N/A"
                self.assertEqual(validate(data), [f"{location}: 'numbers_covered' is not a list"])

    def test_invalid_containers(self):
        for validate in (validate_data.validate, validate_data.validate_removed):
            with self.subTest(validator=validate.__name__):
                self.assertIn("'tickers'", validate({})[0])
                errors = validate({"tickers": [{"ticker": "ABC", "findings": {}}]})
                self.assertIn("ABC", errors[0])
                self.assertIn("'findings'", errors[0])

    def test_field_errors_identify_claims_or_fallback_index(self):
        for record, data, validate, location in [
            (self.finding, self.current, validate_data.validate, "ABC a,b"),
            (self.ghost, self.removed, validate_data.validate_removed, "ABC index 0 (removed)"),
        ]:
            with self.subTest(location=location):
                if record is self.ghost:
                    del record["claim_ids"]
                record.update(finding="", quote="  ", category=None, char_offset=True, numbers_covered=5)
                del record["accession"]
                errors = validate(data)
                self.assertEqual(len(errors), 6)
                for field in ("finding", "quote", "category", "accession", "char_offset", "numbers_covered"):
                    self.assertTrue(any(f"{location}: '{field}'" in error for error in errors), errors)

    def test_empty_claim_ids_use_record_index_for_missing_fields(self):
        self.finding["claim_ids"] = []
        del self.finding["char_offset"]
        self.match["claim_ids"] = []
        del self.match["numbers_covered"]
        self.assertEqual(validate_data.validate(self.current), [
            "ABC index 0: 'char_offset' is not an integer",
        ])
        self.assertEqual(validate_data.validate_removed(self.removed), [
            "ABC index 1 (removed): 'numbers_covered' is not a list",
        ])

    def test_inconsistent_counts_are_reported_together(self):
        self.current["tickers"][0]["display_count"] = 2
        self.current["meta"].update(display_tickers=0, display_findings=0)
        self.removed["tickers"][0]["removed_count"] = 0
        self.removed["meta"].update(removed_findings=1, no_counterpart=2)
        errors = validate_data.validate(self.current) + validate_data.validate_removed(self.removed)
        for field in ("display_count", "display_tickers", "display_findings",
                      "removed_count", "removed_findings", "no_counterpart"):
            self.assertIn(field, "\n".join(errors))

    def test_malformed_counterparts_do_not_count_as_ghosts(self):
        for counterpart in ([], {}, {"finding": 42}):
            with self.subTest(counterpart=counterpart):
                self.match["closest_current"] = counterpart
                self.assertEqual(validate_data.validate_removed(self.removed), [
                    "ABC a,b (removed): 'closest_current' must be null or an object "
                    "with non-empty 'finding'",
                ])

    def test_missing_and_blank_counterparts(self):
        del self.ghost["closest_current"]
        self.match["closest_current"]["finding"] = " "
        errors = validate_data.validate_removed(self.removed)
        self.assertIn("'closest_current' key missing", errors[0])
        self.assertIn("non-empty 'finding'", errors[1])

    def run_cli(self, *paths, expected=0):
        result = subprocess.run(
            [sys.executable, validate_data.__file__, *paths], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout

    def test_default_cli_checks_both_shipped_datasets(self):
        output = self.run_cli()
        self.assertIn("findings", output)
        self.assertIn("removed disclosures", output)

    def test_cli_custom_paths_and_category_cross_check(self):
        with tempfile.TemporaryDirectory() as directory:
            current = Path(directory) / "current.json"
            removed = Path(directory) / "removed.json"
            current.write_text(json.dumps(self.current))
            self.assertEqual(self.run_cli(current).splitlines(), ["OK: 1 tickers, 1 findings"])
            self.ghost["category"] = "other"
            removed.write_text(json.dumps(self.removed))
            output = self.run_cli(current, removed, expected=1)
            self.assertIn("category 'other' not in findings.json categories", output)

    def test_cli_missing_removed_file_after_valid_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            current = Path(directory) / "current.json"
            current.write_text(json.dumps(self.current))
            missing = Path(directory) / "missing.json"
            success, failure = self.run_cli(current, missing, expected=1).splitlines()
            self.assertEqual(success, "OK: 1 tickers, 1 findings")
            self.assertTrue(failure.startswith(f"FAIL: cannot load {missing}:"), failure)

    def test_cli_directory_as_findings_stops_before_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.run_cli(directory, validate_data.DEFAULT_REMOVED, expected=1)
            self.assertTrue(output.startswith(f"FAIL: cannot load {directory}:"), output)
            self.assertEqual(len(output.splitlines()), 1)

    def test_cli_utf8_findings_and_invalid_encodings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "current.json"
            self.finding["quote"] = "Café 租約"
            payload = json.dumps(self.current, ensure_ascii=False).encode("utf-8")
            path.write_bytes(payload)
            self.assertEqual(self.run_cli(path).strip(), "OK: 1 tickers, 1 findings")

            for content, reason in (
                (b"\xef\xbb\xbf" + payload, "Unexpected UTF-8 BOM"),
                (payload.replace(b"Caf", b"\xff"), "utf-8"),
            ):
                with self.subTest(reason=reason):
                    path.write_bytes(content)
                    output = self.run_cli(path, expected=1)
                    self.assertIn(f"FAIL: cannot load {path}:", output)
                    self.assertIn(reason, output)

    def test_cli_empty_removed_file_after_valid_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            current = Path(directory) / "current.json"
            current.write_text(json.dumps(self.current), encoding="utf-8")
            removed = Path(directory) / "removed.json"
            removed.touch()
            success, failure = self.run_cli(current, removed, expected=1).splitlines()
            self.assertEqual(success, "OK: 1 tickers, 1 findings")
            self.assertIn(f"FAIL: cannot load {removed}: Expecting value", failure)

    def test_cli_unwritable_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output.txt"
            output.touch()
            with output.open("rb") as read_only:
                result = subprocess.run(
                    [sys.executable, validate_data.__file__, validate_data.DEFAULT],
                    stdout=read_only, stderr=subprocess.PIPE, text=True,
                )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertTrue(result.stderr.startswith("FAIL: cannot write to stdout:"), result.stderr)
            self.assertEqual(len(result.stderr.splitlines()), 1)

    def test_cli_rejects_non_object_json_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            current = Path(directory) / "current.json"
            current.write_text(json.dumps(self.current), encoding="utf-8")
            invalid = Path(directory) / "invalid.json"
            for root in (None, [], "text", 42, False):
                invalid.write_text(json.dumps(root), encoding="utf-8")
                with self.subTest(root=root, dataset="findings"):
                    output = self.run_cli(invalid, current, expected=1)
                    self.assertEqual(output.splitlines(), [
                        "FAIL: top level: expected a JSON object",
                        f"1 problem(s) in {invalid}",
                    ])
                with self.subTest(root=root, dataset="removed"):
                    output = self.run_cli(current, invalid, expected=1)
                    self.assertEqual(output.splitlines(), [
                        "OK: 1 tickers, 1 findings",
                        "FAIL: removed top level: expected a JSON object",
                        f"1 problem(s) in {invalid}",
                    ])

    def test_cli_rejects_trailing_json_and_invalid_escapes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "current.json"
            for payload, reason in (
                (json.dumps(self.current) + "\n{}", "Extra data"),
                (r'{"tickers": ["bad\q"]}', "Invalid \\escape"),
            ):
                with self.subTest(reason=reason):
                    path.write_text(payload, encoding="utf-8")
                    output = self.run_cli(path, expected=1)
                    self.assertTrue(output.startswith(f"FAIL: cannot load {path}: {reason}"), output)

    def test_cli_rejects_non_finite_json_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "current.json"
            for token in ("NaN", "Infinity", "-Infinity"):
                with self.subTest(token=token):
                    self.finding["numbers_covered"] = [float(token)]
                    path.write_text(json.dumps(self.current, allow_nan=True))
                    output = self.run_cli(path, expected=1)
                    self.assertIn(f"FAIL: cannot load {path}: invalid JSON number {token}", output)

    def test_cli_empty_findings_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.json"
            path.touch()
            output = self.run_cli(path, expected=1)
            self.assertIn(f"FAIL: cannot load {path}: Expecting value", output)
            self.assertNotIn("OK:", output)

    def test_cli_rejects_extra_path_before_validation(self):
        output = self.run_cli(
            validate_data.DEFAULT, validate_data.DEFAULT_REMOVED, "extra.json", expected=1
        )
        self.assertIn("Usage: python3 scripts/validate_data.py", output)
        self.assertNotIn("OK:", output)

    def test_cli_read_and_validation_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            self.assertIn("FAIL: cannot load", self.run_cli(path, expected=1))
            path.write_text("{")
            self.assertIn("FAIL: cannot load", self.run_cli(validate_data.DEFAULT, path, expected=1))
            path.write_text("{}")
            self.assertIn("1 problem(s)", self.run_cli(path, expected=1))
