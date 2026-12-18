# Master handles split (sync-2026-12-18.2)

`data/master-handles.csv` (5,307,888 bytes, md5 `ed41c3cd6347fa1e205a84b73188acad`)
exceeded the GitHub MCP push body limit (HTTP 413) as a single file, so the
exact bytes are pushed in two parts split at a line boundary:

- `data/master-handles-part1.csv` (2653783 bytes, md5 `a2c5cb67ea4d8d8f4b4282ec22f5c69a`)
- `data/master-handles-part2.csv` (2654105 bytes, md5 `25d424a30ce7a8ed56a8deffea27bc33`)

Reconstruct the canonical master before use (header is only in part 1):

```sh
cat data/master-handles-part1.csv data/master-handles-part2.csv > data/master-handles.csv
md5sum data/master-handles.csv  # expect ed41c3cd6347fa1e205a84b73188acad
```

The single-file `data/master-handles.csv` already in this repo is the older
sync-2026-12-17.2 version; do not use it for sync-2026-12-18.2 — reconstruct from parts.
Master: 36,116 rows = 8,351 high / 791 medium / 15 unproven (not found) /
26,959 blank. Filter on `confidence`, never `status`.
