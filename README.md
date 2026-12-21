# Entropy-Based Storage Estimates and Actual File Sizes in Huffman-Coded GitHub Event Data

**Research question:** To what extent does the entropy-based storage estimate differ from the actual file size after bytewise Huffman coding, using GitHub event data as a case study?

For the 530,645,043-byte GH Archive stream dated 2026-11-07 UTC, the zero-order estimate is 366,617,023.5085572 bytes and the HUF1 file is 368,768,493 bytes. The measured difference is 2,151,469.4914428 bytes (0.5868438598% of the estimate). Coding redundancy accounts for 2,151,201.2414428 bytes; the fixed header adds 268 bytes and final-byte padding adds 0.25 byte. These are measurements of the supplied day archives, not claims about all GitHub events. This repository is artifact version **0.1.0**, prepared for feedback.

The paper is a separate three-page adapted IEEE document. This repository provides its reproducible computational supplement.

## License

The original source code in this repository is licensed under the MIT License; see [LICENSE](LICENSE). This license does not relicense the GH Archive dataset or third-party dependencies. External datasets, libraries, and other third-party materials remain subject to their own applicable terms and licenses.

## Scope and motivation

Shannon entropy gives the limiting average code length for a specified source model [1, 3]. This experiment compares the empirical zero-order entropy of individual bytes with the actual size of a finite, static, canonical Huffman file. The model uses byte frequencies only: reordering bytes does not change the histogram, entropy, or optimal payload length. Sequence-aware compression, including LZ77/DEFLATE, is cited as context and is not benchmarked [4–6].

## Dataset and provenance

The source is GH Archive's 24 hourly archives for 2026-11-07 UTC [7]. Each gzip archive was integrity-checked; SHA-256 digests and compressed and decompressed sizes were recorded. JSON objects, LF bytes, missing final line feeds, and event-type counts were recorded per hour. The hourly byte streams were concatenated in numeric order without inserted separators or JSON reformatting. Five hourly files (hours 1, 2, 3, 8, and 21) did not end in LF. The dataset contains 94,357 parsed JSON objects. The supplied archives are the case study; completeness relative to all worldwide GitHub events is not established. Details are in [docs/dataset.md](docs/dataset.md) and `results/dataset_validation.json`.

## Mathematical model

Let $N$ be the number of input bytes, $f_i$ the count of byte value $i$, and $p_i=f_i/N$. Only positive frequencies contribute to entropy. For the canonical Huffman code, let $l_i$ be the code length in bits for byte value $i$.

$$
H_0=-\sum_{i:f_i>0} p_i\log_2(p_i)
$$

The entropy-based storage estimate is

$$
E=\frac{N H_0}{8}\quad\text{bytes}.
$$

The number of Huffman payload bits and mean code length are

$$
B=\sum_i f_i l_i,\qquad L=\frac{B}{N}\quad\text{bits per input byte}.
$$

Coding redundancy per input byte is $R=L-H_0$. Payload padding to the next byte boundary is $P=(-B)\bmod 8$, where $P$ is an integer from 0 to 7. HUF1 has 268 fixed metadata bytes: a four-byte identifier, an eight-byte original length, and 256 one-byte code lengths. Therefore,

$$
F=268+\frac{B+P}{8}\quad\text{bytes}.
$$

Substituting $B=NL=N(H_0+R)$ gives the exact difference decomposition:

$$
F-E=\frac{N R}{8}+268+\frac{P}{8}.
$$

Relative deviation is $100(F-E)/E$ percent, and storage saving against the input is $100(1-F/N)$ percent. Integer bit and byte counts are retained exactly; floating-point values are not rounded in the machine-readable result files. For an empty input, $H_0=E=B=L=R=P=0$ and $F=268$; relative deviation and saving are undefined. For nonempty single-symbol input, $E=0$, so relative deviation is undefined. With at least two active symbols, the Huffman bound is $H_0\leq L < H_0+1$.

## Experimental design and results

Four nested prefixes are measured: 1 KiB (1,024 bytes), 1 MiB (1,048,576 bytes), 100 MiB (104,857,600 bytes), and the complete day stream. Each prefix has its own byte histogram and code. The prefixes overlap and are not independent samples. The implementation counts frequencies and encodes in separate streaming passes, decodes each generated file, and checks reconstruction. Runs compare recorded measurements and hashes with [`reference_manifest.json`](reference_manifest.json). The manifest is read-only to the experiment; discrepancies fail validation.

