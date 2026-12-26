/* Nexus OS .LIB parser -- browser port of tools/nexus_lib.py.
   Parses Conrain .LIB database files live in the browser: header
   sectors, PICTURE records, MUSIC/AUDIBLE 8-byte index regions,
   EBOOK sorted keys, M3U ghost MP3 runs + FAT directory.
   Also builds fresh blank .LIB templates (factory reset). */
(function (global) {
  "use strict";
  var SECTOR = 512, BLOCK = 65536;
  var MP3_HDR = [0xff, 0xfb, 0xb4, 0x64], MP3_FRAME = 576;

  var TEMPLATES = {
    AUDIBLE: { size: 384000, tables: ["BOOK", "", "AUTHOR", ""] },
    EBOOK:   { size: 384000, tables: ["ALLFILE", "", "", ""] },
    M3U:     { size: 1485312, tables: ["ALLFILE", "", "", ""] },
    MUSIC:   { size: 1536000, tables: ["ALLSONG", "ALBUM", "ARTIST", "GENRE"] },
    PICTURE: { size: 384000, tables: ["ALLFILE", "", "", ""] },
    VIDEO:   { size: 384000, tables: ["ALLFILE", "", "", ""] }
  };

  function u8(b, o) { return b[o]; }
  function le16(b, o) { return b[o] | (b[o + 1] << 8); }
  function le32(b, o) { return (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0; }
  function be16(b, o) { return (b[o] << 8) | b[o + 1]; }
  function be32(b, o) { return ((b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]) >>> 0; }
  function ascii(b, o, n) {
    var s = "";
    for (var i = 0; i < n && b[o + i]; i++) s += String.fromCharCode(b[o + i]);
    return s;
  }
  function fnv1a(bytes) {
    var h = 0x811c9dc5;
    for (var i = 0; i < bytes.length; i++) {
      h ^= bytes[i];
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return ("0000000" + h.toString(16)).slice(-8);
  }

  function parseHeader(bytes, off) {
    if (off + SECTOR > bytes.length) return null;
    if (bytes[off + 510] !== 0x55 || bytes[off + 511] !== 0xaa) return null;
    var name = ascii(bytes, off, 16);
    if (!name || !/^[ -~]+$/.test(name)) return null;
    var tables = [];
    for (var s = 0; s < 4; s++) tables.push(ascii(bytes, off + 16 + 28 * s, 28));
    return {
      db_name: name, byte10: bytes[off + 10], tables: tables,
      signature_ok: true, offset: off
    };
  }

  function parsePicture(bytes) {
    var out = [];
    for (var blk = 0; blk * BLOCK + SECTOR + 256 <= bytes.length; blk++) {
      var base = blk * BLOCK + SECTOR;
      if (bytes[base] !== 0xff || bytes[base + 1] !== 0xfe) continue;
      var name = "", valid = true;
      for (var i = base + 2; i + 1 < base + 148; i += 2) {
        var ch = le16(bytes, i);
        if (ch === 0) break;
        /* reject control chars / surrogates / FFFE-FFFF: random ghost
           data starting with FF FE must not become a fake filename */
        if (ch < 32 || (ch >= 0xd800 && ch <= 0xdfff) || ch >= 0xfffe) { valid = false; break; }
        name += ch < 128 ? String.fromCharCode(ch) : "?";
      }
      if (!name || !valid) continue;
      out.push({
        block: blk, offset: base, filename: name,
        format_tag: ascii(bytes, base + 148, 4),
        field_152: le32(bytes, base + 152),
        size_a: le32(bytes, base + 156), width_a: le32(bytes, base + 160),
        field_164_lo: le16(bytes, base + 164), field_164_hi: le16(bytes, base + 166),
        field_168: le32(bytes, base + 168),
        height: le32(bytes, base + 172),
        size_b: le32(bytes, base + 176), width_b: le32(bytes, base + 180),
        active_flag: le32(bytes, base + 240)
      });
    }
    return out;
  }

  function isIndex8Sector(bytes, off) {
    var any = false;
    for (var i = 0; i < SECTOR; i += 8) {
      if (bytes[off + i] || bytes[off + i + 3] || bytes[off + i + 4]) any = true;
      if (bytes[off + i + 1] || bytes[off + i + 2] || bytes[off + i + 5] ||
          bytes[off + i + 6] || bytes[off + i + 7]) return false;
    }
    return any;
  }

  function findIndex8Regions(bytes) {
    var regions = [], runStart = -1, nsec = Math.floor(bytes.length / SECTOR);
    function summarise(start, end) {
      var types = {}, ids = {}, n = 0;
      for (var o = start; o + 8 <= end; o += 8) {
        var t = bytes[o], id = be16(bytes, o + 3);
        types[t] = (types[t] || 0) + 1;
        ids[id] = (ids[id] || 0) + 1;
        n++;
      }
      return { start: start, end: end, records: n, types: types, ids: ids };
    }
    for (var s = 0; s < nsec; s++) {
      if (isIndex8Sector(bytes, s * SECTOR)) {
        if (runStart < 0) runStart = s;
      } else if (runStart >= 0) {
        regions.push(summarise(runStart * SECTOR, s * SECTOR));
        runStart = -1;
      }
    }
    if (runStart >= 0) regions.push(summarise(runStart * SECTOR, nsec * SECTOR));
    return regions;
  }

  function ebookKeys(bytes) {
    var base = SECTOR + 1, n = Math.floor((BLOCK - SECTOR - 1) / 4);
    var inc = 0, checked = 0, prev = -1, first = null, last = null;
    for (var i = 0; i < n && base + i * 4 + 4 <= bytes.length; i++) {
      var v = be32(bytes, base + i * 4);
      if (i === 0) first = v;
      if (prev >= 0) { if (v > prev) inc++; checked++; }
      prev = v; last = v;
    }
    return {
      prefix_byte: bytes[SECTOR], keys_checked: checked + 1,
      strictly_increasing: inc, first_key: first, last_key: last
    };
  }

  function mp3Runs(bytes, minFrames) {
    minFrames = minFrames || 10;
    var syncs = [];
    for (var i = 0; i + 4 <= bytes.length; i++) {
      if (bytes[i] === 0xff && bytes[i + 1] === 0xfb &&
          bytes[i + 2] === 0xb4 && bytes[i + 3] === 0x64) syncs.push(i);
    }
    var runs = [], start = null, prev = null, count = 0;
    function flush() {
      if (start !== null && count >= minFrames) {
        runs.push({
          start: start, end: prev + MP3_FRAME, frames: count,
          bytes: (prev + MP3_FRAME) - start,
          duration_s: Math.round(((prev + MP3_FRAME - start) * 8 / 192000) * 100) / 100
        });
      }
    }
    syncs.forEach(function (s) {
      if (prev !== null && s - prev === MP3_FRAME) count++;
      else { flush(); start = s; count = 1; }
      prev = s;
    });
    flush();
    return { syncs: syncs.length, runs: runs };
  }

  function fatDirectory(bytes, offset) {
    var entries = [], lfn = {};
    for (var i = offset; i + 32 <= Math.min(offset + 8192, bytes.length); i += 32) {
      var b0 = bytes[i];
      if (b0 === 0x00) break;
      if (b0 === 0xe5) continue;
      var attr = bytes[i + 11];
      if (attr === 0x0f) {
        var seq = b0 & 0x1f, s = "";
        var parts = [[1, 10], [14, 12], [28, 4]];
        for (var p = 0; p < 3; p++) {
          for (var c = parts[p][0]; c < parts[p][0] + parts[p][1]; c += 2) {
            var ch = le16(bytes, i + c);
            if (ch === 0 || ch === 0xffff) break;
            s += String.fromCharCode(ch);
          }
        }
        lfn[seq] = s;
      } else {
        var name = ascii(bytes, i, 8).trim(), ext = ascii(bytes, i + 8, 3).trim();
        var ln = Object.keys(lfn).sort().map(function (k) { return lfn[k]; }).join("");
        entries.push({
          name_83: name + (ext ? "." + ext : ""), long_name: ln,
          attr: "0x" + attr.toString(16), cluster: le16(bytes, i + 26),
          size: le32(bytes, i + 28)
        });
        lfn = {};
      }
    }
    return entries;
  }

  function findGuids(bytes) {
    var out = [], s = "";
    for (var i = 0; i + 1 < bytes.length; i += 2) {
      var ch = bytes[i], hi = bytes[i + 1];
      if (hi === 0 && ch >= 0x20 && ch < 0x7f) { s += String.fromCharCode(ch); }
      else {
        if (s.length >= 30 && s.charAt(0) === "{" && s.charAt(s.length - 1) === "}") {
          out.push({ offset: i - s.length * 2, text: s });
        }
        s = String.fromCharCode(ch);
        if (hi !== 0) s = "";
      }
    }
    return out;
  }

  function parseLib(buffer, filename) {
    var bytes = new Uint8Array(buffer);
    var inv = {
      file: filename || "file.LIB",
      size: bytes.length,
      hash_fnv1a: fnv1a(bytes),
      sectors: Math.floor(bytes.length / SECTOR),
      blocks_64k: Math.ceil(bytes.length / BLOCK) || 0,
      headers: [], is_stock_size: false
    };
    for (var k in TEMPLATES) {
      if (TEMPLATES[k].size === bytes.length) inv.is_stock_size = true;
    }
    for (var blk = 0; blk < inv.blocks_64k && blk < 6; blk++) {
      var h = parseHeader(bytes, blk * BLOCK);
      if (h) { h.block = blk; inv.headers.push(h); }
    }
    var pics = parsePicture(bytes);
    if (pics.length) inv.picture_records = pics;
    var regions = findIndex8Regions(bytes);
    if (regions.length) inv.index8_regions = regions;
    var db = inv.headers.length ? inv.headers[0].db_name.toUpperCase() : "";
    if (db === "EBOOK") inv.ebook_keys = ebookKeys(bytes);
    if (db === "M3U") {
      var m = mp3Runs(bytes, 10);
      inv.mp3_frame_syncs = m.syncs;
      inv.mp3_runs = m.runs;
      inv.fat_directory = fatDirectory(bytes, BLOCK);
      inv.guid_texts = findGuids(bytes);
    }
    return inv;
  }

  function buildHeader(dbName, tables) {
    var sec = new Uint8Array(SECTOR);
    for (var i = 0; i < dbName.length && i < 16; i++) sec[i] = dbName.charCodeAt(i);
    sec[10] = 1;
    (tables || []).slice(0, 4).forEach(function (t, slot) {
      for (var j = 0; j < t.length && j < 28; j++) sec[16 + 28 * slot + j] = t.charCodeAt(j);
    });
    sec[510] = 0x55; sec[511] = 0xaa;
    return sec;
  }

  function buildBlankLib(dbName) {
    var key = String(dbName).toUpperCase();
    var tmpl = TEMPLATES[key];
    if (!tmpl) throw new Error("unknown library: " + dbName);
    var buf = new Uint8Array(tmpl.size);
    var hdr = buildHeader(key, tmpl.tables);
    buf.set(hdr, 0);
    if (key !== "M3U" && buf.length >= BLOCK + SECTOR) {
      var hdr1 = new Uint8Array(hdr);
      if (key === "PICTURE") { hdr1[8] = 1; hdr1[36] = 2; hdr1[38] = 3; }
      buf.set(hdr1, BLOCK);
    }
    return buf.buffer;
  }

  function verifyLib(buffer) {
    var bytes = new Uint8Array(buffer), problems = [];
    if (bytes.length % SECTOR) problems.push("size is not a multiple of 512");
    var hdr = parseHeader(bytes, 0);
    if (!hdr) problems.push("no valid header sector (55AA) at offset 0");
    else {
      var tmpl = TEMPLATES[hdr.db_name.toUpperCase()];
      if (tmpl) {
        if (bytes.length !== tmpl.size) {
          problems.push(hdr.db_name + ".LIB stock size is " + tmpl.size +
                        ", got " + bytes.length);
        }
        tmpl.tables.forEach(function (want, slot) {
          if (want && hdr.tables[slot] !== want) {
            problems.push("table slot " + slot + ": expected " + want +
                          ", got " + (hdr.tables[slot] || "(empty)"));
          }
        });
      }
    }
    return { ok: problems.length === 0, problems: problems, header: hdr };
  }

  global.NexusLib = {
    SECTOR: SECTOR, BLOCK: BLOCK, TEMPLATES: TEMPLATES,
    parseLib: parseLib, parseHeader: parseHeader,
    buildBlankLib: buildBlankLib, verifyLib: verifyLib
  };
})(window);
