# How HUF1 stores a file

A decoder needs to know which bits represent each byte and when to stop. HUF1 stores both pieces of information in a fixed header.

| Byte offset | Field | Size |
|---:|---|---:|
| 0 | Format identifier `HUF1` | 4 bytes |
| 4 | Original byte count, unsigned, big-endian | 8 bytes |
| 12 | Codeword lengths indexed by byte value | 256 bytes |
| 268 | Encoded bits, most significant bit first, then zero padding | Variable |

## Why reserve 256 bytes?

Eight bits give $2^8=256$ possible byte values. Each table position identifies a value and stores its codeword length in one byte. A zero means the value never occurs. The decoder sorts the remaining entries by length, then byte value, to reconstruct the canonical code without storing a tree.

## Why does `AAAB` occupy 269 bytes?

Only entries 65 (`A`) and 66 (`B`) store a length of one. The other 254 entries still occupy one byte each. This fixed cost is a HUF1 design choice.

| Input | Codewords | Stored byte |
|---|---|---|
| `AAAB` | `0 0 0 1` | `0001 0000` |

The four trailing zeros complete the last byte. The decoder stops after four symbols because the header records the original length. Otherwise, each padding zero could look like another `A`.

The file occupies **4 + 8 + 256 + 1 = 269 bytes**. An empty input uses only the header. If just one value occurs, HUF1 assigns it the one-bit code `0`.
