"""Check generated result tables against the measured CSV source."""

import csv
import json
import re
import unittest
from pathlib import Path

from src.reference import EXACT_FIELDS, FLOAT_FIELDS, compare_measurement, load_manifest

ROOT = Path(__file__).resolve().parents[1]


class ResultArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        with (ROOT / "results" / "measurements.csv").open(encoding="utf-8", newline="") as source:
            self.rows = list(csv.DictReader(source))
        self.summary = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
        self.validation = json.loads((ROOT / "results" / "validation.json").read_text(encoding="utf-8"))
        self.reference = load_manifest(ROOT / "reference_manifest.json")

    def test_summary_is_csv_derived_and_contains_four_series(self) -> None:
        self.assertEqual([row["measurement"] for row in self.rows], ["1KiB", "1MiB", "100MiB", "full_day"])
        self.assertEqual([row["measurement"] for row in self.summary["measurements"]], [row["measurement"] for row in self.rows])
        for measured, summary in zip(self.rows, self.summary["measurements"], strict=True):
            self.assertEqual(int(measured["file_bytes"]), summary["file_bytes"])
            self.assertEqual(measured["input_sha256"], summary["input_sha256"])
            self.assertAlmostEqual(float(measured["entropy_bits_per_byte"]), summary["entropy_bits_per_byte"], places=14)
            integer_fields = {"input_bytes", "distinct_symbols", "payload_bits", "padding_bits", "file_bytes", "max_code_length"}
            actual = {key: (int(measured[key]) if key in integer_fields else measured[key] if key.endswith("sha256") else float(measured[key]))
                      for key in (*EXACT_FIELDS, *FLOAT_FIELDS)}
            self.assertEqual(compare_measurement(actual, self.reference["measurements"][measured["measurement"]]), [])

    def test_generated_csv_files_use_lf_only(self) -> None:
        for path in (ROOT / "results").glob("*.csv"):
            with self.subTest(path=path.name):
                self.assertNotIn(b"\\r", path.read_bytes())

    def test_validation_records_nonzero_test_count_and_successful_checks(self) -> None:
        self.assertTrue(self.validation["all_checks_passed"])
        test_check = next(item for item in self.validation["checks"] if item["check"] == "unittest suite")
        self.assertEqual(test_check["status"], "PASSED")
        self.assertGreater(test_check["tests_run"], 0)
        self.assertEqual(sum("measurement" in item for item in self.validation["checks"]), 4)

    def test_readme_references_and_required_documentation_exist(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        references = re.findall(r"(?m)^\d+\. ", readme)
        self.assertGreaterEqual(len(references), 8)
        self.assertIn("## AI assistance disclosure", readme)
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertRegex(citation, r"(?m)^version: 1\.0\.0$")
        self.assertRegex(citation, r"(?m)^date-released: 2026-12-22$")
        for name in ("methodology.md", "file-format.md", "validation.md", "dataset.md"):
            self.assertTrue((ROOT / "docs" / name).is_file())
        self.assertTrue((ROOT / "CITATION.cff").is_file())


if __name__ == "__main__":
    unittest.main()
