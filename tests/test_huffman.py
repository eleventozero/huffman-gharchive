"""HUF1 edge cases, streaming blocks, and decode validation."""

import math
import os
import random
import struct
import tempfile
import unittest
from pathlib import Path

from src.huffman import HEADER_SIZE, canonical_codes, decode_file, encode_file, huffman_lengths


class HuffmanFormatTests(unittest.TestCase):
    def round_trip(self, data: bytes, block_size: int = 17) -> tuple[dict, bytes, int]:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            input_path, encoded_path, decoded_path = root / "input", root / "encoded.huf1", root / "decoded"
            input_path.write_bytes(data)
            encoded = encode_file(input_path, encoded_path, block_size)
            decoded = decode_file(encoded_path, decoded_path, block_size)
            self.assertEqual(decoded_path.read_bytes(), data)
            self.assertEqual(decoded["output_bytes"], len(data))
            self.assertEqual(encoded["file_bytes"], encoded_path.stat().st_size)
            return encoded, encoded_path.read_bytes(), decoded["payload_bits"]

    def test_aaab_known_sizes_and_payload(self) -> None:
        result, packed, bits = self.round_trip(b"AAAB", 1)
        self.assertAlmostEqual(0.8112781245, -(3 / 4 * math.log2(3 / 4) + 1 / 4 * math.log2(1 / 4)), places=9)
        self.assertEqual((bits, result["padding_bits"], result["file_bytes"]), (4, 4, 269))
        self.assertEqual(packed[HEADER_SIZE:], bytes.fromhex("10"))

    def test_aabc_and_all_equal(self) -> None:
        aabc, _, aabc_bits = self.round_trip(b"AABC", 2)
        self.assertEqual((aabc_bits, aabc["file_bytes"]), (6, 269))
        equal, packed, bits = self.round_trip(b"AAAA", 3)
        self.assertEqual((bits, equal["max_code_length"], equal["padding_bits"], equal["file_bytes"]), (4, 1, 4, 269))
        self.assertEqual(packed[HEADER_SIZE:], b"\x00")
        self.assertAlmostEqual(0.5, sum(2 ** -length for length in huffman_lengths([4 if i == 65 else 0 for i in range(256)]) if length), places=12)

    def test_empty_and_all_256_symbols(self) -> None:
        empty, packed, bits = self.round_trip(b"", 1)
        self.assertEqual((empty["file_bytes"], bits, len(packed)), (268, 0, 268))
        data = bytes(range(256))
        result, _, bits = self.round_trip(data, 13)
        self.assertEqual((bits, result["max_code_length"], result["file_bytes"]), (2048, 8, 524))

    def test_seeded_random_round_trips_at_varied_blocks(self) -> None:
        generator = random.Random(20261221)
        data = bytes(generator.randrange(256) for _ in range(4097))
        for block_size in (1, 7, 64, 1024, 4096):
            with self.subTest(block_size=block_size):
                self.round_trip(data, block_size)

    def test_byte_order_does_not_change_storage_size(self) -> None:
        original = b"A" * 300 + b"B" * 200 + b"C" * 120 + bytes(range(30))
        reordered = bytes(reversed(original))
        first, _, _ = self.round_trip(original, 11)
        second, _, _ = self.round_trip(reordered, 29)
        self.assertEqual(first["payload_bits"], second["payload_bits"])
        self.assertEqual(first["file_bytes"], second["file_bytes"])

    def test_canonical_table_rejects_bad_lengths(self) -> None:
        with self.assertRaises(ValueError):
            canonical_codes([0] * 255)
        invalid = [0] * 256
        invalid[0] = invalid[1] = invalid[2] = 1
        with self.assertRaises(ValueError):
            canonical_codes(invalid)
        deep = [0] * 256
        deep[10] = deep[11] = 255
        self.assertEqual(len(canonical_codes(deep)[11]), 255)

    def test_decoder_rejects_truncation_bad_magic_and_nonzero_padding(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, encoded, output = root / "input", root / "x.huf1", root / "out"
            source.write_bytes(b"AAAB")
            encode_file(source, encoded)
            valid = encoded.read_bytes()
            encoded.write_bytes(valid[:100])
            with self.assertRaises(ValueError):
                decode_file(encoded, output)
            encoded.write_bytes(b"NOPE" + valid[4:])
            with self.assertRaises(ValueError):
                decode_file(encoded, output)
            encoded.write_bytes(valid[:-1])
            with self.assertRaises(ValueError):
                decode_file(encoded, output)
            encoded.write_bytes(valid[:-1] + bytes([valid[-1] | 1]))
            with self.assertRaises(ValueError):
                decode_file(encoded, output)

    def test_encoder_and_decoder_reject_same_path_symlink_and_hardlink(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, encoded = root / "input", root / "encoded.huf1"
            source.write_bytes(b"alias protection")
            with self.assertRaises(ValueError):
                encode_file(source, source)
            with self.assertRaises(ValueError):
                decode_file(source, source)

            source_alias = root / "source-symlink"
            source_alias.symlink_to(source)
            with self.assertRaises(ValueError):
                encode_file(source, source_alias)
            encode_file(source, encoded)
            valid_encoded = encoded.read_bytes()
            with self.assertRaises(ValueError):
                encode_file(encoded, encoded)
            with self.assertRaises(ValueError):
                decode_file(encoded, encoded)
            self.assertEqual(encoded.read_bytes(), valid_encoded)
            encoded_alias = root / "encoded-symlink"
            encoded_alias.symlink_to(encoded)
            with self.assertRaises(ValueError):
                decode_file(encoded, encoded_alias)

            hardlink = root / "source-hardlink"
            os.link(source, hardlink)
            with self.assertRaises(ValueError):
                encode_file(source, hardlink)
            encoded_hardlink = root / "encoded-hardlink"
            os.link(encoded, encoded_hardlink)
            with self.assertRaises(ValueError):
                decode_file(encoded, encoded_hardlink)
            self.assertEqual(source.read_bytes(), b"alias protection")

    def test_declared_lengths_and_payload_file_size_are_checked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            encoded, output = root / "bad.huf1", root / "out"
            lengths = bytearray(256)
            lengths[65] = lengths[66] = lengths[67] = 1
            encoded.write_bytes(b"HUF1" + struct.pack(">Q", 1) + lengths + b"\x00")
            with self.assertRaises(ValueError):
                decode_file(encoded, output)


if __name__ == "__main__":
    unittest.main()
