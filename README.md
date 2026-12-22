# Entropy-Based Storage Estimates and Actual File Sizes in Huffman-Coded GitHub Event Data

> **Research question**

**The file was 0.5868% larger than the estimate.** For 7 November 2026 (UTC), the 24 hourly GH Archive files [7] yielded 530,645,043 uncompressed bytes. The entropy estimate fell short by **2,151,469.49 bytes**. Integer codeword lengths accounted for 99.9875% of that difference.

## Why measure this?

An archive operator can count byte frequencies before writing a compressed file. How much extra space should the operator reserve? Both zero-order entropy and static bytewise Huffman coding use the same counts [1–3]. This isolates the cost of whole-bit codewords, the file header and the final padding bits. Methods such as DEFLATE can also exploit repeated sequences [4–6, 8].

## Results

| Input | Estimate (bytes) | HUF1 file (bytes) | Excess over estimate |
|---|---:|---:|---:|
| 1 KiB | 631.28 | 903 | 43.0436% |
| 1 MiB | 721,826.90 | 725,779 | 0.5475% |
| 100 MiB | 72,603,180.34 | 73,031,184 | 0.5895% |
| Full day | 366,617,023.51 | 368,768,493 | 0.5868% |

For the first 1 KiB, the 268-byte header explains 98.63% of the difference. For the full day, the header and padding together account for just 268.25 bytes. These overlapping samples from one day cannot establish a general size threshold.

[Measurements](results/measurements.csv) · [Cost breakdown (PDF)](figures/storage_difference_components.pdf) · [Deviation by size (PDF)](figures/relative_deviation_by_prefix_size.pdf)

## Reproduction

From the repository root on Linux, with Bash, `uv`, Python 3.12 and `cmp` available, run

```bash
bash reproduce.sh
```

Allow at least 3 GB of free space and network access for dependencies and missing archives. The script prepares the environment, measures entropy with SciPy [9], encodes and decodes with bitarray [10], runs the tests and compares the results with the [reference manifest](reference_manifest.json). It regenerates `results/` and `figures/`. Raw data and binary files stay in the Git-ignored `data/` directory.

## How the experiment works

- [Dataset](docs/dataset.md) — Why count events separately but compress the files together?
- [Method](docs/methodology.md) — How does a byte histogram predict storage?
- [HUF1 format](docs/file-format.md) — Why does `AAAB` occupy 269 bytes?
- [Validation](docs/validation.md) — How are file sizes and decoded bytes checked?

## References

1. C. E. Shannon, [A Mathematical Theory of Communication](https://doi.org/10.1002/j.1538-7305.1948.tb01338.x), 1948.
2. D. A. Huffman, [A Method for the Construction of Minimum-Redundancy Codes](https://doi.org/10.1109/JRPROC.1952.273898), 1952.
3. T. M. Cover and J. A. Thomas, [Elements of Information Theory](https://doi.org/10.1002/047174882X), 2nd ed., 2006.
4. J. Ziv and A. Lempel, [A Universal Algorithm for Sequential Data Compression](https://doi.org/10.1109/TIT.1977.1055714), 1977.
5. T. A. Welch, [A Technique for High-Performance Data Compression](https://doi.org/10.1109/MC.1984.1659158), 1984.
6. P. Deutsch, [DEFLATE, RFC 1951](https://www.rfc-editor.org/rfc/rfc1951), 1996.
7. [GH Archive](https://www.gharchive.org/), hourly GitHub event data.
8. P. Deutsch, [GZIP, RFC 1952](https://www.rfc-editor.org/rfc/rfc1952), 1996.
9. SciPy, [Entropy calculation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.entropy.html).
10. [bitarray 3.13.0](https://pypi.org/project/bitarray/3.13.0/), bit-level encoding and decoding.

## AI assistance disclosure

ChatGPT and Codex assisted with implementation, testing, review and documentation. The local program generated the measurements. The author is responsible for their interpretation and for checking the sources.

## License

The [MIT License](LICENSE) covers the original code. External data and dependencies retain their own terms. See [CITATION.cff](CITATION.cff) for citation details.
