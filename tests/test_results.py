"""Check generated tables and figures against the measured CSV source."""

import csv
import json
import re
import unittest
from pathlib import Path

from PIL import Image, ImageChops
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

    def test_validation_records_nonzero_test_count_and_successful_checks(self) -> None:
        self.assertTrue(self.validation["all_checks_passed"])
        test_check = next(item for item in self.validation["checks"] if item["check"] == "unittest suite")
        self.assertEqual(test_check["status"], "PASSED")
        self.assertGreater(test_check["tests_run"], 0)
        self.assertEqual(sum("measurement" in item for item in self.validation["checks"]), 4)

    def test_figures_exist_as_pdf_and_high_resolution_png(self) -> None:
        for stem in ("storage_difference_components", "relative_deviation_by_prefix_size"):
            pdf, png = ROOT / "figures" / f"{stem}.pdf", ROOT / "figures" / f"{stem}.png"
            self.assertGreater(pdf.stat().st_size, 1000)
            self.assertGreater(png.stat().st_size, 1000)
            with Image.open(png) as image:
                self.assertGreaterEqual(image.width, 2000)
                self.assertGreaterEqual(image.height, 1300)
                red, green, blue = image.convert("RGB").split()
                self.assertIsNone(ImageChops.difference(red, green).getbbox())
                self.assertIsNone(ImageChops.difference(green, blue).getbbox())

    def test_readme_references_and_required_documentation_exist(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        references = re.findall(r"(?m)^\d+\. ", readme)
        self.assertGreaterEqual(len(references), 8)
        self.assertIn("## AI assistance disclosure", readme)
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertNotRegex(citation, r"(?m)^date-released:")
        for name in ("methodology.md", "file-format.md", "validation.md", "dataset.md"):
            self.assertTrue((ROOT / "docs" / name).is_file())
        self.assertTrue((ROOT / "CITATION.cff").is_file())


if __name__ == "__main__":
    unittest.main()
