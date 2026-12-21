"""Scientific storage metrics kept separate from file encoding."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
from scipy.stats import entropy


def metrics_from_counts(frequencies: Iterable[int], payload_bits: int, padding_bits: int, file_bytes: int) -> dict[str, int | float | None]:
    counts = [int(value) for value in frequencies]
    if len(counts) != 256 or any(value < 0 for value in counts):
        raise ValueError("frequencies must contain 256 non-negative integers")
    if payload_bits < 0 or padding_bits not in range(8) or file_bytes < 268:
        raise ValueError("invalid encoded size fields")
    n = sum(counts)
    h0 = float(entropy(np.asarray(counts, dtype=np.float64), base=2)) if n else 0.0
    estimate = n * h0 / 8.0
    mean_length = payload_bits / n if n else 0.0
    redundancy = mean_length - h0
    difference = file_bytes - estimate
    relative = (100.0 * difference / estimate) if estimate else None
    saving = (100.0 * (1.0 - file_bytes / n)) if n else None
    return {
        "input_bytes": n,
        "distinct_symbols": sum(value > 0 for value in counts),
        "entropy_bits_per_byte": h0,
        "entropy_estimate_bytes": estimate,
        "payload_bits": int(payload_bits),
        "mean_code_length_bits_per_byte": mean_length,
        "redundancy_bits_per_byte": redundancy,
        "padding_bits": int(padding_bits),
        "file_bytes": int(file_bytes),
        "difference_bytes": difference,
        "relative_deviation_percent": relative,
        "input_saving_percent": saving,
        "decomposition_bytes": n * redundancy / 8.0 + 268 + padding_bits / 8.0,
    }
