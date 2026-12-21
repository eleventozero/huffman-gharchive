# Dataset acquisition and validation

## Provenance and retrieval

The experiment uses the 24 GH Archive hourly files for 2026-11-07 UTC, published at `https://data.gharchive.org/2026-11-07-{hour}.json.gz` for hour values 0 through 23 without leading zeroes. They were acquired on 2026-12-21; the run start time in UTC and each archive's compressed and decompressed SHA-256 and byte count are recorded in `results/dataset_validation.json` and `results/hours.csv`. Existing archives are reused only after a complete gzip read validates their CRC/trailer. Downloads use retries and temporary files. The archive files are retained in ignored `data/raw/`.

## Reconstruction and counting

Each gzip stream was decompressed in numeric hour order and its resulting bytes were appended directly to `data/derived/2026-11-07.jsonl`. No newline, separator, JSON parsing/re-serialization, or other byte modification was introduced. Each hourly stream was parsed independently as newline-delimited JSON for record statistics. A physical line is counted for every LF byte plus one final unterminated record when present. JSON objects, blank lines, invalid JSON lines, non-object JSON values, LF bytes, and missing final newlines are separate fields. Event-type frequencies count valid top-level JSON objects with a `type` value.

Five archive files (hours 1, 2, 3, 8, and 21) do not end in LF. Consequently, there are 94,352 LF bytes but 94,357 physical records when counted within the hourly files. Direct concatenation contains no inserted boundary delimiter, as required; therefore, a consumer parsing the concatenated day as one JSONL stream must account for these five original missing delimiters. The per-hour JSON object counts remain unambiguous and sum to 94,357.

## Validation result

All 24 downloaded archives passed gzip integrity validation. The combined stream is 530,645,043 bytes with SHA-256 `7e617073a304b1b0b9bdce941273870deb78c6f05fd236cb5995cfc4ffb78f0d`. An independent second pass over the 24 gzip files in hour order produced the same byte count and hash. These match the previously supplied reference input size, object count (94,357), and SHA-256 exactly. No input discrepancy was found. This verifies consistency with the supplied reference values for this dataset; it does not establish completeness of all worldwide GitHub events.

There are 13 event types and no blank lines, malformed JSON lines, or valid non-object JSON values. Exact frequencies are in `results/event_types.csv`; hourly counts and per-hour hashes are in `results/hours.csv` and the full JSON record. Full raw files and the reconstructed stream remain under ignored `data/` and are not intended for Git.

## Reproduction

Run `python src/acquire_dataset.py` (or use the project reproduction entry point once completed). The script reuses gzip-valid local archives, otherwise downloads them, and regenerates the combined byte stream and validation outputs.
