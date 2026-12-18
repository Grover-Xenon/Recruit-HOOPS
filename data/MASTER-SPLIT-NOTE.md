# Master handles split (sync-2026-12-18.5)

`data/master-handles.csv` (5,558,240 bytes, md5 `2742555ac02731723da6c749c063d9ae`)
exceeded the GitHub MCP push body limit (HTTP 413) as a single file, so the
exact bytes are pushed in two parts split at a line boundary:

- `data/master-handles-part1.csv` (2779063 bytes, md5 `3e5bad8959efa58d32733e983c4304bb`)
- `data/master-handles-part2.csv` (2779177 bytes, md5 `308ef54797cf97df56a6f1b102a32e38`)

Reconstruct the canonical master before use (header is only in part 1):

```sh
cat data/master-handles-part1.csv data/master-handles-part2.csv > data/master-handles.csv
md5sum data/master-handles.csv  # expect 2742555ac02731723da6c749c063d9ae
```

The single-file `data/master-handles.csv` already in this repo is the older
sync-2026-12-17.2 version; do not use it for sync-2026-12-18.5 — reconstruct from parts.
Master: 36,116 rows = 9,278 high / 874 medium / 86 unproven (not found) /
25,878 blank. Filter on `confidence`, never `status`.
