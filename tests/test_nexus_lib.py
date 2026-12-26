"""Tests for the Nexus OS .LIB engine (tools/nexus_lib.py).

Run from the repository root:  python3 -m unittest discover -s tests -v
"""
import os
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import nexus_lib as nx  # noqa: E402


def read(name):
    with open(os.path.join(ROOT, name), "rb") as fh:
        return fh.read()


class TestStockFiles(unittest.TestCase):
    EXPECTED = {
        "AUDIBLE.LIB": ("AUDIBLE", ["BOOK", None, "AUTHOR", None], 384000),
        "EBOOK.LIB": ("EBOOK", ["ALLFILE", None, None, None], 384000),
        "M3U.LIB": ("M3U", ["ALLFILE", None, None, None], 1485312),
        "MUSIC.LIB": ("MUSIC", ["ALLSONG", "ALBUM", "ARTIST", "GENRE"], 1536000),
        "PICTURE.LIB": ("PICTURE", ["ALLFILE", None, None, None], 384000),
        "VIDEO.LIB": ("VIDEO", ["ALLFILE", None, None, None], 384000),
    }

    def test_headers_sizes_and_signatures(self):
        for fname, (db, tables, size) in self.EXPECTED.items():
            data = read(fname)
            self.assertEqual(len(data), size, fname)
            hdr = nx.parse_header_sector(data[:512])
            self.assertIsNotNone(hdr, fname)
            self.assertEqual(hdr["db_name"], db, fname)
            self.assertTrue(hdr["signature_ok"], fname)
            for slot, want in enumerate(tables):
                if want:
                    self.assertEqual(hdr["tables"][slot], want, f"{fname} slot{slot}")
            self.assertTrue(nx.verify_lib(data, fname)["ok"], fname)

    def test_music_has_no_song_titles_only_fill_ids(self):
        inv = nx.inventory(read("MUSIC.LIB"), "MUSIC.LIB")
        regions = inv["index8_regions"]
        self.assertEqual(len(regions), 1)
        self.assertEqual(regions[0]["start"], 66048)
        self.assertEqual(set(int(k) for k in regions[0]["ids"]),
                         set(nx.MUSIC_FILL_IDS))
        # Block 0 payload is all zero: the name/record area is empty.
        self.assertFalse(any(read("MUSIC.LIB")[512:65536]))

    def test_audible_index8_regions(self):
        inv = nx.inventory(read("AUDIBLE.LIB"), "AUDIBLE.LIB")
        starts = [r["start"] for r in inv["index8_regions"]]
        self.assertEqual(starts, [512, 66048])
        for r in inv["index8_regions"]:
            self.assertLessEqual(set(int(k) for k in r["ids"]), set(nx.MUSIC_FILL_IDS))

    def test_picture_records_exact(self):
        pics = nx.parse_picture_records(read("PICTURE.LIB"))
        self.assertEqual(len(pics), 2)
        self.assertEqual(pics[0].filename, "www.YTS.LT.jpg")
        self.assertEqual((pics[0].format_tag, pics[0].size_a,
                          pics[0].width_a, pics[0].height),
                         ("JPG", 15613, 128, 992))
        self.assertEqual(pics[1].filename, "Jason_and_Lucia_Robbery_po")
        self.assertEqual((pics[1].size_a, pics[1].width_a, pics[1].height),
                         (78, 160, 640))
        self.assertTrue(all(p.active_flag == 1 for p in pics))

    def test_ebook_keys_strictly_increasing(self):
        stats = nx.ebook_key_stats(read("EBOOK.LIB"), blocks=2)
        for s in stats:
            self.assertGreater(s["monotonic_fraction"], 0.999, s)
            self.assertEqual(s["first_key"] >> 24, 0x11 if s["block"] == 0 else 0x15)

    def test_video_group4_mid_bytes_zero(self):
        g = nx.group4_stats(read("VIDEO.LIB"), 512, 65536 - 512)
        self.assertGreater(g["mid_bytes_zero_fraction"], 0.99)

    def test_m3u_ghost_mp3_and_fat(self):
        data = read("M3U.LIB")
        runs = nx.mp3_runs(data, min_frames=20)
        self.assertGreaterEqual(len(runs), 15)
        stitched = nx.stitch_mp3(data, min_frames=20)
        self.assertEqual(len(stitched) % nx.MP3_FRAME, 0)
        self.assertGreater(len(stitched), 1_000_000)
        fat = nx.parse_fat_directory(data)
        names = [e["long_name"] or e["name_83"] for e in fat]
        self.assertIn("IndexerVolumeGuid", names)
        self.assertIn("WPSettings.dat", names)
        guids = nx.find_guid_texts(data)
        self.assertEqual(guids[0]["text"],
                         "{0226B6BB-9367-42D5-93CB-100195CAC618}")


class TestBuilders(unittest.TestCase):
    def test_blank_templates_roundtrip(self):
        for name, tmpl in nx.LIB_TEMPLATES.items():
            blob = nx.build_blank(name)
            self.assertEqual(len(blob), tmpl["size"], name)
            self.assertTrue(nx.verify_lib(blob, name)["ok"], name)
            hdr = nx.parse_header_sector(blob[:512])
            self.assertEqual(hdr["db_name"], name)

    def test_music_blank_has_duplicate_header_block1(self):
        blob = nx.build_blank("MUSIC")
        self.assertEqual(blob[:512], blob[65536:65536 + 512])

    def test_picture_write_parse_roundtrip(self):
        # Minimal JPEG-ish blob with a SOF0 segment (width 10, height 20).
        blob = bytearray(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
        blob += b"\xff\xc0\x00\x11\x08\x00\x14\x00\x0a" + b"\x00" * 8
        blob += b"\xff\xd9" + b"\x00" * 50
        lib = nx.build_picture_lib([("test_photo.jpg", bytes(blob))])
        pics = nx.parse_picture_records(lib)
        self.assertEqual(len(pics), 1)
        self.assertEqual(pics[0].filename, "test_photo.jpg")
        self.assertEqual(pics[0].size_a, len(blob))
        self.assertEqual((pics[0].width_a, pics[0].height), (10, 20))


if __name__ == "__main__":
    unittest.main()
