# Methodology

## Scope and estimand

The research question compares the empirical zero-order entropy estimate with the complete byte size of a deliberately specified static bytewise Huffman file. The estimand is a property of the supplied 2026-11-07 GH Archive hourly files and this HUF1 design. No claim is made about other days or the completeness of all worldwide GitHub events.

## Input and samples

All 24 hourly gzip archives are independently integrity-read, hashed in compressed form, then streamed in hour order. Their decompressed bytes are appended without separators and without JSON reserialization. The total stream is 530,645,043 bytes. Four prefixes are measured: 1,024, 1,048,576, 104,857,600, and 530,645,043 bytes. These prefixes overlap, so they are not independent samples. Every prefix gets its own byte histogram and Huffman code.

For each hour, the validation script counts LF bytes and physical records separately. A physical record is an LF-terminated segment plus a final nonempty unterminated segment if present. JSON decoding and event-type counting are performed per hourly archive so missing boundary newlines cannot merge records for validation purposes.

## Coding and accounting

The encoder first streams a histogram using NumPy byte counts. A deterministic Huffman tree is built from positive byte frequencies; canonical codes are ordered by length then byte value. The encoder streams the input a second time and uses `bitarray` to pack MSB-first payload bits across block boundaries. It hashes both passes and rejects an input that changes between them. The decoder reads only HUF1, streams payload blocks, uses the declared original size, checks padding/file length and reconstructs bytes.

SciPy computes the Shannon entropy in base two. A separate test implementation in Python's `math` recomputes entropy, and an independent `heapq` sum of Huffman merge weights recomputes the optimal payload length. The measured file size is checked against the formula and against its actual stat size. A direct `cmp` verifies each reconstruction.

Each new measurement is also compared with the confirmed, read-only `reference_manifest.json`: integer counts and SHA-256 digests must match exactly, while floating-point quantities use a 1e-12 relative/absolute tolerance. A mismatch fails the run. Experiment code only reads this manifest and never updates it.

The entropy estimate is `E=N H0/8`. For HUF1, `F=268+ceil(B/8)`, with padding `P=(-B) mod 8`. The difference is decomposed into `N(L-H0)/8 + 268 + P/8`. Values remain unrounded in the data files. Relative deviation is undefined when `E=0`; input saving is undefined when `N=0`.

## Hypotheses and interpretation

Small files are expected to be dominated by fixed metadata. At larger sizes, the coding redundancy is expected to dominate. These are hypotheses, not assumptions in the calculations. Because each prefix has a different byte distribution, changes in redundancy cannot be attributed to sample size alone. The code-length excess for an optimal binary Huffman code is bounded by one bit per input symbol for a nontrivial alphabet.

## Reproducibility

`bash reproduce.sh` creates/reuses the Python environment, acquires or validates the 24 archives, runs unittest, produces all four HUF1 files and reconstructions, writes CSV/JSON result tables, and generates PDF/PNG figures. Data and generated binary payloads are contained under ignored `data/`; no event payload is committed.
