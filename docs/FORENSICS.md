# Forensic inventory — your six `.LIB` files

Full machine-readable parse: [`salvage/inventory.json`](../salvage/inventory.json)
(`python3 tools/libtool.py json *.LIB`). Generated 2026-12-26 from the
files exactly as uploaded to this repository.

## Summary

| File | Size | SHA-256 (first 16) | DB / tables | What is actually inside |
|---|---:|---|---|---|
| `MUSIC.LIB` | 1 536 000 | `da10487b48a97b27` | MUSIC — ALLSONG, ALBUM, ARTIST, GENRE | **Empty template.** Headers only in block 0/1; block-0 payload all zero; from 66 048 to EOF: 183 744 placeholder index records (IDs 0/1001/2002/3003/4004/5005). No song names anywhere (file uses 34 distinct byte values). |
| `AUDIBLE.LIB` | 384 000 | `60b4c4448ccc…` | AUDIBLE — BOOK, AUTHOR | Same empty-template index pattern (8 128 + 640 records). Unused space later contains a **ghost MP4 `stsc` box fragment** @ 71 624 from a deleted video. |
| `EBOOK.LIB` | 384 000 | `b7213f7cfa8e…` | EBOOK — ALLFILE | Sorted big-endian u32 key array (100 % strictly increasing; block 0 starts `0x111FBAE2`). No book text/titles. |
| `VIDEO.LIB` | 384 000 | `b501dc2d8bcf…` | VIDEO — ALLFILE | Numeric 4-byte-group index (middle bytes zero 99.9 % in block 0). No video filenames or data. |
| `PICTURE.LIB` | 384 000 | `4160acafc1e0…` | PICTURE — ALLFILE | **2 real filename records** (below). Index/ghost numeric regions after them. No image bytes. |
| `M3U.LIB` | 1 485 312 | `50352dbb746c…` | M3U — ALLFILE | Playlist index header + **ghost data**: a deleted MP3 song, a Windows FAT directory, and its GUID file (below). |

## The two pictures in `PICTURE.LIB`

| # | Filename as stored (UTF-16LE) | Tag | Size field | Width | Height | Active |
|---|---|---|---:|---:|---:|---:|
| 1 | `www.YTS.LT.jpg` | JPG | 15 613 B | 128 | 992 | 1 |
| 2 | `Jason_and_Lucia_Robbery_po` | JPG | 78 B | 160 | 640 | 1 |

The actual `.jpg` files are **not** in the `.LIB` — they live in the
card's picture folder; this is their index entry. (Record #2's name
looks clipped at 26 characters; record #1's tall 128×992 dimensions
look like a long screenshot/paper strip rather than a normal photo.)

## Ghosts in `M3U.LIB` (salvaged in `salvage/`)

Pre-allocated databases are created over old flash content without
zeroing it, so `M3U.LIB` still contains the previous occupant of that
space:

* **`salvage/m3u-ghost-song.mp3`** — a deleted 192 kbit/s MP3 song
  (MPEG-1 Layer III, `FF FB B4 64` frames every 576 bytes): 2 399
  frame syncs in 29 runs; stitched salvage = 2 367 frames ≈ 56.8 s.
  Block 0 begins with LAME silent frames (`LAME3.100`, 0x55 padding);
  later runs are real varied audio. Nexus OS plays it in **Music →
  ALLSONG** and **Playlists**.
* **FAT directory @ 65 536** — `.` (cluster 52), `..`, long-name
  `IndexerVolumeGuid` (8.3 `INDEXE~1`, cluster 53, 76 B) and
  `WPSettings.dat` (`WPSETT~1.DAT`, cluster 54, 12 B): the pair of
  files Windows drops on SD cards when indexing them.
* **`salvage/indexer-volume-guid.txt`** — the GUID file's content at
  offset 131 072: `{0226B6BB-9367-42D5-93CB-100195CAC618}`
  (38 UTF-16 chars = 76 bytes, matching its directory entry exactly).

## Cross-device check

None of the six files is byte-identical to the same-named files in
the public reference set (xleph/MP3.LIB: Xemio-240) — sizes and
headers match, payloads differ — confirming these are your device's
own databases (mostly empty templates + your card's ghost history),
not copies of a stock template image.

## Missing pieces (not in this upload)

Sibling devices in this platform family also carry
`USERPL1.PL`–`USERPL3.PL` (26 624 B each, user playlists) and
`MUSICBMK.BMK` (5 632 B, music bookmarks) on the TF card, plus the
actual media folders. Drop those into the repo and Nexus OS's
Playlists app can be extended to read them natively; until then it
exports standard `.m3u`.
