# Master handles split (sync-2026-12-18.4)

`data/master-handles.csv` (5,506,796 bytes, md5 `854d14916190d0c7b36c2d9463a3e102`)
exceeded the GitHub MCP push body limit (HTTP 413) as a single file, so the
exact bytes are pushed in two parts split at a line boundary:

- `data/master-handles-part1.csv` (2753390 bytes, md5 `5358a54daff16209dec703e163aec174`)
- `data/master-handles-part2.csv` (2753406 bytes, md5 `2dc8b207b54b7fdee29d2b1e7766f3f9`)

Reconstruct the canonical master before use (header is only in part 1):

```sh
cat data/master-handles-part1.csv data/master-handles-part2.csv > data/master-handles.csv
md5sum data/master-handles.csv  # expect 854d14916190d0c7b36c2d9463a3e102
```

The single-file `data/master-handles.csv` already in this repo is the older
sync-2026-12-17.2 version; do not use it for sync-2026-12-18.4 — reconstruct from parts.
Master: 36,116 rows = 9,052 high / 867 medium / 81 unproven (not found) /
26,116 blank. Filter on `confidence`, never `status`.
