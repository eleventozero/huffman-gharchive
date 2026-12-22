# Dataset preparation and validation

The experiment uses 24 hourly files from [GH Archive](https://www.gharchive.org/) for 7 November 2026 (UTC), downloaded on 21 December 2026.

## Why count events separately?

Each event occupies one line in its hourly file. Five files ended without a newline. Joining them could put two events on the same line, as in this simplified example:

```text
{"id":123}{"id":456}
```

A parser expecting one object per line would encounter two. Reading each file separately lets the parser recognize the last event even without a newline. This explains why the files contain **94,357 events but only 94,352 newline characters**.

## Why compress the files together?

The goal is to measure the size of one daily archive. The experiment joins the decompressed bytes in chronological order and builds one Huffman code for the entire day.

Adding the five missing newlines would change the byte frequencies used to calculate entropy and build the code. The encoder reads individual bytes, so it needs no separators between JSON objects.

## How was the input verified?

All 24 archives passed integrity checks. A separate test decompressed them again in hour order and compared the total size and SHA-256 checksum with those of the saved stream. Both matched across **530,645,043 bytes**.

This confirms that the combined stream preserved the supplied bytes. It cannot establish whether GH Archive captured every public GitHub event that day.

[Hourly checks](../results/hours.csv) · [Event types](../results/event_types.csv) · [Validation record](../results/dataset_validation.json) · [Reproduction instructions](../README.md)
