"""Streaming bytewise canonical Huffman coding for the HUF1 file format."""

from __future__ import annotations

import hashlib
import heapq
import os
import struct
from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO

import numpy as np
from bitarray import bitarray

MAGIC = b"HUF1"
HEADER_SIZE = 268
SYMBOLS = 256


def sha256_file(path: str | Path, block_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(block_size), b""):
            digest.update(block)
    return digest.hexdigest()


def huffman_lengths(frequencies: Iterable[int]) -> list[int]:
    """Return deterministic optimal code lengths for 256 byte symbols."""
    weights = [int(value) for value in frequencies]
    if len(weights) != SYMBOLS or any(value < 0 for value in weights):
        raise ValueError("frequencies must contain 256 non-negative integers")
    active = [(weight, symbol, symbol) for symbol, weight in enumerate(weights) if weight]
    lengths = [0] * SYMBOLS
    if not active:
        return lengths
    if len(active) == 1:
        lengths[active[0][1]] = 1
        return lengths

    # Heap key order is stable. The larger child is placed on the zero branch;
    # equal weights use the smaller minimum symbol on the zero branch.
    heap: list[tuple[int, int, int, object]] = []
    serial = 0
    for weight, symbol, _ in active:
        heapq.heappush(heap, (weight, symbol, serial, symbol))
        serial += 1
    while len(heap) > 1:
        wa, mina, _, na = heapq.heappop(heap)
        wb, minb, _, nb = heapq.heappop(heap)
        if wa > wb or (wa == wb and mina < minb):
            left, right = na, nb
        else:
            left, right = nb, na
        node = (left, right)
        heapq.heappush(heap, (wa + wb, min(mina, minb), serial, node))
        serial += 1

    stack = [(heap[0][3], 0)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, int):
            lengths[node] = depth
        else:
            left, right = node
            stack.append((right, depth + 1))
            stack.append((left, depth + 1))
    if max(lengths) > 255:
        raise AssertionError("byte-alphabet Huffman depth exceeded 255")
    return lengths


def canonical_codes(lengths: Iterable[int]) -> dict[int, bitarray]:
    """Build canonical MSB-first codes from one length per byte value."""
    values = [int(length) for length in lengths]
    if len(values) != SYMBOLS or any(length < 0 or length > 255 for length in values):
        raise ValueError("code lengths must be 256 integers in [0, 255]")
    items = sorted((length, symbol) for symbol, length in enumerate(values) if length)
    if not items:
        return {}
    if len(items) == 1 and items[0][0] != 1:
        raise ValueError("a one-symbol alphabet must use code length 1")
    result: dict[int, bitarray] = {}
    code = 0
    previous_length = items[0][0]
    for index, (length, symbol) in enumerate(items):
        if index:
            code <<= length - previous_length
        if code >= (1 << length):
            raise ValueError("oversubscribed canonical code lengths")
        result[symbol] = bitarray(f"{code:0{length}b}", endian="big")
        code += 1
        previous_length = length
    return result


def _count_file(path: Path, block_size: int) -> tuple[list[int], int, str]:
    frequencies = np.zeros(SYMBOLS, dtype=np.uint64)
    size = 0
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(block_size):
            counts = np.bincount(np.frombuffer(chunk, dtype=np.uint8), minlength=SYMBOLS)
            frequencies += counts.astype(np.uint64)
            size += len(chunk)
            digest.update(chunk)
    return [int(value) for value in frequencies], size, digest.hexdigest()


def _ensure_distinct_files(source: Path, target: Path) -> None:
    """Reject identical paths and filesystem aliases before opening output."""
    if source.resolve(strict=False) == target.resolve(strict=False):
        raise ValueError("source and target must refer to different files")
    try:
        if os.path.samefile(source, target):
            raise ValueError("source and target must refer to different files")
    except FileNotFoundError:
        # A not-yet-created output cannot be a hard link. Resolved path checks
        # above still catch identical paths and symlink aliases.
        pass


