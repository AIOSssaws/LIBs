# Nexus OS for Conrain MP3 — Android app (M301 / M301pro)

A tiny Kotlin **WebView shell** that installs the real Nexus OS on an
Android Conrain. The bundled `nexus-os/` web app runs inside the APK;
the **💬 NexusCord app inside it loads the live Nexus deployment**
(`nexus-production-0f25f4ec.up.railway.app/friends`) in an iframe —
sign-in, friends and voice work against the live server. No account
or server code changes needed.

> **Easiest: download the pre-built APK** —
> [nexus-os-android-v1.0.0 release](https://github.com/AIOSssaws/LIBs/releases/tag/nexus-os-android-v1.0.0)
> (direct: `…/releases/download/nexus-os-android-v1.0.0/app-debug.apk`;
> built by GitHub Actions — `.github/workflows/build-apk.yml` — no
> Android Studio needed). Copy it to the Conrain and tap to install.
> Building it yourself in Android Studio still works (steps below).

## Build the APK (Android Studio)

1. Install **Android Studio** (free) — first run downloads the SDK.
2. Sync the web OS into the project:
   - macOS/Linux: `sh port/android/sync-assets.sh`
   - Windows PowerShell:
     `Copy-Item -Recurse nexus-os port\android\app\src\main\assets\nexus-os`
     and the same for `salvage`.
3. **File → Open** → choose the `port/android/` folder → **Sync now**
   (Android Studio creates the Gradle wrapper if missing).
4. **Build → Build App Bundle(s) / APK(s) → Build APK(s)**.
   Output: `app/build/outputs/apk/debug/app-debug.apk`.
   (Release: *Build → Generate Signed App Bundle/APK* with your own
   keystore; the debug APK installs fine for personal use.)

## Install on the Conrain

1. Copy the APK to the Conrain (USB/TF) or `adb install app-debug.apk`.
2. On the device: **Settings → allow installs from this source**
   (file manager/browser), tap the APK → **Install**.
3. Launch **Nexus OS** from the app drawer. Grant mic/camera when
   asked (only needed for NexusCord voice/video).
4. Boot → tap lock screen → use Music, Pictures… and **💬 NexusCord**
   (sign in inside the frame; **Open live ↗** opens the full site).

## How it works

- `WebViewAssetLoader` serves `assets/nexus-os/` on
  `https://appassets.androidplatform.net` — a real https origin, so
  the cross-origin NexusCord iframe, cookies/localStorage sign-in and
  the ghost-song `<audio>` (`../salvage/…`, kept side-by-side) all work.
- Main-frame links leaving the OS, and `target=_blank` popups
  ("Open live"), open in the system browser.
- `minSdk 26` (Android 8+), `compileSdk/targetSdk 34`, single
  `MainActivity`, no appcompat — only `androidx.webkit` dependency.

## No-build alternatives

- **Copy-it path:** run `install-to-conrain.bat E:` (Windows) or
  `./install-to-conrain.sh /Volumes/Conrain` (macOS/Linux), then open
  `NexusOS/nexus-os/index.html` in Chrome on the device.
- **Home-screen path:** open the hosted/live `nexus-os/` in Chrome →
  **⋮ → Add to Home screen** (PWA manifest + icons included;
  offline shell via `sw.js` on https).

## RTOS Conrain (M4S-class)

These players can't run a WebView/HTML shell in the stock firmware
(see `docs/HARDWARE.md`). On them you install **media + the six
`.LIB` libraries** only; NexusCord runs in a phone/PC browser.
