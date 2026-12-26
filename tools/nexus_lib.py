"""Nexus OS library engine for Conrain media-player ``.LIB`` database files.

Reverse-engineered from the six stock files bundled in this repository
(AUDIBLE.LIB, EBOOK.LIB, M3U.LIB, MUSIC.LIB, PICTURE.LIB, VIDEO.LIB),
which are byte-for-byte the same fixed sizes used by a family of
white-label players (Xemio-240, BT DVR-188, Axloie earbuds, Conrain
M4S-class devices, ...).  See docs/FORMAT.md for the full spec and the
confidence level of every field.

Layout summary (512-byte sectors, 64 KiB blocks):

* Sector 0 of the file (and sector 0 of block 1 for most libraries) is a
  512-byte header sector ending with the 0x55AA signature at +510.
  It carries the database name at +0 (16-byte field, byte +10 == 0x01)
  and up to four table names at +16, +44, +72, +100 (28-byte stride).
* PICTURE.LIB stores one filename record at the start of each 64 KiB
  block's payload (+512): UTF-16LE-with-BOM filename (148-byte field),
  an ASCII format tag ("JPG\\0") and little-endian u32 metadata.
* MUSIC.LIB / AUDIBLE.LIB payloads are arrays of 8-byte index records
  {u8 type, u16 zero, u16 BE id, u24 zero}.  In the bundled files the
  IDs are only {0, 1001, 2002, 3003, 4004, 5005} -- i.e. these are
  pre-allocated, effectively empty library templates (no song names
  exist anywhere in MUSIC.LIB), not populated catalogues.
* EBOOK.LIB payloads are, after a 1-byte prefix at block+512, strictly
  increasing big-endian u32 keys.
* VIDEO.LIB / PICTURE-index payloads are 4-byte groups {u8, u8, u8, u8}
  whose middle bytes are zero in the first blocks -- an opaque numeric
  index, documented as-is.
* M3U.LIB additionally contains ghost data from the card's previous
  life: a deleted 192 kbit/s MP3 stream (576-byte frames, header
  FF FB B4 64) and a Windows FAT directory sector
  (IndexerVolumeGuid / WPSettings.dat) plus its GUID text file.

Only the Python standard library is used.
"""

from __future__ import annotations

import hashlib
import re
import struct
from dataclasses import dataclass, field

SECTOR = 512
BLOCK = 65536
HEADER_SIG = b"\x55\xaa"

# Fixed pre-allocated sizes and table layouts observed in the wild.
LIB_TEMPLATES = {
    "AUDIBLE": {"size": 384000, "tables": ["BOOK", "", "AUTHOR", ""]},
    "EBOOK": {"size": 384000, "tables": ["ALLFILE", "", "", ""]},
    "M3U": {"size": 1485312, "tables": ["ALLFILE", "", "", ""]},
    "MUSIC": {"size": 1536000, "tables": ["ALLSONG", "ALBUM", "ARTIST", "GENRE"]},
    "PICTURE": {"size": 384000, "tables": ["ALLFILE", "", "", ""]},
    "VIDEO": {"size": 384000, "tables": ["ALLFILE", "", "", ""]},
}
MUSIC_FILL_IDS = (0, 1001, 2002, 3003, 4004, 5005)
MP3_FRAME = 576
MP3_HDR = b"\xff\xfb\xb4\x64"  # MPEG-1 L3, 192 kbps, 48 kHz, no CRC


# --------------------------------------------------------------------------
# Header sectors
# --------------------------------------------------------------------------

def parse_header_sector(sec: bytes) -> dict | None:
    """Parse one 512-byte header sector. Returns None if it is not one."""
    if len(sec) < SECTOR or sec[510:512] != HEADER_SIG:
        return None
    name_raw = sec[0:16]
    name = name_raw.split(b"\x00")[0].decode("ascii", "replace")
    if not name or not all(32 <= b < 127 for b in name.encode()):
        return None
    tables = []
    for slot in range(4):
        off = 16 + 28 * slot
        raw = sec[off:off + 28].split(b"\x00")[0]
        tables.append(raw.decode("ascii", "replace"))
    return {
        "db_name": name,
        "name_field_hex": name_raw.hex(),
        "byte10": sec[10],
        "pre_table_bytes": sec[8:16].hex(),
        "tables": tables,
        "extra_nonzero": {
            str(i): sec[i] for i in range(128, 510) if sec[i]
        },
        "signature_ok": True,
    }