def encode_file(source: str | Path, target: str | Path, block_size: int = 1024 * 1024) -> dict[str, int | str]:
    """Encode a file in two passes and return exact format/measurement metadata."""
    if block_size <= 0:
        raise ValueError("block_size must be positive")
    source_path, target_path = Path(source), Path(target)
    _ensure_distinct_files(source_path, target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    frequencies, size, source_hash = _count_file(source_path, block_size)
    lengths = huffman_lengths(frequencies)
    codes = canonical_codes(lengths)
    payload_bits = sum(frequencies[symbol] * lengths[symbol] for symbol in range(SYMBOLS))
    padding = (-payload_bits) % 8
    header = MAGIC + struct.pack(">Q", size) + bytes(lengths)
    if len(header) != HEADER_SIZE:
        raise AssertionError("invalid internal HUF1 header size")

    actual_bits = 0
    second_size = 0
    second_hash = hashlib.sha256()
    with source_path.open("rb") as input_stream, target_path.open("wb") as output_stream:
        output_stream.write(header)
        pending = bitarray(endian="big")
        while chunk := input_stream.read(block_size):
            second_size += len(chunk)
            second_hash.update(chunk)
            encoded = bitarray(endian="big")
            if chunk:
                encoded.encode(codes, chunk)
            actual_bits += len(encoded)
            if pending:
                encoded = pending + encoded
            whole_bytes = len(encoded) // 8
            if whole_bytes:
                output_stream.write(encoded[: whole_bytes * 8].tobytes())
            pending = encoded[whole_bytes * 8 :]
        if second_size != size or second_hash.hexdigest() != source_hash:
            raise OSError("input changed between frequency and encoding passes")
        if actual_bits != payload_bits:
            raise AssertionError(f"encoded {actual_bits} bits, expected {payload_bits}")
        if padding:
            pending.extend([0] * padding)
        if pending:
            if len(pending) % 8:
                raise AssertionError("internal final bit alignment error")
            output_stream.write(pending.tobytes())

    measured_size = target_path.stat().st_size
    expected_size = HEADER_SIZE + (payload_bits + padding) // 8
    if measured_size != expected_size:
        raise AssertionError(f"wrote {measured_size} bytes, expected {expected_size}")
    return {
        "input_bytes": size,
        "input_sha256": source_hash,
        "frequencies": frequencies,
        "code_lengths": lengths,
        "distinct_symbols": sum(value > 0 for value in frequencies),
        "max_code_length": max(lengths, default=0),
        "payload_bits": payload_bits,
        "padding_bits": padding,
        "file_bytes": measured_size,
        "output_sha256": sha256_file(target_path),
    }


def decode_file(source: str | Path, target: str | Path, block_size: int = 1024 * 1024) -> dict[str, int | str]:
    """Decode HUF1 using only its header and payload, with bounded memory."""
    if block_size <= 0:
        raise ValueError("block_size must be positive")
    source_path, target_path = Path(source), Path(target)
    _ensure_distinct_files(source_path, target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    file_size = source_path.stat().st_size
    with source_path.open("rb") as input_stream:
        header = input_stream.read(HEADER_SIZE)
        if len(header) != HEADER_SIZE or header[:4] != MAGIC:
            raise ValueError("invalid or truncated HUF1 header")
        original_size = struct.unpack(">Q", header[4:12])[0]
        lengths = list(header[12:])
        codes = canonical_codes(lengths)
        if original_size and not codes:
            raise ValueError("non-empty HUF1 input has no codes")
        if not original_size and codes:
            raise ValueError("empty HUF1 input must have no codes")
        reverse = {code.to01(): symbol for symbol, code in codes.items()}
        # The bitarray decoder consumes a prefix-code map efficiently; keep at
        # most the incomplete suffix between blocks.
        del reverse
        max_length = max(lengths, default=0)
        decoded_count = 0
        payload_bits = 0
        carry = bitarray(endian="big")
        output_hash = hashlib.sha256()
        with target_path.open("wb") as output_stream:
            while decoded_count < original_size:
                chunk = input_stream.read(block_size)
                if not chunk:
                    raise ValueError(f"truncated HUF1 payload after {decoded_count} output bytes")
                bits = carry + bitarray(endian="big")
                bits.frombytes(chunk)
                iterator = iter(bits.decode(codes))
                consumed_bits = 0
                incomplete = False
                while decoded_count < original_size:
                    batch = bytearray()
                    try:
                        for _ in range(65536):
                            if decoded_count + len(batch) >= original_size:
                                break
                            batch.append(next(iterator))
                    except ValueError:
                        incomplete = True
                    except StopIteration:
                        pass
                    if batch:
                        payload_bits += sum(lengths[symbol] for symbol in batch)
                        decoded_count += len(batch)
                        output_stream.write(batch)
                        output_hash.update(batch)
                        consumed_bits += sum(lengths[symbol] for symbol in batch)
                    if incomplete or not batch or decoded_count >= original_size:
                        break
                carry = bits[consumed_bits:]
                if decoded_count == original_size:
                    break
                if len(carry) > max_length:
                    raise ValueError("invalid Huffman payload state")

    padding = (-payload_bits) % 8
    expected_size = HEADER_SIZE + (payload_bits + padding) // 8
    if file_size != expected_size:
        raise ValueError(f"HUF1 file has {file_size} bytes; decoded payload requires {expected_size}")
    if padding:
        with source_path.open("rb") as input_stream:
            input_stream.seek(-1, os.SEEK_END)
            last_byte = input_stream.read(1)[0]
        if last_byte & ((1 << padding) - 1):
            raise ValueError("HUF1 padding bits must be zero")
    return {
        "output_bytes": decoded_count,
        "output_sha256": output_hash.hexdigest(),
        "payload_bits": payload_bits,
        "padding_bits": padding,
    }
