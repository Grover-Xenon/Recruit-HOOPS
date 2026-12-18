# Master handles split (sync-2026-12-18.1)

`data/master-handles.csv` (5,233,775 bytes, md5 `26e37c5c8d48623ac70ff3e89de3489a`)
exceeded the GitHub MCP push body limit (HTTP 413) as a single file, so the
exact bytes are pushed in two parts split at a line boundary:

- `data/master-handles-part1.csv` (2616943 bytes, md5 `f640e4ca90f68e9b8907c74389358db5`)
- `data/master-handles-part2.csv` (2616832 bytes, md5 `84153a2deb865e7491b9403750a183eb`)

Reconstruct the canonical master before use (header is only in part 1):

```sh
cat data/master-handles-part1.csv data/master-handles-part2.csv > data/master-handles.csv
md5sum data/master-handles.csv  # expect 26e37c5c8d48623ac70ff3e89de3489a
```

The `data/master-handles.csv` already in this repo is the older
sync-2026-12-17.2 version; do not use it for sync-2026-12-18.1.
