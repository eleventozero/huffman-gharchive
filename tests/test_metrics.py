"""Independent mathematical checks using only Python's math/heapq."""

import heapq
import math
import unittest

from src.huffman import encode_file, huffman_lengths
from src.metrics import metrics_from_counts


def independent_entropy(counts: list[int]) -> float:
    total = sum(counts)
    return -sum((count / total) * math.log2(count / total) for count in counts if count) if total else 0.0


def merge_weight_payload(counts: list[int]) -> int:
    weights = [count for count in counts if count]
    if len(weights) < 2:
        return sum(weights)
    heapq.heapify(weights)
    cost = 0
    while len(weights) > 1:
        merged = heapq.heappop(weights) + heapq.heappop(weights)
        cost += merged
        heapq.heappush(weights, merged)
    return cost


class IndependentMetricsTests(unittest.TestCase):
    def test_independent_entropy_and_merge_cost_on_known_cases(self) -> None:
        cases = (b"AAAB", b"AABC", b"AAAA", bytes(range(256)))
        for data in cases:
            counts = [data.count(symbol) for symbol in range(256)]
            lengths = huffman_lengths(counts)
            payload = sum(counts[symbol] * lengths[symbol] for symbol in range(256))
            with self.subTest(length=len(data), alphabet=sum(count > 0 for count in counts)):
                self.assertEqual(payload, merge_weight_payload(counts))
                known_entropy = {b"AAAB": 0.8112781244591328, b"AABC": 1.5, b"AAAA": 0.0, bytes(range(256)): 8.0}[data]
                self.assertAlmostEqual(independent_entropy(counts), known_entropy, places=14)

    def test_entropy_bound_kraft_and_merge_cost_match_encoder(self) -> None:
        data = b"A" * 23 + b"B" * 11 + b"C" * 7 + b"D" * 5 + b"E" * 3
        counts = [data.count(symbol) for symbol in range(256)]
        with self.subTest(case="nonuniform"):
            import tempfile
            from pathlib import Path
            with tempfile.TemporaryDirectory() as temporary:
                source, encoded = Path(temporary) / "in", Path(temporary) / "out.huf1"
                source.write_bytes(data)
                result = encode_file(source, encoded, 7)
                lengths = list(encoded.read_bytes()[12:268])
            h0 = independent_entropy(counts)
            self.assertEqual(result["payload_bits"], merge_weight_payload(counts))
            self.assertLessEqual(h0, result["payload_bits"] / len(data))
            self.assertLess(result["payload_bits"] / len(data), h0 + 1)
            kraft = sum(2.0 ** (-length) for length in lengths if length)
            self.assertAlmostEqual(kraft, 1.0, places=14)

    def test_zero_entropy_and_empty_metrics(self) -> None:
        empty = metrics_from_counts([0] * 256, 0, 0, 268)
        self.assertEqual((empty["entropy_bits_per_byte"], empty["entropy_estimate_bytes"], empty["file_bytes"]), (0, 0, 268))
        self.assertIsNone(empty["relative_deviation_percent"])
        self.assertIsNone(empty["input_saving_percent"])
        single = [0] * 256
        single[65] = 4
        result = metrics_from_counts(single, 4, 4, 269)
        self.assertEqual(result["entropy_bits_per_byte"], 0)
        self.assertIsNone(result["relative_deviation_percent"])

    def test_decomposition_matches_direct_difference(self) -> None:
        counts = [0] * 256
        counts[65], counts[66], counts[67] = 13, 7, 4
        lengths = huffman_lengths(counts)
        payload = sum(counts[symbol] * lengths[symbol] for symbol in range(256))
        padding = (-payload) % 8
        file_bytes = 268 + (payload + padding) // 8
        self.assertEqual((payload, padding, file_bytes), (35, 5, 273))
        result = metrics_from_counts(counts, payload, padding, file_bytes)
        self.assertAlmostEqual(result["difference_bytes"], result["decomposition_bytes"], places=12)


if __name__ == "__main__":
    unittest.main()
