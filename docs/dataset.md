# Dataset preparation and validation

The experiment uses **24 hourly files to count events** and **one continuous byte stream to measure compression**. This distinction matters because five files end without a newline.

## Data source

[GH Archive](https://www.gharchive.org/) provides one compressed file per hour. The case study covers 7 November 2026, from 00:00 to 23:59 UTC. The archives were acquired on 21 December 2026.

The download address follows the pattern `https://data.gharchive.org/2026-11-07-{hour}.json.gz`. The hour runs from `0` to `23` without leading zeros.

All 24 archives passed the integrity check. For each file, the acquisition script recorded the size and SHA-256 checksum before and after decompression. A checksum acts as a digital fingerprint, making it possible to check whether another run used the same bytes.

## 1. Count events in each hourly file

Each event is stored as a JSON object on its own line. The script reads each hourly file separately, counts the objects and groups them by event type. It also checks for blank lines, invalid JSON and missing final newlines.

The files for hours **01, 02, 03, 08 and 21 UTC** ended immediately after the last object. The end of each file still marks the end of that record.

Consider a simplified example. One file ends with `{"id":123}` and the next begins with `{"id":456}`. Without a newline between them, the combined stream contains this line:

```text
{"id":123}{"id":456}
```

A parser expecting one JSON object per line encounters two. Reading each file separately preserves both records. It also explains why counting newline characters alone would miss five events.

## 2. Compress the full day as one byte stream

The script appends the decompressed bytes in chronological order, from hour 0 through hour 23. It adds no separators and leaves the original JSON formatting intact.

Why not insert the five missing newlines? Inserting them would add five bytes and increase the frequency of the line-feed byte. Both the entropy estimate and the Huffman code depend on those frequencies.

The full-day experiment therefore uses the original bytes throughout:

1. Count how often each byte value occurs across the entire day.
2. Use those counts to calculate the zero-order Shannon entropy and build one Huffman code for the day.
3. Encode the stream and measure the resulting HUF1 file.
4. Decode the file and compare the reconstruction with the original stream byte by byte.

The combined file is stored at `data/derived/2026-11-07.jsonl`. Despite the extension, it is a byte stream for compression. Use the hourly files for line-based JSON analysis.

## 3. Verify that the combined stream preserves the input

A separate test read the original archives again in hour order. As it decompressed each file, it updated a running byte count and a single SHA-256 checksum for the entire sequence. The test then compared both values with those calculated directly from the saved day stream.

**The byte counts and checksums matched.** This check verifies the input to the encoder. The later decoding check verifies that compression preserved that input.

| Dataset property | Result |
|---|---:|
| Hourly archives | 24 |
| Uncompressed bytes | 530,645,043 |
| JSON objects | 94,357 |
| Line-feed bytes (LF) | 94,352 |
| Files missing a final newline | 5 |
| Distinct event types | 13 |
| Blank lines | 0 |
| Invalid JSON lines | 0 |
| Valid JSON values other than objects | 0 |

The checks establish that the experiment preserved the bytes supplied by GH Archive. They cannot establish whether the archive captured every public GitHub event that day.

## Reproduce the checks

For the complete experiment, follow the [setup instructions](../README.md) and run this command from the repository root:

```bash
bash reproduce.sh
```

To repeat only the data preparation and input checks in an activated project environment, run:

```bash
python src/acquire_dataset.py
python -m unittest tests.test_dataset -v
```

The acquisition script reuses valid archives in `data/raw/` and downloads missing files. Raw archives, the combined stream and reconstructed files stay under `data/`, which Git ignores.

| Record | What to check |
|---|---|
| [Hourly statistics](../results/hours.csv) | File sizes, checksums, record counts and missing newlines for each hour |
| [Event types](../results/event_types.csv) | Number of events of each type |
| [Dataset validation](../results/dataset_validation.json) | Run timestamps, source URLs, hourly checks and the checksum of the combined stream |
| [Compression validation](../results/validation.json) | Reconstruction checks for the full day and the three smaller inputs |
