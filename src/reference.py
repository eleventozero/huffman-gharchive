"""Read-only comparison against the confirmed experiment reference manifest."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

EXACT_FIELDS = (
    "input_bytes", "distinct_symbols", "payload_bits", "padding_bits", "file_bytes",
    "max_code_length", "input_sha256", "encoded_sha256", "decoded_sha256",
)
FLOAT_FIELDS = (
    "entropy_bits_per_byte", "entropy_estimate_bytes", "mean_code_length_bits_per_byte",
    "redundancy_bits_per_byte", "difference_bytes", "relative_deviation_percent", "input_saving_percent",
)


def load_manifest(path: str | Path) -> dict[str, Any]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or not manifest.get("manifest_id"):
        raise ValueError("unsupported or unidentified reference manifest")
    measurements = manifest.get("measurements")
    if not isinstance(measurements, dict) or set(measurements) != {"1KiB", "1MiB", "100MiB", "full_day"}:
        raise ValueError("reference manifest must contain exactly the four confirmed measurements")
    return manifest


def compare_measurement(actual: dict[str, Any], expected: dict[str, Any], tolerance: float = 1e-12) -> list[str]:
    """Return mismatches; this function is read-only and never updates reference data."""
    mismatches = []
    for field in EXACT_FIELDS:
        if actual.get(field) != expected.get(field):
            mismatches.append(f"{field}: actual={actual.get(field)!r}, reference={expected.get(field)!r}")
    for field in FLOAT_FIELDS:
        value = actual.get(field)
        reference = expected.get(field)
        if value is None or reference is None or not math.isclose(float(value), float(reference), rel_tol=tolerance, abs_tol=tolerance):
            mismatches.append(f"{field}: actual={value!r}, reference={reference!r}")
    return mismatches