def build_header_sector(db_name: str, tables: list[str],
                        byte8: int = 0, byte9: int = 0, byte10: int = 1,
                        byte11: int = 0, extra: dict[int, int] | None = None) -> bytes:
    sec = bytearray(SECTOR)
    raw = db_name.encode("ascii")[:16]
    sec[0:len(raw)] = raw
    sec[8], sec[9], sec[10], sec[11] = byte8, byte9, byte10, byte11
    for slot, table in enumerate(tables[:4]):
        off = 16 + 28 * slot
        t = table.encode("ascii")[:28]
        sec[off:off + len(t)] = t
    if extra:
        for off, val in extra.items():
            if 0 <= off < 510:
                sec[off] = val
    sec[510:512] = HEADER_SIG
    return bytes(sec)


# --------------------------------------------------------------------------
# PICTURE filename records
# --------------------------------------------------------------------------

@dataclass
class PictureRecord:
    block: int
    offset: int
    filename: str
    format_tag: str
    field_152: int
    size_a: int
    width_a: int
    field_164_lo: int
    field_164_hi: int
    field_168: int
    height: int
    size_b: int
    width_b: int
    active_flag: int
    raw_prefix_hex: str = ""

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def parse_picture_records(data: bytes) -> list[PictureRecord]:
    """Find PICTURE filename records at block+512 (UTF-16LE BOM ...)."""
    out: list[PictureRecord] = []
    for blk in range((len(data) + BLOCK - 1) // BLOCK):
        base = blk * BLOCK + SECTOR
        if base + 256 > len(data) or data[base:base + 2] != b"\xff\xfe":
            continue
        field = data[base:base + 148]
        try:
            name = field[2:].decode("utf-16le").split("\x00")[0]
        except UnicodeDecodeError:
            continue
        # Reject control chars / surrogates: random ghost data that
        # happens to start with FF FE must not become a fake filename.
        if not name or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF
                            or ord(c) >= 0xFFFE for c in name):
            continue
        rec = data[base:base + 512]
        u32 = lambda o: struct.unpack_from("<I", rec, o)[0]
        u16 = lambda o: struct.unpack_from("<H", rec, o)[0]
        out.append(PictureRecord(
            block=blk, offset=base, filename=name,
            format_tag=rec[148:152].split(b"\x00")[0].decode("ascii", "replace"),
            field_152=u32(152), size_a=u32(156), width_a=u32(160),
            field_164_lo=u16(164), field_164_hi=u16(166), field_168=u32(168),
            height=u32(172), size_b=u32(176), width_b=u32(180),
            active_flag=u32(240),
        ))
    return out


