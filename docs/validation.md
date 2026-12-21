# Validation

## Dataset

Four dataset tests verify all 24 gzip integrity reads, compressed and decompressed hashes, direct ordered concatenation, exact size, independent day hash, separate JSON/LF/physical-line counts, the five missing final newlines, event-type totals, and CSV/JSON consistency.

## HUF1 and mathematical checks

The unittest suite covers the known AAAB, AABC, AAAA, empty, and all-256-byte examples; deterministic block-size handling; a seeded random input; malformed headers, truncated files, invalid code tables, file-length mismatch and nonzero padding. It checks Kraft's inequality and `H0 <= L < H0 + 1` for nontrivial alphabets, plus size invariance under byte reordering.

Independent checks use Python `math.log2` for H0 and an independent heap-merge-weight sum for B. These are compared with SciPy entropy and the encoded payload. Formula decomposition is compared to direct `F-E`; encoded bit counts and actual stat sizes are exact integers. Each generated file is decoded, SHA-256 checked, and compared with `cmp`.

## Measured validation

`results/validation.json` records Python and library versions, run times, program-source fingerprint, test outcome, exact input/encoded/decoded hashes, and per-measurement independent checks. `all_checks_passed` is true only when the recorded test and measurement checks all pass. Numerical fields are stored without presentation rounding.

Every run compares the four measurements against the confirmed root-level `reference_manifest.json`. Byte counts and hashes are exact comparisons; floating-point values allow 1e-12 relative and absolute tolerance. The runner fails on drift and has no code path that writes to the manifest. Tests check all four recorded rows and verify that comparisons leave the manifest bytes unchanged.

Input/output alias tests cover identical paths, symlink aliases, and hard links for both encoding and decoding. The 13/7/4 frequency case independently verifies B=35 bits, P=5 bits, and F=273 bytes.

## Known dataset irregularity

Five hourly archives lack a final LF. Per-hour record counts remain the source of JSON object totals; the combined byte stream deliberately contains no inserted boundary delimiters. This is documented in `docs/dataset.md` and the hourly results.
