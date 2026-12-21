#!/usr/bin/env python3
"""Run the four streaming HUF1 measurements and write reproducible results."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import bitarray
import matplotlib
import numpy
import scipy

from huffman import decode_file, encode_file, huffman_lengths
from metrics import metrics_from_counts
from reference import compare_measurement, load_manifest

ROOT = Path(__file__).resolve().parents[1]
DAY = ROOT / "data" / "derived" / "2026-11-07.jsonl"
RESULTS = ROOT / "results"
BLOCK_SIZE = 1024 * 1024
CASES = (("1KiB", 1024), ("1MiB", 1024**2), ("100MiB", 100 * 1024**2), ("full_day", None))
REFERENCE_MANIFEST = ROOT / "reference_manifest.json"


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(BLOCK_SIZE), b""):
            digest.update(block)
    return digest.hexdigest()


def source_fingerprint() -> str:
    digest = hashlib.sha256()
    for path in sorted((ROOT / "src").glob("*.py")):
        digest.update(path.name.encode("utf-8") + b"\0")
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(BLOCK_SIZE), b""):
                digest.update(block)
    return digest.hexdigest()


def make_prefix(source: Path, target: Path, limit: int) -> None:
    with source.open("rb") as input_stream, target.open("wb") as output_stream:
        remaining = limit
        while remaining:
            block = input_stream.read(min(BLOCK_SIZE, remaining))
            if not block:
                raise ValueError(f"input ended before required {limit}-byte prefix")
            output_stream.write(block)
            remaining -= len(block)


def independently_calculate_entropy(counts: list[int]) -> float:
    import math
    total = sum(counts)
    return -sum((count / total) * math.log2(count / total) for count in counts if count) if total else 0.0


def independently_calculate_payload(counts: list[int]) -> int:
    import heapq
    weights = [count for count in counts if count]
    if len(weights) == 1:
        return weights[0]
    heapq.heapify(weights)
    cost = 0
    while len(weights) > 1:
        merged = heapq.heappop(weights) + heapq.heappop(weights)
        cost += merged
        heapq.heappush(weights, merged)
    return cost


def run_tests() -> dict[str, Any]:
    command = [sys.executable, "-m", "unittest", "tests.test_dataset", "tests.test_huffman", "tests.test_metrics", "tests.test_reference", "-v"]
    completed = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, check=False)
    output = completed.stdout
    import re
    match = re.search(r"Ran\s+(\d+) tests?", output)
    passed = completed.returncode == 0 and bool(match) and int(match.group(1)) > 0
    if not passed:
        raise RuntimeError(f"unittest failed or ran zero tests (exit {completed.returncode})\n{output}")
    return {"command": "python -m unittest tests.test_dataset tests.test_huffman tests.test_metrics tests.test_reference -v", "status": "PASSED",
            "tests_run": int(match.group(1)), "output_tail": "\n".join(output.splitlines()[-4:])}


def main() -> int:
    if not DAY.is_file():
        raise FileNotFoundError(f"dataset stream missing: {DAY}")
    (ROOT / "data" / "derived").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "encoded").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "reconstructed").mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    test_result = run_tests()
    reference = load_manifest(REFERENCE_MANIFEST)
    dataset_hash = sha256_path(DAY)
    if dataset_hash != reference["dataset_sha256"] or DAY.stat().st_size != reference["measurements"]["full_day"]["input_bytes"]:
        raise RuntimeError("dataset does not match the confirmed reference manifest")
    rows: list[dict[str, Any]] = []
    frequency_rows: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = [{"check": "unittest suite", "passed": True, **test_result}]

    for name, length in CASES:
        input_path = DAY if length is None else ROOT / "data" / "derived" / f"prefix_{name}.bin"
        if length is not None:
            make_prefix(DAY, input_path, length)
        encoded_path = ROOT / "data" / "encoded" / f"{name}.huf1"
        decoded_path = ROOT / "data" / "reconstructed" / f"{name}.bin"
        encoded = encode_file(input_path, encoded_path, BLOCK_SIZE)
        decoded = decode_file(encoded_path, decoded_path, BLOCK_SIZE)
        comparison = subprocess.run(["cmp", "--silent", str(input_path), str(decoded_path)], check=False)
        byte_identical = comparison.returncode == 0
        if not byte_identical:
            raise AssertionError(f"decoded bytes differ for {name}")
        counts = encoded["frequencies"]
        lengths = encoded["code_lengths"]
        model = metrics_from_counts(counts, int(encoded["payload_bits"]), int(encoded["padding_bits"]), int(encoded["file_bytes"]))
        independent_h0 = independently_calculate_entropy(counts)
        independent_bits = independently_calculate_payload(counts)
        entropy_ok = abs(float(model["entropy_bits_per_byte"]) - independent_h0) <= 1e-12
        payload_ok = int(encoded["payload_bits"]) == independent_bits
        decomposition_ok = abs(float(model["difference_bytes"]) - float(model["decomposition_bytes"])) <= 1e-8
        expected_file = 268 + (int(encoded["payload_bits"]) + int(encoded["padding_bits"])) // 8
        size_ok = expected_file == encoded_path.stat().st_size == int(encoded["file_bytes"])
        if not all((entropy_ok, payload_ok, decomposition_ok, size_ok)):
            raise AssertionError(f"independent mathematical verification failed for {name}")
        row = {"measurement": name, **model,
               "input_sha256": encoded["input_sha256"], "encoded_sha256": encoded["output_sha256"],
               "decoded_sha256": decoded["output_sha256"], "max_code_length": encoded["max_code_length"],
               "entropy_independent_bits_per_byte": independent_h0,
               "payload_independent_bits": independent_bits,
               "byte_identical_cmp": byte_identical}
        reference_mismatches = compare_measurement(row, reference["measurements"][name])
        if reference_mismatches:
            raise RuntimeError(f"{name} differs from immutable reference manifest: {'; '.join(reference_mismatches)}")
        rows.append(row)
        for symbol, count in enumerate(counts):
            frequency_rows.append({"measurement": name, "byte_value": symbol, "count": count,
                                   "probability": count / int(encoded["input_bytes"]) if encoded["input_bytes"] else 0.0,
                                   "code_length_bits": lengths[symbol]})
        checks.append({"measurement": name, "entropy_independent": entropy_ok,
                       "payload_merge_weight_independent": payload_ok,
                       "formula_decomposition": decomposition_ok, "file_size": size_ok,
                       "decoded_cmp": byte_identical, "reference_manifest_match": True,
                       "reference_manifest_id": reference["manifest_id"], "input_sha256": encoded["input_sha256"],
                       "encoded_sha256": encoded["output_sha256"], "decoded_sha256": decoded["output_sha256"]})
        print(f"{name}: N={encoded['input_bytes']} B={encoded['payload_bits']} F={encoded['file_bytes']} cmp=OK", flush=True)

    measurement_fields = list(rows[0].keys())
    with (RESULTS / "measurements.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=measurement_fields)
        writer.writeheader()
        writer.writerows(rows)
    with (RESULTS / "frequencies.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["measurement", "byte_value", "count", "probability", "code_length_bits"])
        writer.writeheader()
        writer.writerows(frequency_rows)

    validation = {
        "run_started_at_utc": started,
        "run_completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version,
        "libraries": {"bitarray": bitarray.__version__, "numpy": numpy.__version__,
                      "scipy": scipy.__version__, "matplotlib": matplotlib.__version__},
        "program_revision": "uncommitted source snapshot",
        "program_sha256": source_fingerprint(),
        "rounding": "No rounding in stored calculations; display rounding only.",
        "checks": checks,
        "all_checks_passed": all(all(value is True for value in item.values() if isinstance(value, bool)) for item in checks),
    }
    (RESULTS / "validation.json").write_text(json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {
        "title": "Entropy-Based Storage Estimates and Actual File Sizes in Huffman-Coded GitHub Event Data",
        "research_question": "To what extent does the entropy-based storage estimate differ from the actual file size after bytewise Huffman coding, using GitHub event data as a case study?",
        "dataset": {"day_utc": "2026-11-07", "source": "GH Archive hourly files", "input_sha256": dataset_hash, "input_bytes": DAY.stat().st_size},
        "measurements": rows,
        "interpretation_scope": "Bytewise zero-order Huffman coding only; prefix samples overlap and are not independent.",
        "reference_comparison": {
            "manifest_id": reference["manifest_id"],
            "manifest_path": "reference_manifest.json",
            "manifest_policy": "Read-only comparison; never updated by experiment code.",
            "full_day_reference_payload_bits": reference["measurements"]["full_day"]["payload_bits"],
            "full_day_reference_file_bytes": reference["measurements"]["full_day"]["file_bytes"],
            "full_day_reference_encoded_sha256": reference["measurements"]["full_day"]["encoded_sha256"],
            "note": "A different deterministic tie rule may change encoded bytes while preserving optimal payload length and file size."
        }
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
