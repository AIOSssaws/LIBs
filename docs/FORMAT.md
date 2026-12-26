# Conrain `.LIB` library format — reverse-engineered spec

This document describes the six stock library files in this repository
(`AUDIBLE.LIB`, `EBOOK.LIB`, `M3U.LIB`, `MUSIC.LIB`, `PICTURE.LIB`,
`VIDEO.LIB`) as parsed by `tools/nexus_lib.py`. Every field is marked
**certain** (verified against the bundled bytes), **probable** (strong
pattern evidence), or **unknown**.

## 1. What these files are

Fixed-size, pre-allocated **media library databases** that white-label
MP3/MP4 players create on device memory and on TF (microSD) cards. The
player indexes media files (in `MUSIC\`, `VIDEO\`, … folders) into these
databases instead of re-scanning the card on every boot.

The same six filenames at the *exact same sizes* are documented on
unrelated devices — a Xemio-240 player, a BT-Voice-Recorder DVR-188,
Axloie earbuds — so this is a shared platform format, not Conrain-only
<https://reverseengineering.stackexchange.com/questions/29253/reversing-a-lib-file>
and <https://github.com/xleph/MP3.LIB>.

| File | Size (bytes) | 512-B sectors | 64 KiB blocks | Database name | Tables (header slots) |
|---|---:|---:|---:|---|---|
| `AUDIBLE.LIB` | 384 000 | 750 | 5.86 | `AUDIBLE` | `BOOK` · — · `AUTHOR` · — |
| `EBOOK.LIB` | 384 000 | 750 | 5.86 | `EBOOK` | `ALLFILE` |
| `M3U.LIB` | 1 485 312 | 2 901 | 22.66 | `M3U` | `ALLFILE` |
| `MUSIC.LIB` | 1 536 000 | 3 000 | 23.44 | `MUSIC` | `ALLSONG` · `ALBUM` · `ARTIST` · `GENRE` |
| `PICTURE.LIB` | 384 000 | 750 | 5.86 | `PICTURE` | `ALLFILE` |
| `VIDEO.LIB` | 384 000 | 750 | 5.86 | `VIDEO` | `ALLFILE` |

Sizes never change with library contents (a 1.5 MB `MUSIC.LIB` stays
1.5 MB; users of the same format report this explicitly). Capacity is
bought up-front; unused space retains whatever was previously on the
flash (see §6, "ghost data") — an important forensic caveat.

## 2. Physical layout

* All files are a whole multiple of the **512-byte sector** — certain.
* Data is organised in **64 KiB blocks**; most libraries repeat a
  header sector at the start of block 0 **and** block 1 — certain.
  (`M3U.LIB` repeats its header at block 4 in the bundled copy; its
  block 1 is ghost FAT data, §7.)

### 2.1 Header sector (512 bytes)

Sector 0 of a block, when it is a header sector:

| Offset | Size | Meaning | Confidence |
|---:|---:|---|---|
| 0 | 16 | Database name, ASCII, NUL-padded (`MUSIC`, `PICTURE`, …) | certain |
| 8 | 1 | 0 in all bundled block-0 headers (1 in `PICTURE` block 1) | certain (value), unknown (meaning) |
| 9 | 1 | 0 (`PICTURE` block 1: 1) | certain (value), unknown |
| 10 | 1 | **1** in every bundled header | certain |
| 11 | 1 | 0 | certain |
| 16 + 28·n | 28 each | Table names, ASCII NUL-padded, slots 0–3 at +16, +44, +72, +100. Empty slot = all NUL | certain |
| 36 / 38 | 1 each | Only nonzero in `PICTURE` block 1 (2 and 3) | values certain, meaning unknown |
| 128…509 | — | all zero in bundled headers | certain |
| 510 | 2 | Signature `55 AA` | certain |

Observed block-1 header differences vs block 0: identical for
`MUSIC`, `AUDIBLE`, `EBOOK`, `VIDEO`; `PICTURE` block 1 differs at
+8 (0→1), +36 (0→2), +38 (0→3). These bytes plausibly encode
block/table counters, but with set examples in the wild showing the
"2 / 3" pattern in a block-0 header too, we treat them as
**unknown counters** and copy them verbatim when writing.

## 3. `MUSIC.LIB` — 8-byte index records (**certain** layout)

```
offset 0      size 384000
block 0       header sector, then 65,024 zero bytes (empty record area)
block 1       header sector repeated, payload from +512
block 2..EOF  index records continue uninterrupted to EOF
```

Payload records are 8 bytes:

| Offset in record | Size | Value in bundled file |
|---:|---:|---|
| 0 | 1 | type: 1 (mostly), 2, 3, 4, 5 |
| 1–2 | 2 | always zero |
| 3–4 | 2 | **big-endian u16 id** ∈ {0, 1001, 2002, 3003, 4004, 5005} |
| 5–7 | 3 | always zero |

Census of the bundled file (region 66 048–1 536 000, 183 744 records):
ids are `1001`×50 239, `2002`×47 007, `0`×36 258, `5005`×36 258,
`3003`×7 560, `4004`×6 422. The whole file uses only 34 distinct byte
values — **there are no song titles, artist names or filenames
anywhere in `MUSIC.LIB`**. The bundled database is an empty,
pre-allocated template whose index pages carry a fill/id pattern.
(The four tables `ALLSONG/ALBUM/ARTIST/GENRE` presumably slice this
record space; their individual boundaries and the exact semantics of
`type` and `id` are **unknown** — Nexus OS presents the header tables
and the parsed census without inventing a catalogue.)

## 4. `AUDIBLE.LIB` — same 8-byte records (**certain** layout)

| TABLE slot | Name |
|---|---|
| 0 | `BOOK` |
| 2 | `AUTHOR` |

Index-8 regions: block 0 payload 512–65 536 (8 128 records) and
block 1 payload 66 048–71 168 (640 records), ids from the same
{0, 1001, …, 5005} set. At offset 71 624 the zero-pad pattern breaks
and a ghost MP4 box fragment (`28 73 74 73 63` = `"(stsc"`) appears in
the otherwise-unused space (§6). Blocks 2+ switch to the 4-byte-group
pattern of §5 — empty/fill area of a different table region, or ghost
data; not decoded further.

## 5. `VIDEO.LIB` / numeric group regions (**certain** shape, unknown semantics)

Payloads are arrays of 4-byte groups `{A, B1, B2, B3}`:

* block 0 of `VIDEO.LIB`: B1 = B2 = 0 in 99.9 % of 16 256 groups;
  A is near-uniform over 0–255; B3 is small and skewed (mode 1).
* Read as big-endian u32 starting one byte in (`00 00 B3 A-next`),
  block-0 values are < 65 536 but **not sorted** (~40 % of steps
  increase) — a hash/index bucket array is probable, semantics unknown.

`PICTURE.LIB` block 0/1 index regions (from ≈+2 048) and block 2 show
the same group shape; from block 3 onward byte B1 becomes a per-block
constant (3, 8, 13, …) — i.e. the high byte of a growing key space.
We document these regions statistically (`group4_stats`); Nexus OS
does not fabricate filenames from them.

## 6. `EBOOK.LIB` — sorted BE-u32 keys (**certain** structure)

At each checked block start (blocks 0, 1, 2) there is a 1-byte prefix
at block+512 (block 0: `0x3C`), followed by **strictly increasing
big-endian u32 keys**:

* block 0: 4 000/4 000 sampled keys strictly increase;
  first key `0x111FBAE2`, increments of ~10³–10⁴.
* block 1: first key `0x151B86F3`; block 2: `0x1ACC16A5` — the array
  ranges grow monotonically with file position.

A sorted key array (file offsets and/or IDs) is **probable**; the
exact meaning of a key is **unknown**. No book text or titles are
stored in the bundled file.

## 7. `PICTURE.LIB` — filename records (**certain**)

One record at the start of each 64 KiB block's payload (+512), at
least for blocks 0–1. Only two records exist in the bundled file:

| Field | Offset | Size | `www.YTS.LT.jpg` | `Jason_and_Lucia_Robbery_po` |
|---|---:|---:|---:|---:|
| Filename | +0 | 148 | UTF-16LE with BOM (`FF FE`), NUL-terminated (`www.YTS.LT.jpg`) | same (`Jason_and_Lucia_Robbery_po`) |
| Format tag | +148 | 4 | `JPG\0` | `JPG\0` |
| field_152 | +152 | u32 LE | 256 | 256 |
| size_a | +156 | u32 LE | 15 613 | 78 |
| width_a | +160 | u32 LE | 128 | 160 |
| field_164_lo/hi | +164 | u16 LE ×2 | 0xFFFF / 1 | 0xFFFF / 1 |
| field_168 | +168 | u32 LE | 2 | 2 |
| height | +172 | u32 LE | 992 | 640 |
| size_b | +176 | u32 LE | 15 613 (≈ size_a) | 78 |
| width_b | +180 | u32 LE | 128 (≈ width_a) | 160 |
| active_flag | +240 | u32 LE | 1 | 1 |

Field-name guesses (`size`, `width`, `height`) are **probable**;
offsets and endianness are **certain**. The image bytes themselves are
**not** stored in `PICTURE.LIB` (a 16 125-byte JPEG would not fit the
record layout, and no JPEG SOI exists in the file) — this is an index
entry pointing at a file in the card's picture folder. Records beyond
block 1 are **experimental** in our writer: the stock firmware only
wrote two; we keep the same per-block layout for uniformity.

Note the second filename is only 26 characters — either the file is
really named `…_po`, or the name was truncated/clipped when indexed.
Unknown.

## 8. `M3U.LIB` — playlist index + ghost data (**certain** observations)

Header at block 0 (table `ALLFILE`), repeated at block 4. The rest of
the bundled file is **ghost data**: content left on the flash by the
card's previous life, never zeroed when the pre-allocated `.LIB` file
was created over it. Three ghost artefacts are fully recoverable:

1. **A deleted MP3 song** — MPEG-1 Layer III frames, header
   `FF FB B4 64` (192 kbit/s, 48 kHz), 576 bytes/frame, spaced
   exactly 576 bytes apart across nearly the whole file
   (2 399 frame syncs, 29 runs of ≥10 frames). Block 0's first frames
   are LAME-encoded silence (0x55 padding, `LAME3.100` tag); later
   blocks carry real, varied audio frames. `libtool salvage-mp3`
   stitches every ≥10-frame run in file order into
   `salvage/m3u-ghost-song.mp3` (2 367 frames, ≈56.8 s) — Nexus OS
   plays it in the Music app.
2. **A Windows FAT directory sector** at block 1 (offset 65 536):
   `.` / `..`, then VFAT long-name entries `IndexerVolumeGuid`
   (8.3 `INDEXE~1`, cluster 53, 76 bytes) and `WPSettings.dat`
   (8.3 `WPSETT~1.DAT`, cluster 54, 12 bytes) — the files Windows
   creates when indexing an SD card.
3. **That GUID file's content** at block 2 (offset 131 072):
   UTF-16LE `{0226B6BB-9367-42D5-93CB-100195CAC618}` — 38 chars × 2 =
   76 bytes, exactly the directory entry's size. Salvaged to
   `salvage/indexer-volume-guid.txt`.

`AUDIBLE.LIB` similarly contains a ghost MP4 `stsc` box fragment in
its unused area — deleted-video remnants in pre-allocated space.

## 9. Writing valid files (what Nexus OS does)

`tools/nexus_lib.py:build_blank` / `libparse.js:buildBlankLib`
generate **factory-fresh** libraries that reproduce every certain
property: stock size, header sector(s) (block 0; block 1 for all but
`M3U`, including `PICTURE`'s three differing bytes), table names,
`55 AA` signature, zero payload. `build_picture_lib` adds PICTURE
records in the exact layout of §7 (JPEG dimensions are read from the
image's SOF marker). Semantics we marked *unknown* are never invented
by the writer: unused space is zero, not fill-patterned.

## 10. Open questions (need a populated card to answer)

* Semantics of header bytes +8/+9/+36/+38 and byte +10 (=1).
* Where each `MUSIC` table (`ALLSONG/ALBUM/ARTIST/GENRE`) begins/ends,
  and what `type`/`id` mean for a *real* song entry.
* Whether EBOOK keys are byte offsets, sector numbers or hashes.
* VIDEO 4-byte group semantics; PICTURE records past block 1.
* The companion TF-card files seen on sibling devices —
  `USERPL1.PL…3.PL` (26 624 B user playlists) and `MUSICBMK.BMK`
  (5 632 B bookmarks) — were **not** in this upload; Nexus OS's
  Playlists app exports standard `.m3u` meanwhile.
