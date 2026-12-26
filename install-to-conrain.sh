#!/bin/sh
# Install Nexus OS for Conrain MP3 (+ NexusCord app) onto a Conrain.
#
# Usage:
#   ./install-to-conrain.sh /path/to/conrain
# e.g. macOS:  ./install-to-conrain.sh /Volumes/Conrain
#      Linux:  ./install-to-conrain.sh /media/$USER/Conrain  (after mounting)
#
# Copies nexus-os/ and salvage/ into <conrain>/NexusOS/ (side by side,
# which the Music app's ../salvage/ path expects). Your existing .LIB
# library files are listed but NEVER modified or deleted. Media
# folders (MUSIC, VIDEO, PICTURE, EBOOK) are created if missing.
# Windows: use install-to-conrain.bat instead.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DEST=${1:?"Usage: $0 /path/to/conrain   (e.g. /Volumes/Conrain)"}

if [ ! -d "$DEST" ]; then
  echo "error: '$DEST' is not a folder -- mount/connect the Conrain first, then pass its path." >&2
  exit 1
fi

TARGET="$DEST/NexusOS"
mkdir -p "$TARGET"
echo "Installing Nexus OS for Conrain MP3 -> $TARGET"
cp -R "$SCRIPT_DIR/nexus-os" "$TARGET/"
cp -R "$SCRIPT_DIR/salvage"  "$TARGET/"

for d in MUSIC VIDEO PICTURE EBOOK; do
  if [ ! -d "$DEST/$d" ]; then mkdir -p "$DEST/$d"; echo "created media folder: $DEST/$d"; fi
done

echo
echo "Your .LIB libraries (left untouched):"
found=0
for lib in "$DEST"/*.LIB; do
  [ -e "$lib" ] || continue
  found=1; ls -l "$lib" | awk '{print "  " $5 "  " $9}'
done
[ "$found" = 1 ] || echo "  (none found in root -- the player will create/rescan its indexes on first boot)"

# verify the copy
test -f "$TARGET/nexus-os/index.html"
test -f "$TARGET/salvage/m3u-ghost-song.mp3"
test -f "$TARGET/nexus-os/manifest.webmanifest"
echo
echo "Installed. On the Conrain (Android M301/M301pro):"
echo "  1. Open your file manager -> NexusOS/nexus-os/index.html in Chrome."
echo "  2. NexusCord: tap the NexusCord app inside Nexus OS (or Chrome menu ->"
echo "     Add to Home screen for the live chat: nexus-production-0f25f4ec.up.railway.app/friends)."
echo "Safely eject the Conrain before unplugging."
