# Nexus OS for Conrain MP3

**Nexus OS** — a media-player operating system for Conrain MP3 players,
built around the device's own library databases. This repo started
with nothing but the six stock files from the device
(`MUSIC.LIB`, `VIDEO.LIB`, `PICTURE.LIB`, `EBOOK.LIB`, `AUDIBLE.LIB`,
`M3U.LIB`); everything here was reverse-engineered from them.

> **One command does everything:** run `make` (or `python3 nexus.py`)
> in the repo root — it verifies the six `.LIB` files, rebuilds the
> salvage artifacts + web data, runs all tests (Python, C port, JS
> syntax), then starts the server. Open http://localhost:8000/nexus-os/,
> boot → tap the lock screen → desktop. Switch the frame (top-right)
> between Conrain MP3 (full), Conrain M301 (640×1136) and the
> Conrain M4S MP3 player (240×320). `make check` runs everything
> except the server (handy for CI).

## What's inside

```
nexus-os/            The OS: boot, desktop, window manager, 12 apps
  index.html
  css/nexus.css
  css/nexuscord.css  NexusCord iframe shell styles
  js/nexus.js        shell + apps (Music, NexusCord, Audible, Pictures,
                     Videos, Ebooks, Playlists, Files, Terminal,
                     Recorder, Radio, Settings)
  js/libparse.js     live .LIB parser + blank-library builder (browser)
  js/libdata.js      baked-in parse of your six files (generated)
tools/
  nexus_lib.py       .LIB engine: headers, PICTURE records, MUSIC/
                     AUDIBLE index records, EBOOK keys, M3U salvage,
                     blank-library + picture-index writers
  libtool.py         CLI: inspect / json / salvage-mp3 / build-blank /
                     index-pictures / verify / libdata
port/                nexus_lib.c — portable C core for the on-device
                     port (host-tested: make -C port test)
salvage/             What was hidden in your files:
  m3u-ghost-song.mp3 a deleted 192 kbps song recovered from M3U.LIB
  inventory.json     full forensic parse of all six files
  indexer-volume-guid.txt
docs/
  FORMAT.md          the .LIB format spec (with confidence levels)
  HARDWARE.md        Conrain research + honest port roadmap
  FORENSICS.md       inventory of your exact files
tests/               python3 -m unittest discover -s tests
```

## Highlights (all real, all from your files)

* **Music** views are `MUSIC.LIB`'s own tables — ALLSONG / ALBUM /
  ARTIST / GENRE. The bundled database is an empty template (no song
  names exist in it), so the player also plays the **ghost song
  salvaged from `M3U.LIB`** and any audio files you drop in.
* **Pictures** shows the only two real records in `PICTURE.LIB`:
  `www.YTS.LT.jpg` (15 613 B, 128×992) and
  `Jason_and_Lucia_Robbery_po` (78 B, 160×640), field by field.
* **NexusCord** embeds the live Nexus chat deployment
  (nexus-production-0f25f4ec.up.railway.app/friends) in an iframe —
  sign in inside the frame, or use **Open live ↗** full-screen.
* **Playlists** lists the salvaged MP3 runs, the ghost Windows FAT
  directory (`IndexerVolumeGuid`, `WPSettings.dat`) and its GUID —
  plus a playlist builder that exports `.m3u`.
* **Files · LIB Inspector** parses any `.LIB` you drop in, live, in
  the browser (same logic as the Python engine).
* **Settings → Factory reset** downloads six fresh, empty,
  stock-format `.LIB` files generated on the spot.
* **Terminal**: try `libinfo MUSIC.LIB`, `ghost`, `open pictures`.

## Downloading to your Conrain MP3 — what to get, and how

Everything is downloaded on a **PC first**, then copied to the player
over USB. Nothing on this list needs an app store on the Conrain
itself.

### What to download

