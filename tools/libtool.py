#!/usr/bin/env python3
"""libtool -- inspect, salvage, build and verify Conrain .LIB files.

Examples:
  python3 tools/libtool.py inspect MUSIC.LIB PICTURE.LIB
  python3 tools/libtool.py json *.LIB -o salvage/inventory.json
  python3 tools/libtool.py salvage-mp3 M3U.LIB -o salvage/m3u-ghost-song.mp3
  python3 tools/libtool.py build-blank MUSIC -o /tmp/MUSIC.LIB
  python3 tools/libtool.py index-pictures -o /tmp/PICTURE.LIB a.jpg b.jpg
  python3 tools/libtool.py verify MUSIC.LIB
  python3 tools/libtool.py libdata -o nexus-os/js/libdata.js
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nexus_lib as nx  # noqa: E402


def _read(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def _human(inv: dict) -> str:
    lines = []
    hdr = inv["headers"][0] if inv["headers"] else {}
    lines.append(f"{inv['file']}: {inv['size']} bytes, {inv['sectors']} sectors, "
                 f"{inv['blocks_64k']} x 64K blocks, sha256 {inv['sha256'][:16]}...")
    if hdr:
        tables = [t for t in hdr["tables"] if t]
        lines.append(f"  database {hdr['db_name']!r}  tables: {', '.join(tables) or '-'}"
                     f"  signature55AA={'yes' if hdr['signature_ok'] else 'NO'}")
    lines.append(f"  header sectors at blocks: {[h['block'] for h in inv['headers']]}")
    for pic in inv.get("picture_records", []):
        lines.append(
            f"  picture blk{pic['block']}: {pic['filename']!r} [{pic['format_tag']}] "
            f"size={pic['size_a']} width={pic['width_a']} height={pic['height']} "
            f"active={pic['active_flag']}")
    for reg in inv.get("index8_regions", []):
        top_ids = sorted(reg["ids"].items(), key=lambda kv: -kv[1])[:8]
        id_str = ", ".join(f"{k}x{v}" for k, v in top_ids)
        lines.append(f"  index8 region {reg['start']}..{reg['end']}: "
                     f"{reg['records']} records, top ids: {id_str}")
    if "ebook_keys" in inv:
        k = inv["ebook_keys"][0]
        lines.append(f"  ebook keys blk0: {k['keys_checked']} BE-u32, "
                     f"monotonic {k['monotonic_fraction']*100:.1f}%, "
                     f"first=0x{k['first_key']:08x}")
    if "video_groups_block0" in inv:
        g = inv["video_groups_block0"]
        lines.append(f"  video groups blk0: {g['groups']} groups, "
                     f"mid-zero fraction {g['mid_bytes_zero_fraction']}")
    if "mp3_runs_min10" in inv:
        runs = inv["mp3_runs_min10"]
        total = sum(r["frames"] for r in runs)
        lines.append(f"  mp3 ghost stream: {inv['mp3_frame_syncs_exact_header']} "
                     f"frames in {len(runs)} runs (>=10 fr), {total} frames kept")
        for e in inv.get("fat_directory_at_65536", []):
            lines.append(f"  FAT ghost: {e['long_name'] or e['name_83']} "
                         f"cluster={e['cluster']} size={e['size']}")
        for gtext in inv.get("guid_texts", []):
            lines.append(f"  GUID @{gtext['offset']}: {gtext['text']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="libtool", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("inspect", help="human-readable summary")
    p.add_argument("files", nargs="+")

    p = sub.add_parser("json", help="full inventory as JSON")
    p.add_argument("files", nargs="+")
    p.add_argument("-o", "--output")

    p = sub.add_parser("salvage-mp3", help="stitch ghost MP3 runs from M3U.LIB")
    p.add_argument("file")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--min-frames", type=int, default=10)

    p = sub.add_parser("build-blank", help="write a fresh empty .LIB template")
    p.add_argument("name", help="MUSIC, VIDEO, PICTURE, EBOOK, AUDIBLE or M3U")
    p.add_argument("-o", "--output", required=True)

    p = sub.add_parser("index-pictures", help="build PICTURE.LIB indexing images")
    p.add_argument("images", nargs="+")
    p.add_argument("-o", "--output", required=True)

    p = sub.add_parser("verify", help="sanity-check .LIB files")
    p.add_argument("files", nargs="+")

    p = sub.add_parser("libdata", help="emit nexus-os/js/libdata.js (baked-in data)")
    p.add_argument("--dir", default=".")
    p.add_argument("-o", "--output", required=True)

    args = ap.parse_args(argv)

    if args.cmd == "inspect":
        for f in args.files:
            print(_human(nx.load_inventory(f)))
        return 0

    if args.cmd == "json":
        invs = [nx.load_inventory(f) for f in args.files]
        payload = invs[0] if len(invs) == 1 else invs
        text = json.dumps(payload, indent=2, ensure_ascii=False)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            print(f"wrote {args.output} ({len(invs)} file(s))")
        else:
            print(text)
        return 0

    if args.cmd == "salvage-mp3":
        data = _read(args.file)
        blob = nx.stitch_mp3(data, args.min_frames)
        if not blob:
            print("no MP3 runs found", file=sys.stderr)
            return 1
        with open(args.output, "wb") as fh:
            fh.write(blob)
        frames = len(blob) // nx.MP3_FRAME
        print(f"wrote {args.output}: {len(blob)} bytes, {frames} frames, "
              f"~{len(blob)*8/192000:.1f}s @192kbps")
        return 0

    if args.cmd == "build-blank":
        blob = nx.build_blank(args.name)
        with open(args.output, "wb") as fh:
            fh.write(blob)
        print(f"wrote blank {args.name.upper()}.LIB ({len(blob)} bytes) -> {args.output}")
        return 0

    if args.cmd == "index-pictures":
        images = [(os.path.basename(p), _read(p)) for p in args.images]
        blob = nx.build_picture_lib(images)
        with open(args.output, "wb") as fh:
            fh.write(blob)
        print(f"wrote {args.output}: {len(images)} picture record(s), {len(blob)} bytes")
        return 0

    if args.cmd == "verify":
        rc = 0
        for f in args.files:
            res = nx.verify_lib(_read(f), f)
            print(f"{f}: {'OK' if res['ok'] else 'PROBLEMS'}")
            for prob in res["problems"]:
                print(f"  - {prob}")
            rc |= 0 if res["ok"] else 1
        return rc

    if args.cmd == "libdata":
        names = ["AUDIBLE.LIB", "EBOOK.LIB", "M3U.LIB",
                 "MUSIC.LIB", "PICTURE.LIB", "VIDEO.LIB"]
        data = {}
        for name in names:
            path = os.path.join(args.dir, name)
            if os.path.exists(path):
                inv = nx.load_inventory(path)
                # keep libdata.js lean: drop very long regions list head noise
                data[name] = inv
        js = ("// Generated by tools/libtool.py libdata -- DO NOT EDIT BY HAND.\n"
              "// Baked-in parse results for the six stock Conrain .LIB files.\n"
              "window.NEXUS_LIBDATA = " + json.dumps(data, ensure_ascii=False) + ";\n")
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(js)
        print(f"wrote {args.output} ({len(data)} libraries)")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
