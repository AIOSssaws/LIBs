# Conrain hardware — research notes for the Nexus OS port

## What "Conrain" is

Conrain is a brand of touch-screen MP3/MP4 players sold mainly through
Amazon. Two distinct product lines matter for Nexus OS:

| | M301 / M301pro | M4S-class (incl. 2.4″ models) |
|---|---|---|
| OS | **Android** 9.0 (M301) / Android 13 (M301pro) | Proprietary RTOS-style firmware (no Android listed) |
| Display | 4.02″ IPS touch, 640×1136 | 2.4″ TFT touch, 240×320 |
| SoC (listed) | MediaTek MTK6750, 8-core | Not published (low-power media SoC of the Actions/Rockchip class typical for this platform) |
| Memory | 2 GB RAM + 16 GB / 4 GB + 32 GB, +64 GB TF card included | 128 GB built-in in the M4S listing |
| Extras | Wi-Fi, Bluetooth 4.1/5.0, camera (M301), Play Store, Spotify/Audible/Kindle preinstalled | FM radio (headphone antenna), voice recorder, e-book reader, alarm clock, 26 languages |
| Audio formats | MP3/WAV/APE/FLAC/AAC | MP3/WMA/APE/FLAC/WAV/AAC |
| Video formats | AVI/MKV/RMVB/MP4/MPG/MOV | — |
| Battery | 2 000 mAh | 300 mAh |

Sources: Amazon listings for Conrain M301, M301pro and M4S
retrieved 2026-12-26 (see git history / PR description for URLs).

## Where these `.LIB` files come from

The six files in this repo (fixed sizes 384 000 ×4, 1 485 312,
1 536 000 bytes) match — byte-size for byte-size — the library set
found on the **non-Android** generation of players: the Xemio-240,
the BT-Voice-Recorder DVR-188 (whose owner lists identical files on
both device memory and TF card, plus `USERPL1.PL`–`USERPL3.PL`,
`MUSICBMK.BMK`, a `RECORD\` folder and a `MUSIC\` folder), and Axloie
S7 earbuds (`MUSIC.LIB`, "exactly 1,500 KB no matter what", with
`ALLSONG ALBUM ARTIST GENRE` tables and a LAME silence tail — the same
artefacts dissected in `docs/FORMAT.md`).

**Most likely:** your files were copied from a non-Android Conrain
model (M4S-class) or from its TF card. On Android M301 units the stock
music app (Hiby) uses its own database, so this `.LIB` family belongs
to the RTOS-line firmware convention that Conrain shares with the
white-label platform above.

## What this means for Nexus OS

| Target | What Nexus OS is there | Status in this repo |
|---|---|---|
| Any PC/browser today | Full shell: boot, desktop, Music/Audible/Pictures/Videos/Ebooks/Playlists/Files/Terminal/Recorder/Radio/Settings, live `.LIB` parsing + factory-reset writer | ✅ `nexus-os/` (this is the live preview) |
| Android M301/M301pro | A launcher/home replacement or a media app that reads/writes the stock `.LIB` databases so the stock player and Nexus OS share one library. Screen target 640×1136 | 🟡 Device frame preview built in; Android app not started (needs your model confirmation + SDK setup) |
| RTOS M4S-class | Native shell on the media SoC, using `port/nexus_lib.c` to parse libraries on-device, UI sized 240×320 | 🟡 Parser core done and host-tested (`port/`); UI/firmware integration needs the exact SoC + stock firmware dump |
| PC tools | `libtool.py` to inspect/salvage/rebuild libraries on a TF card | ✅ `tools/` |

## Roadmap to a real on-device Nexus OS

1. **Identify your exact unit.** Settings → About (model / Android or
   not), the FCC ID / model sticker, and a full listing of the TF card
   root. We especially need the files *not* in this upload:
   `USERPL*.PL`, `MUSICBMK.BMK`, and what folders (`MUSIC\`, `VIDEO\`, …)
   sit next to the `.LIB`s.
2. **Populate one library for real.** Put a few songs/photos on the
   card, let the stock player rebuild its indexes, copy the `.LIB`s
   back. Diffing a populated file against the empty templates in this
   repo will pin down the semantics marked *unknown* in
   `docs/FORMAT.md` (table boundaries, `type`/`id` meanings, EBOOK key
   meaning, PICTURE records past block 1).
3. **Dump the stock firmware** (vendor USB update tool / SD-card
   update package) and identify the SoC. That decides the SDK:
   Actions ATS/ATJ toolchain, Rockchip RK-series, or an Android APK.
4. **Port in layers:** `port/nexus_lib.c` (done) → storage layer
   (FAT/exFAT via the SDK's filesystem) → media decoders already in
   the SDK → Nexus OS shell UI at 240×320 or 640×1136.
5. **Keep the PC tools as the test bench.** Every on-device parser
   change should round-trip through `tools/libtool.py` and the
   `tests/` suite first.

## Honest limits

This repository cannot produce a flashable firmware image for an
unidentified SoC, and it doesn't pretend to: `nexus-os/` is a complete
working OS *shell + library engine* that runs today, `tools/` manipulates
the genuine stock files, and `port/` is the host-tested C core the
firmware port starts from. Steps 1–3 above are the gate to real
hardware — they need information only your device can give.
