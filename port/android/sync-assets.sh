#!/bin/sh
# Copy the web OS into the Android project assets (run before building):
#   sh port/android/sync-assets.sh
# nexus-os/ and salvage/ stay side by side so the Music app's
# ../salvage/m3u-ghost-song.mp3 path keeps working inside the APK.
# Windows (PowerShell):
#   Copy-Item -Recurse nexus-os port\android\app\src\main\assets\nexus-os
#   Copy-Item -Recurse salvage  port\android\app\src\main\assets\salvage
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ASSETS="$HERE/app/src/main/assets"
mkdir -p "$ASSETS"
rm -rf "$ASSETS/nexus-os" "$ASSETS/salvage"
cp -R "$HERE/../../nexus-os" "$ASSETS/nexus-os"
cp -R "$HERE/../../salvage"  "$ASSETS/salvage"
echo "synced -> $ASSETS"
