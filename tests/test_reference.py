"""Regression tests for the immutable confirmed measurement manifest."""

import hashlib
import unittest
from pathlib import Path

from src.reference import compare_measurement, load_manifest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "reference_manifest.json"
class ReferenceManifestTests(unittest.TestCase):
    def test_manifest_values_are_well_formed_and_read_only(self) -> None:
        before = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
        manifest = load_manifest(MANIFEST_PATH)
        self.assertEqual(manifest["dataset_sha256"], manifest["measurements"]["full_day"]["input_sha256"])
        for expected in manifest["measurements"].values():
            self.assertEqual(compare_measurement(expected, expected), [])
        after = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
        self.assertEqual(before, after, "comparison must not modify the reference manifest")

    def test_measurement_drift_is_reported(self) -> None:
        manifest = load_manifest(MANIFEST_PATH)
        expected = manifest["measurements"]["1KiB"]
        actual = dict(expected)
        actual["file_bytes"] += 1
        mismatches = compare_measurement(actual, expected)
        self.assertTrue(any(message.startswith("file_bytes:") for message in mismatches))

    def test_manifest_has_only_the_four_confirmed_measurements(self) -> None:
        manifest = load_manifest(MANIFEST_PATH)
        self.assertEqual(set(manifest["measurements"]), {"1KiB", "1MiB", "100MiB", "full_day"})
        self.assertIn("never update", manifest["policy"])


if __name__ == "__main__":
    unittest.main()
