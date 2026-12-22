# Checking the experiment

A file can decode correctly even when its reported entropy or size is wrong. The experiment checks the input, the calculations and the reconstructed bytes separately.

| Question | Check |
|---|---|
| Did joining the files preserve the input? | Compare the byte count and SHA-256 checksum with a second pass over the [hourly archives](dataset.md). |
| Is the entropy correct? | Compare SciPy’s result with a direct sum using base-two logarithms. |
| Is the payload length optimal? | Compare the written bit count with the sum of Huffman merge weights. |
| Does the size calculation match the file? | Compare the [predicted size](methodology.md) with the actual file length, including the header and padding. |
| Did decoding recover every byte? | Compare the input and output directly with `cmp` and check their SHA-256 checksums. |

## Why add the merge weights?

When two groups merge in a Huffman tree, every occurrence in either group needs one more bit. Adding their combined frequencies at each merge counts all payload bits independently of the encoder. For frequencies 13, 7 and 4, the merges cost 11 and 24 bits, giving **35 bits** in total. The one-symbol case uses a separate convention.

## Can another run reproduce the results?

Each run compares its measurements and hashes with the [reference manifest](../reference_manifest.json). The manifest provides expected values for comparison and remains unchanged. Tests also cover empty inputs, malformed files, block boundaries and input and output paths that refer to the same file.

[Run the experiment](../README.md#reproduction) · [Validation results](../results/validation.json) · [Test cases](../tests/)
