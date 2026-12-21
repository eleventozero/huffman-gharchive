"""Independent checks of the acquired GH Archive inputs and metadata."""

import csv
import gzip
import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DAY = ROOT / "data" / "derived" / "2026-11-07.jsonl"
REPORT = ROOT / "results" / "dataset_validation.json"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


class DatasetValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not REPORT.is_file() or not DAY.is_file():
            raise unittest.SkipTest("acquired GH Archive data is required")
        cls.report = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_all_archives_integrity_hashes_and_direct_concatenation(self) -> None:
        day_hash = hashlib.sha256()
        day_size = 0
        self.assertEqual(len(self.report["hourly_archives"]), 24)
        for hour, row in enumerate(self.report["hourly_archives"]):
            archive = RAW / f"2026-11-07-{hour}.json.gz"
            self.assertTrue(archive.is_file(), f"missing hour {hour}")
            self.assertEqual(archive.stat().st_size, row["compressed_bytes"])
            self.assertEqual(digest(archive), row["compressed_sha256"])
            decompressed_hash = hashlib.sha256()
            decompressed_size = 0
            with gzip.open(archive, "rb") as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    day_hash.update(block)
                    decompressed_hash.update(block)
                    decompressed_size += len(block)
            self.assertEqual(decompressed_size, row["decompressed_bytes"])
            self.assertEqual(decompressed_hash.hexdigest(), row["decompressed_sha256"])
            day_size += decompressed_size
        self.assertEqual(day_size, DAY.stat().st_size)
        self.assertEqual(day_size, self.report["decompressed_bytes"])
        self.assertEqual(day_hash.hexdigest(), digest(DAY))
        self.assertEqual(day_hash.hexdigest(), self.report["day_stream_sha256"])

    def test_json_records_and_line_endings_are_separate(self) -> None:
        rows = self.report["hourly_archives"]
        self.assertEqual(sum(row["json_objects"] for row in rows), 94357)
        self.assertEqual(sum(row["newline_bytes"] for row in rows), 94352)
        self.assertEqual(sum(row["physical_lines"] for row in rows), 94357)
        self.assertEqual([row["hour"] for row in rows if row["missing_final_newline"]], [1, 2, 3, 8, 21])
        self.assertEqual(sum(row["invalid_json_lines"] for row in rows), 0)
        self.assertEqual(sum(row["blank_lines"] for row in rows), 0)
        self.assertEqual(sum(row["non_object_json_values"] for row in rows), 0)

    def test_event_type_counts_and_csv_match_json_report(self) -> None:
        combined: Counter[str] = Counter()
        for row in self.report["hourly_archives"]:
            combined.update(row["event_types"])
        self.assertEqual(dict(sorted(combined.items())), self.report["event_types"])
        with (ROOT / "results" / "event_types.csv").open(encoding="utf-8", newline="") as source:
            csv_rows = list(csv.DictReader(source))
        self.assertEqual({row["event_type"]: int(row["count"]) for row in csv_rows}, self.report["event_types"])
        self.assertEqual(sum(combined.values()), self.report["json_objects"])
        self.assertEqual(len(combined), 13)

    def test_hours_csv_has_every_hour_and_hash(self) -> None:
        with (ROOT / "results" / "hours.csv").open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual([int(row["hour"]) for row in rows], list(range(24)))
        for row, expected in zip(rows, self.report["hourly_archives"], strict=True):
            self.assertEqual(row["compressed_sha256"], expected["compressed_sha256"])
            self.assertEqual(row["decompressed_sha256"], expected["decompressed_sha256"])


if __name__ == "__main__":
    unittest.main()