| Download | Size | Put it where | Who needs it |
|---|---:|---|---|
| This repo as a ZIP (green **Code → Download ZIP** on GitHub) or `git clone https://github.com/AIOSssaws/LIBs` | under 10 MB | PC first | everybody |
| `nexus-os/` folder (the Nexus OS shell) | ~120 KB | Android Conrain internal storage (see step 4) | M301 / M301pro only — see the honest note below |
| `salvage/` folder next to `nexus-os/` (so the Music app finds the ghost song) | ~1.4 MB | same place as `nexus-os/` | M301 / M301pro, if you want the salvaged song in the player |
| Six blank `.LIB` files (`MUSIC` 1,536,000 B · `M3U` 1,485,312 B · `VIDEO`/`PICTURE`/`EBOOK`/`AUDIBLE` 384,000 B each) | 4,557,312 B total | TF card / device root (only when factory-resetting) | only if you replace the stock libraries — get them from Nexus OS **Settings → Factory-reset libraries**, or `libtool build-blank` |
| `salvage/m3u-ghost-song.mp3` on its own | 1.36 MB | the player's `MUSIC\` folder | optional — even the stock player can play it |
| **NexusCord** | **nothing to download** | web only: <https://nexus-production-0f25f4ec.up.railway.app/friends> | everyone — sign in / create an account in a browser, or open the 💬 NexusCord app inside Nexus OS |

### How, step by step

0. **Back up first (do not skip).** Plug the Conrain into the PC with
   its USB-C cable and choose **File Transfer** (MTouch/MTP) or
   **USB disk** mode, whichever your model offers. Copy every existing
   `*.LIB` file (and anything named `USERPL*.PL` / `MUSICBMK.BMK`)
   into a backup folder on the PC, e.g. `Conrain-backup-original\`.
   Keep the filenames exactly as they are — uppercase, `.LIB`.
1. **Download on the PC.** GitHub → green **Code** button →
   **Download ZIP**, then unzip it somewhere handy. (Developers:
   `git clone https://github.com/AIOSssaws/LIBs`.)