| Prefix | $N$ (bytes) | $H_0$ (bits/byte) | $L$ (bits/byte) | $E$ (bytes) | $B$ (bits) | $P$ (bits) | $F$ (bytes) | Deviation (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 KiB | 1,024 | 4.9318432581 | 4.9550781250 | 631.275937 | 5,074 | 6 | 903 | 43.043628 |
| 1 MiB | 1,048,576 | 5.5071022254 | 5.5352039337 | 721,826.902885 | 5,804,082 | 6 | 725,779 | 0.547513 |
| 100 MiB | 104,857,600 | 5.5391830703 | 5.5718166637 | 72,603,180.339454 | 584,247,323 | 5 | 73,031,184 | 0.589511 |
| Full day | 530,645,043 | 5.5271150212 | 5.5595465121 | 366,617,023.508557 | 2,950,145,798 | 2 | 368,768,493 | 0.586844 |

![Contribution of coding redundancy, fixed metadata, and padding to the measured file-size difference](figures/storage_difference_components.png)

[Vector PDF](figures/storage_difference_components.pdf)

![Relative deviation across the four nested input prefixes](figures/relative_deviation_by_prefix_size.png)

[Vector PDF](figures/relative_deviation_by_prefix_size.pdf)

For the 1 KiB prefix, fixed metadata is the largest part of the difference. For the complete stream, measured coding redundancy contributes nearly all of it. The table and figures describe this dataset and this HUF1 design; they do not establish behavior for other byte distributions or formats. Full precision, checksums, and detailed checks are in `results/`.

## HUF1 format

HUF1 consists of `HUF1`, an unsigned 64-bit big-endian input length, 256 code-length bytes indexed by byte value, then the MSB-first Huffman payload. Codes are canonical, ordered by code length and then byte value. Unused symbols have length zero. Only the final payload byte can contain 0–7 zero padding bits. The decoder reconstructs codes from the table and requires no original input. The fixed table is a deliberate format choice, not a requirement of Huffman coding. See [docs/file-format.md](docs/file-format.md).

## Installation and full reproduction

Requirements are Bash, `uv`, Python 3.12, and network access to GH Archive and the Python package index on a fresh environment. From a clean clone, run:

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
uv pip check --python .venv/bin/python
bash reproduce.sh
```

The script pins the four Python dependencies, checks the environment, downloads missing hourly archives, reuses only gzip-valid local archives, creates the combined stream, runs tests and all four experiments, verifies decoding and checksums, and regenerates tables and figures. Data and generated binary files are kept under ignored `data/`. The experiment outputs and validation records are written under `results/`; UTC run timestamps may differ. A completed run is expected to reproduce the frozen measurement values and hashes. See [docs/methodology.md](docs/methodology.md) and [docs/validation.md](docs/validation.md).

## Validation

The `unittest` suite checks dataset processing, HUF1 edge cases, streaming block boundaries, seeded random inputs, malformed and truncated files, path alias rejection, independent entropy and Huffman merge-weight calculations, Kraft and entropy bounds, formula decomposition, and invariance under byte reordering. The recorded full validation is `results/validation.json`. The code compares each run to the immutable reference manifest. No reference value is used as a computed measurement.

## Limitations

- The case study covers only the supplied GH Archive files for one UTC day; global event completeness is unknown.
- The four prefix inputs overlap and should not be interpreted as independent samples.
- The source model is zero-order and bytewise. It does not model context, repeated sequences, or adaptive coding.
- HUF1's 268-byte metadata is fixed by this implementation. Other valid Huffman formats can have different overhead.
- This experiment does not compare gzip, runtime, memory consumption, transmission costs, or filesystem allocation.
- The observed difference depends on the byte distribution, code tie-breaking, and file-format convention.

## Repository layout

```text
src/       acquisition, HUF1 coding, metrics, experiment, plotting
tests/     automated validation
docs/      dataset, methodology, format, and validation details
results/   machine-readable measured outputs and checks
figures/   generated PDF and PNG plots
data/      ignored raw archives, streams, encoded files, and reconstructions
```

## References

1. C. E. Shannon, “A Mathematical Theory of Communication,” *Bell System Technical Journal*, vol. 27, no. 3, pp. 379–423, 1948. [doi:10.1002/j.1538-7305.1948.tb01338.x](https://doi.org/10.1002/j.1538-7305.1948.tb01338.x).
2. D. A. Huffman, “A Method for the Construction of Minimum-Redundancy Codes,” *Proceedings of the I.R.E.*, vol. 40, no. 9, pp. 1098–1101, 1952. [doi:10.1109/JRPROC.1952.273898](https://doi.org/10.1109/JRPROC.1952.273898).
3. T. M. Cover and J. A. Thomas, *Elements of Information Theory*, 2nd ed. Wiley, 2006. [doi:10.1002/047174882X](https://doi.org/10.1002/047174882X).
4. J. Ziv and A. Lempel, “A Universal Algorithm for Sequential Data Compression,” *IEEE Transactions on Information Theory*, vol. 23, no. 3, pp. 337–343, 1977. [doi:10.1109/TIT.1977.1055714](https://doi.org/10.1109/TIT.1977.1055714).
5. T. A. Welch, “A Technique for High-Performance Data Compression,” *Computer*, vol. 17, no. 6, pp. 8–19, 1984. [doi:10.1109/MC.1984.1659158](https://doi.org/10.1109/MC.1984.1659158).
6. P. Deutsch, “DEFLATE Compressed Data Format Specification,” RFC 1951, IETF, 1996. [RFC 1951](https://www.rfc-editor.org/rfc/rfc1951).
7. GH Archive, “GH Archive.” [https://www.gharchive.org/](https://www.gharchive.org/), accessed 2026-12-21.
8. P. Deutsch, “GZIP File Format Specification,” RFC 1952, IETF, 1996. [RFC 1952](https://www.rfc-editor.org/rfc/rfc1952).
9. SciPy community, “`scipy.stats.entropy`,” SciPy Reference Guide. [Documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.entropy.html), accessed 2026-12-21.
10. `bitarray` contributors, “bitarray 3.13.0,” Python package release. [PyPI release page](https://pypi.org/project/bitarray/3.13.0/), accessed 2026-12-21.

Bibliographic metadata was checked against publisher and repository records where available. Full-text access for references [2] and [4] could not be independently confirmed in this automated review; their bibliographic fields and DOIs were cross-checked against scholarly indexes. The IEEE listing for [5], Wiley records for [1] and [3], RFC records, GH Archive, SciPy documentation, and the PyPI release listing were accessible for metadata checks. The unverified point for [2] and [4] is full-text access, not an identified bibliographic discrepancy.

## AI assistance disclosure

Generative AI assistance was used to help implement, review, test, and document the experimental code. The author is responsible for the study design, interpretation, and final source verification. Measurements were produced by the documented local implementation; no values were adjusted to match earlier reference values.
