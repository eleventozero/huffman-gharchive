#!/usr/bin/env python3
"""Download, validate, and concatenate the GH Archive day used by the study."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
RESULTS = ROOT / "results"
DAY = "2026-11-07"
CHUNK = 1024 * 1024
BASE_URL = "https://data.gharchive.org"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_hour(hour: int) -> tuple[int, Path, str]:
    path = RAW / f"{DAY}-{hour}.json.gz"
    url = f"{BASE_URL}/{DAY}-{hour}.json.gz"
    if path.exists():
        try:
            with gzip.open(path, "rb") as stream:
                while stream.read(CHUNK):
                    pass
            return hour, path, "reused"
        except (OSError, EOFError):
            path.unlink()
    last_error: Exception | None = None
    for attempt in range(5):
        temporary = path.with_suffix(path.suffix + ".part")
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "huffman-gharchive-research/1.0"})
            with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
                while True:
                    chunk = response.read(CHUNK)
                    if not chunk:
                        break
                    output.write(chunk)
            # A complete read through gzip validates the stream and trailer CRC.
            with gzip.open(temporary, "rb") as stream:
                while stream.read(CHUNK):
                    pass
            temporary.replace(path)
            return hour, path, "downloaded"
        except (OSError, EOFError, urllib.error.URLError) as exc:
            last_error = exc
            temporary.unlink(missing_ok=True)
            if attempt < 4:
                time.sleep(min(2**attempt, 16))
    raise RuntimeError(f"hour {hour} download failed after retries: {last_error}")


def record_line(raw_line: bytes, hour: int, types: Counter[str], counts: Counter[str]) -> None:
    counts["json_lines"] += 1
    if not raw_line:
        counts["blank_lines"] += 1
        return
    try:
        obj = json.loads(raw_line)
    except (UnicodeDecodeError, json.JSONDecodeError):
        counts["invalid_json_lines"] += 1
        return
    if isinstance(obj, dict):
        counts["json_objects"] += 1
        event_type = obj.get("type")
        types[str(event_type) if event_type is not None else "<missing>"] += 1
    else:
        counts["non_object_json_values"] += 1


def inspect_and_append(hour: int, archive: Path, day_stream: BinaryIO, status: str) -> dict[str, object]:
    compressed_size = archive.stat().st_size
    compressed_hash = sha256_file(archive)
    data_hash = hashlib.sha256()
    event_types: Counter[str] = Counter()
    counts: Counter[str] = Counter()
    raw_bytes = 0
    newline_count = 0
    last_byte: int | None = None
    pending = b""
    with gzip.open(archive, "rb") as source:
        while chunk := source.read(CHUNK):
            day_stream.write(chunk)
            data_hash.update(chunk)
            raw_bytes += len(chunk)
            newline_count += chunk.count(b"\n")
            last_byte = chunk[-1]
            data = pending + chunk
            lines = data.split(b"\n")
            pending = lines.pop()
            for line in lines:
                record_line(line, hour, event_types, counts)
    if raw_bytes and pending:
        record_line(pending, hour, event_types, counts)
        missing_final_newline = 1
    else:
        missing_final_newline = 0
    counts["newline_bytes"] = newline_count
    counts["missing_final_newline"] = missing_final_newline
    counts["physical_lines"] = newline_count + missing_final_newline
    return {
        "hour": hour,
        "archive_status": status,
        "source_url": f"{BASE_URL}/{DAY}-{hour}.json.gz",
        "compressed_bytes": compressed_size,
        "compressed_sha256": compressed_hash,
        "decompressed_bytes": raw_bytes,
        "decompressed_sha256": data_hash.hexdigest(),
        "newline_bytes": newline_count,
        "physical_lines": counts["physical_lines"],
        "missing_final_newline": missing_final_newline,
        "json_objects": counts["json_objects"],
        "invalid_json_lines": counts["invalid_json_lines"],
        "non_object_json_values": counts["non_object_json_values"],
        "blank_lines": counts["blank_lines"],
        "event_types": dict(sorted(event_types.items())),
    }


def write_csv(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    acquisition_started_at = datetime.now(timezone.utc).isoformat()
    outcomes: dict[int, tuple[int, Path, str]] = {}
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(download_hour, hour): hour for hour in range(24)}
        for future in as_completed(futures):
            result = future.result()
            outcomes[result[0]] = result
            print(f"hour {result[0]:02d}: {result[2]}", flush=True)

    day_path = DERIVED / f"{DAY}.jsonl"
    hour_rows: list[dict[str, object]] = []
    combined_types: Counter[str] = Counter()
    with day_path.open("wb") as output:
        for hour in range(24):
            result = inspect_and_append(hour, outcomes[hour][1], output, outcomes[hour][2])
            hour_rows.append(result)
            combined_types.update(result["event_types"])

    day_sha = sha256_file(day_path)
    total = {
        key: sum(int(row[key]) for row in hour_rows)
        for key in ("compressed_bytes", "decompressed_bytes", "newline_bytes", "physical_lines", "missing_final_newline", "json_objects", "invalid_json_lines", "non_object_json_values", "blank_lines")
    }
    total["day_stream_sha256"] = day_sha
    total["hours"] = 24
    total["acquisition_started_at_utc"] = acquisition_started_at
    total["acquisition_completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    total["source"] = "GH Archive hourly files; downloaded/reused without JSON reserialization"
    total["day_stream_path"] = str(day_path.relative_to(ROOT))
    total["event_types"] = dict(sorted(combined_types.items()))
    total["hourly_archives"] = hour_rows
    total["program"] = "src/acquire_dataset.py"
    total["python_version"] = sys.version
    with (RESULTS / "dataset_validation.json").open("w", encoding="utf-8") as output:
        json.dump(total, output, indent=2, sort_keys=True)
        output.write("\n")
    fields = ["hour", "archive_status", "compressed_bytes", "compressed_sha256", "decompressed_bytes", "decompressed_sha256", "newline_bytes", "physical_lines", "missing_final_newline", "json_objects", "invalid_json_lines", "non_object_json_values", "blank_lines"]
    write_csv(RESULTS / "hours.csv", fields, hour_rows)
    event_rows = [{"event_type": event_type, "count": count} for event_type, count in sorted(combined_types.items())]
    write_csv(RESULTS / "event_types.csv", ["event_type", "count"], event_rows)
    print(json.dumps({key: value for key, value in total.items() if key != "hourly_archives"}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