2. **Copy your media into the player's own folders.** Songs into
   `MUSIC\` (MP3/WAV/FLAC/APE/AAC/WMA), videos into `VIDEO\`
   (MP4/AVI/MOV…), photos into `PICTURE\` (JPG), ebooks into
   `EBOOK\` (TXT). Use the folder names **already on your card** —
   don't rename the `.LIB` files, and never open a `.LIB` in Notepad.
3. *(Optional, PC)* **Rebuild the picture index yourself:**
   `python3 tools/libtool.py index-pictures -o PICTURE.LIB photo1.jpg photo2.jpg`
   then copy that `PICTURE.LIB` to the card root. Skip this if you'd
   rather let the stock player rescan the card on first boot.
4. **Android Conrain (M301 / M301pro): install the Nexus OS shell.**
   Copy the **`nexus-os\` and `salvage\` folders side by side** (e.g.
   internal storage root) — the Music app finds the ghost song at
   `../salvage/`, so keep that layout. Open your file manager, tap
   `nexus-os\index.html`, choose Chrome/your browser, and the OS
   boots. For NexusCord: open the live link above in Chrome →
   **⋮ menu → Add to Home screen** → name it *NexusCord*.
5. **RTOS Conrain (M4S-class MP3 player):** be honest with yourself —
   the HTML shell can't run inside the stock firmware *yet* (the
   on-device port is the roadmap in `docs/HARDWARE.md`). What you
   copy to these players is **media + libraries only** (steps 2–3):
   the stock firmware indexes them with the same `.LIB` databases
   Nexus OS reads, and NexusCord runs on your phone/PC browser.
6. **Factory-reset libraries (only if you want clean databases):**
   in Nexus OS open **Settings → Download all 6 blank `.LIB` files**,
   copy them over the old ones in the card root (your step-0 backup
   makes this safe and reversible), then eject.
7. **Safely eject, then first boot.** Use Windows *Eject* / macOS
   *Unmount* before unplugging — never yank the cable mid-copy.
   The first boot rescans/rebuilds indexes and can take a few
   minutes: leave the player plugged in or well charged and don't
   power it off halfway.

> ⚠️ **Safety:** back up before replacing any `.LIB`; keep exact
> filenames (`MUSIC.LIB`, not `music.lib` or `MUSIC (1).LIB`); if the
> player ever boot-loops after a library swap, power off, copy your
> step-0 backups back, and eject properly — that restores the stock
> state. The `.LIB` files are databases, not documents: edit them
> only with `tools/libtool.py` / the Files app.

## Installing Nexus OS on your Conrain (with NexusCord)

Pick your Conrain type — the install is different:

### Android Conrain — M301 / M301pro: three ways, easiest first

1. **Copy & open (no build).** Plug the Conrain into the PC, then run
   `install-to-conrain.bat E:` (Windows; `E:` = Conrain drive) or
   `./install-to-conrain.sh /Volumes/Conrain` (macOS/Linux). It copies
   `nexus-os\` + `salvage\` into `NexusOS\` on the device (your `.LIB`
   libraries are listed, never touched). On the Conrain, open
   `NexusOS\nexus-os\index.html` in Chrome — Nexus OS boots, and
   **💬 NexusCord** is the app right after Music.
2. **Home-screen app.** In Chrome open the Nexus OS page (hosted, or
   the copied `index.html`) → **⋮ → Add to Home screen**. The PWA
   manifest + icons make it launch full-screen as *Nexus OS*; for
   chat add NexusCord too: open
   <https://nexus-production-0f25f4ec.up.railway.app/friends> →
   **⋮ → Add to Home screen** → name it *NexusCord*.
3. **Real installed app (APK).** Build `port/android/` in Android
   Studio (steps in `port/android/README.md`), install the APK, and
   launch **Nexus OS** like any app — NexusCord loads live inside it,
   mic/camera permission prompts included for voice.

### RTOS Conrain — M4S-class MP3 player: honest limit

The stock firmware on these players can't run an HTML shell *yet*
(the on-device port is the roadmap in `docs/HARDWARE.md`), so you
**don't install Nexus OS itself** — you copy **media + the six `.LIB`
libraries** to the card root/folders (see *Downloading* above). The
stock player reads the same databases Nexus OS is built on, and
NexusCord runs in your phone/PC browser.

## Tools quick start

**One command for everything** (verify → rebuild → test → serve):

```sh
make                      # or: python3 nexus.py
make check                # same checks, no server (or: python3 nexus.py --check)
```

Or run the steps individually:

```sh
python3 tools/libtool.py inspect MUSIC.LIB PICTURE.LIB M3U.LIB
python3 tools/libtool.py json *.LIB -o salvage/inventory.json
python3 tools/libtool.py salvage-mp3 M3U.LIB -o salvage/m3u-ghost-song.mp3
python3 tools/libtool.py build-blank MUSIC -o /tmp/MUSIC.LIB
python3 tools/libtool.py index-pictures -o /tmp/PICTURE.LIB photo.jpg
python3 tools/libtool.py verify *.LIB
python3 -m unittest discover -s tests      # all tests
make -C port test                          # C core host test
```

No dependencies beyond Python 3's standard library (the web OS is
vanilla HTML/CSS/JS, no build step).

## Honest scope

Nexus OS today is a complete, working shell + library engine that
runs in a browser and manipulates the genuine stock `.LIB` files.
It is **not** yet a flashable firmware image — that needs your exact
model/SoC and a stock firmware dump first. `docs/HARDWARE.md` lays
out the port path (M301 = Android track, M4S-class = RTOS track, with
`port/nexus_lib.c` as the shared core), and `docs/FORMAT.md` marks
every reverse-engineered field as *certain*, *probable*, or *unknown*
rather than guessing.

## Research credits

The format is shared across white-label players; prior public work on
the same files: Reverse Engineering Stack Exchange Q29253
(Xemio-240, DVR-188, Axloie reports) and github.com/xleph/MP3.LIB.
Conrain device specs (M301/M301pro/M4S) from Amazon listings,
summarised in `docs/HARDWARE.md`.