def write_picture_record(buf: bytearray, block: int, filename: str,
                         format_tag: str = "JPG", size: int = 0,
                         width: int = 0, height: int = 0) -> None:
    """Write one PICTURE record in the exact stock layout."""
    base = block * BLOCK + SECTOR
    if base + 256 > len(buf):
        raise ValueError(f"block {block} outside buffer")
    name_field = b"\xff\xfe" + filename.encode("utf-16le")[:146]
    buf[base:base + len(name_field)] = name_field
    tag = format_tag.encode("ascii")[:4]
    buf[base + 148:base + 148 + len(tag)] = tag
    put = lambda o, v: struct.pack_into("<I", buf, base + o, v & 0xFFFFFFFF)
    put(152, 256)
    put(156, size)
    put(160, width)
    struct.pack_into("<H", buf, base + 164, 0xFFFF)
    struct.pack_into("<H", buf, base + 166, 1)
    put(168, 2)
    put(172, height)
    put(176, size)
    put(180, width)
    put(240, 1)


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Read (width, height) from the first JPEG SOF marker; (0, 0) if none."""
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        return (0, 0)
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack_from(">HH", data, i + 5)
            return (w, h)
        if marker == 0xD9 or marker == 0xDA:
            break
        if i + 4 > len(data):
            break
        seglen = struct.unpack_from(">H", data, i + 2)[0]
        if seglen < 2:
            break
        i += 2 + seglen
    return (0, 0)


# --------------------------------------------------------------------------
# MUSIC / AUDIBLE 8-byte index records
# --------------------------------------------------------------------------

def _is_index8_sector(sec: bytes) -> bool:
    # True fill-pattern sectors have bytes 1,2,5,6,7 == 0 in every
    # 8-byte record.  (VIDEO blocks also have bytes 1,2,5,6 == 0 but
    # byte 7 is a live data byte -- they are 4-byte groups, not this.)
    return len(sec) == SECTOR and any(sec) and all(
        sec[i + 1] == 0 and sec[i + 2] == 0 and sec[i + 5] == 0
        and sec[i + 6] == 0 and sec[i + 7] == 0
        for i in range(0, SECTOR, 8)
    )


@dataclass
class IndexRegion:
    start: int
    end: int
    records: int
    types: dict = field(default_factory=dict)
    ids: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["types"] = {str(k): v for k, v in self.types.items()}
        d["ids"] = {str(k): v for k, v in self.ids.items()}
        return d


def find_index8_regions(data: bytes) -> list[IndexRegion]:
    """Contiguous runs of sectors matching the 8-byte (type,id) pattern."""
    regions: list[IndexRegion] = []
    run_start = None
    for s in range(len(data) // SECTOR):
        sec = data[s * SECTOR:(s + 1) * SECTOR]
        if _is_index8_sector(sec):
            if run_start is None:
                run_start = s
        elif run_start is not None:
            regions.append(_summarise_index8(data, run_start * SECTOR, s * SECTOR))
            run_start = None
    if run_start is not None:
        regions.append(_summarise_index8(data, run_start * SECTOR,
                                         (len(data) // SECTOR) * SECTOR))
    return regions


def _summarise_index8(data: bytes, start: int, end: int) -> IndexRegion:
    types: dict[int, int] = {}
    ids: dict[int, int] = {}
    n = 0
    for off in range(start, end - 7, 8):
        types[data[off]] = types.get(data[off], 0) + 1
        rid = struct.unpack_from(">H", data, off + 3)[0]
        ids[rid] = ids.get(rid, 0) + 1
        n += 1
    return IndexRegion(start, end, n,
                       dict(sorted(types.items())), dict(sorted(ids.items())))


def parse_index8_at(data: bytes, offset: int, count: int) -> list[tuple[int, int]]:
    """Parse ``count`` 8-byte records at ``offset`` -> [(type, id), ...]."""
    out = []
    for i in range(count):
        off = offset + i * 8
        if off + 8 > len(data):
            break
        out.append((data[off], struct.unpack_from(">H", data, off + 3)[0]))
    return out


# --------------------------------------------------------------------------
# EBOOK sorted BE-u32 keys / VIDEO 4-byte groups
# --------------------------------------------------------------------------

def ebook_key_stats(data: bytes, blocks: int = 3) -> list[dict]:
    """Check the BE-u32-at-+513 strictly-increasing property per block."""
    out = []
    for blk in range(min(blocks, (len(data) + BLOCK - 1) // BLOCK)):
        base = blk * BLOCK + SECTOR + 1
        n = (BLOCK - SECTOR - 1) // 4
        vals = [struct.unpack_from(">I", data, base + i * 4)[0]
                for i in range(n) if base + i * 4 + 4 <= len(data)]
        inc = sum(1 for a, b in zip(vals, vals[1:]) if b > a)
        out.append({
            "block": blk,
            "prefix_byte": data[blk * BLOCK + SECTOR],
            "keys_checked": len(vals),
            "strictly_increasing": inc,
            "monotonic_fraction": round(inc / max(1, len(vals) - 1), 4),
            "first_key": vals[0] if vals else None,
            "last_key": vals[-1] if vals else None,
        })
    return out


def group4_stats(data: bytes, start: int, length: int) -> dict:
    """Statistics for 4-byte groups {A, B1, B2, B3} in a payload region."""
    pay = data[start:start + length - (length % 4)]
    groups = [pay[i:i + 4] for i in range(0, len(pay), 4)]
    mid_zero = sum(1 for g in groups if g[1] == 0 and g[2] == 0)
    b3: dict[int, int] = {}
    for g in groups:
        b3[g[3]] = b3.get(g[3], 0) + 1
    return {
        "start": start,
        "groups": len(groups),
        "mid_bytes_zero_fraction": round(mid_zero / max(1, len(groups)), 4),
        "distinct_byte0": len({g[0] for g in groups}),
        "byte3_top": {str(k): v for k, v in
                      sorted(b3.items(), key=lambda kv: -kv[1])[:5]},
    }


# --------------------------------------------------------------------------
# M3U ghost salvage: MP3 frame runs + FAT directory + GUID text
# --------------------------------------------------------------------------

def mp3_runs(data: bytes, min_frames: int = 10) -> list[dict]:
    syncs = [m.start() for m in re.finditer(re.escape(MP3_HDR), data)]
    runs = []
    if not syncs:
        return runs
    start = prev = syncs[0]
    count = 1
    for s in syncs[1:]:
        if s - prev == MP3_FRAME:
            count += 1
        else:
            if count >= min_frames:
                runs.append(_run_dict(data, start, prev + MP3_FRAME, count))
            start, count = s, 1
        prev = s
    if count >= min_frames:
        runs.append(_run_dict(data, start, prev + MP3_FRAME, count))
    return runs


def _run_dict(data: bytes, start: int, end: int, frames: int) -> dict:
    first = data[start:start + MP3_FRAME]
    return {
        "start": start, "end": end, "frames": frames,
        "bytes": end - start,
        "duration_s_192k": round((end - start) * 8 / 192000, 2),
        "silence_frames": first.count(0x55) > 400,
        "first_frame_hex": first[:16].hex(),
    }


def stitch_mp3(data: bytes, min_frames: int = 10) -> bytes:
    """Concatenate every >=min_frames MP3 run, in file order."""
    out = bytearray()
    for r in mp3_runs(data, min_frames):
        out += data[r["start"]:r["end"]]
    whole = len(out) // MP3_FRAME * MP3_FRAME  # drop EOF-truncated tail frame
    return bytes(out[:whole])


def parse_fat_directory(data: bytes, offset: int = BLOCK) -> list[dict]:
    """Parse 32-byte FAT/VFAT entries starting at ``offset`` (ghost data)."""
    entries = []
    lfn_parts: dict[int, str] = {}
    for i in range(offset, min(offset + 8192, len(data)), 32):
        ent = data[i:i + 32]
        if len(ent) < 32 or ent[0] == 0x00:
            break
        if ent[0] == 0xE5:
            continue
        attr = ent[11]
        if attr == 0x0F:
            chars = ent[1:11] + ent[14:26] + ent[28:32]
            txt = chars.decode("utf-16le", "replace").split("\x00")[0].split("\uffff")[0]
            lfn_parts[ent[0] & 0x1F] = txt
        else:
            name = ent[0:8].decode("ascii", "replace").rstrip()
            ext = ent[8:11].decode("ascii", "replace").strip()
            entries.append({
                "offset": i,
                "name_83": name + ("." + ext if ext else ""),
                "long_name": "".join(lfn_parts[k] for k in sorted(lfn_parts)),
                "attr": f"0x{attr:02x}",
                "cluster": struct.unpack_from("<H", ent, 26)[0],
                "size": struct.unpack_from("<I", ent, 28)[0],
            })
            lfn_parts = {}
    return entries


GUID_RE = re.compile(
    rb"(?:\{[0-9A-Fa-f]\x00){1}(?:[0-9A-Fa-f]\x00|-|\{|[0-9A-Fa-f]\x00){10,}")


def find_guid_texts(data: bytes) -> list[dict]:
    out = []
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){20,}", data):
        try:
            txt = m.group().decode("utf-16le")
        except UnicodeDecodeError:
            continue
        if txt.startswith("{") and txt.endswith("}"):
            out.append({"offset": m.start(), "text": txt})
    return out


# --------------------------------------------------------------------------
# Whole-file inventory
# --------------------------------------------------------------------------

def inventory(data: bytes, filename: str = "") -> dict:
    blocks = (len(data) + BLOCK - 1) // BLOCK
    headers = []
    for blk in range(blocks):
        sec = data[blk * BLOCK:blk * BLOCK + SECTOR]
        hdr = parse_header_sector(sec)
        if hdr:
            headers.append({"block": blk, **hdr})
            if len(headers) >= 4:
                break
    inv: dict = {
        "file": filename,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "sectors": len(data) // SECTOR,
        "blocks_64k": blocks,
        "size_is_stock_template": any(
            len(data) == t["size"] for t in LIB_TEMPLATES.values()),
        "headers": headers,
        "first_nonzero_after_header": next(
            (i for i in range(128, len(data)) if data[i]), None),
    }
    pics = parse_picture_records(data)
    if pics:
        inv["picture_records"] = [p.to_dict() for p in pics]
    regions = find_index8_regions(data)
    if regions:
        inv["index8_regions"] = [r.to_dict() for r in regions]
    # Payload pattern: zero fraction by residue mod 4 in block-0 payload
    # (or block-1 payload for MUSIC whose block 0 is empty).
    start = BLOCK + SECTOR if filename.upper().startswith("MUSIC") else SECTOR
    pay = data[start:start + BLOCK - SECTOR]
    if pay:
        gz = []
        for r in range(4):
            col = pay[r::4]
            gz.append(round(col.count(0) / max(1, len(col)), 3))
        inv["payload_zero_fraction_mod4"] = gz
    if filename.upper() == "EBOOK.LIB":
        inv["ebook_keys"] = ebook_key_stats(data)
    g4 = group4_stats(data, SECTOR, BLOCK - SECTOR)
    inv["group4_block0"] = g4
    if filename.upper() == "VIDEO.LIB":
        inv["video_groups_block0"] = g4
    if filename.upper() == "M3U.LIB":
        inv["mp3_runs_min10"] = mp3_runs(data, 10)
        inv["mp3_frame_syncs_exact_header"] = len(
            list(re.finditer(re.escape(MP3_HDR), data)))
        inv["fat_directory_at_65536"] = parse_fat_directory(data)
        inv["guid_texts"] = find_guid_texts(data)
    return inv


def load_inventory(path: str) -> dict:
    with open(path, "rb") as fh:
        data = fh.read()
    import os
    return inventory(data, os.path.basename(path))


# --------------------------------------------------------------------------
# Builders
# --------------------------------------------------------------------------

def build_blank(db_name: str) -> bytes:
    """A fresh, empty library file with the stock size and headers."""
    tmpl = LIB_TEMPLATES[db_name.upper()]
    buf = bytearray(tmpl["size"])
    hdr = build_header_sector(db_name.upper(), tmpl["tables"])
    buf[0:SECTOR] = hdr
    if db_name.upper() != "M3U":
        # Stock files repeat the header sector at the start of block 1.
        # PICTURE's second header differs in three bytes (observed).
        hdr1 = bytearray(hdr)
        if db_name.upper() == "PICTURE":
            hdr1[8] = 1
            hdr1[36] = 2
            hdr1[38] = 3
        buf[BLOCK:BLOCK + SECTOR] = hdr1
    return bytes(buf)


def build_picture_lib(images: list[tuple[str, bytes]]) -> bytes:
    """Blank PICTURE.LIB with filename records for the given images.

    The first two blocks reproduce the stock layout exactly.  Further
    records use the same per-block record layout (best effort -- the
    stock firmware only ever wrote two; see docs/FORMAT.md).
    """
    buf = bytearray(build_blank("PICTURE"))
    for i, (name, blob) in enumerate(images):
        w, h = jpeg_dimensions(blob)
        write_picture_record(buf, i, name, "JPG", len(blob), w, h)
    return bytes(buf)


def verify_lib(data: bytes, filename: str = "") -> dict:
    """Sanity-check a .LIB buffer; returns {ok, problems[]}."""
    problems = []
    if len(data) % SECTOR:
        problems.append(f"size {len(data)} is not a multiple of {SECTOR}")
    hdr = parse_header_sector(data[:SECTOR])
    if not hdr:
        problems.append("no valid header sector (55AA signature) at offset 0")
        return {"ok": False, "problems": problems, "header": None}
    key = hdr["db_name"].upper()
    if key in LIB_TEMPLATES:
        tmpl = LIB_TEMPLATES[key]
        if len(data) != tmpl["size"]:
            problems.append(
                f"{key}.LIB stock size is {tmpl['size']}, got {len(data)}")
        for slot, want in enumerate(tmpl["tables"]):
            got = hdr["tables"][slot] if slot < len(hdr["tables"]) else ""
            if want and got != want:
                problems.append(f"table slot {slot}: expected {want!r}, got {got!r}")
    return {"ok": not problems, "problems": problems, "header": hdr}
