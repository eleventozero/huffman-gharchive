# HUF1 file format

All byte offsets are zero-based. The fixed header is 268 bytes.

| Offset | Length | Field |
|---:|---:|---|
| 0 | 4 bytes | ASCII magic `HUF1` |
| 4 | 8 bytes | Original input length, unsigned big-endian integer |
| 12 | 256 bytes | One unsigned code-length byte for each symbol 0 through 255 |
| 268 | variable | MSB-first packed Huffman payload |

Unused symbols have length zero. The decoder sorts all nonzero lengths by `(length, symbol)` and assigns canonical codes in that order. The format uses no serialized tree and needs no external side information.

The payload is the concatenation of the codewords for the input bytes. At end of file only, 0 to 7 zero bits may be appended so the last byte is complete. Empty input has all code lengths zero and a 268-byte file. A one-symbol alphabet uses a one-bit zero code so symbol count remains decodable from the original length. Two symbols each use one bit. With 256 byte symbols, code lengths fit in one byte (maximum theoretical Huffman depth 255).

This fixed table is a design decision for this experiment, not a requirement of Huffman coding. It trades a simple, deterministic, self-contained decoder for a fixed 268-byte cost. Encoder and decoder compare resolved paths and filesystem identity before opening the destination. They reject the same file, including hard-link and symlink aliases, so an output cannot truncate its input. The decoder also rejects a bad magic value, truncated headers or payloads, oversubscribed canonical tables, inconsistent output lengths, extra/missing payload bytes, and nonzero padding.
