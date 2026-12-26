#!/usr/bin/env python3
"""Nexus OS for Conrain MP3 -- the one-commandEverything runner.

Usage:
    python3 nexus.py            # verify + rebuild + test + serve
    python3 nexus.py --check    # verify + rebuild + test (no server; for CI)
    python3 nexus.py --port 8080

Or simply run `make` in the repo root (same thing), and `make check`
for the no-server variant. Stages:

  1. verify    the six stock .LIB files (headers, sizes, table slots)
  2. rebuild   salvage/m3u-ghost-song.mp3, salvage/inventory.json and
               nexus-os/js/libdata.js from the .LIB files
  3. test      Python unittests, the C port host test, `node --check`
               on the browser JS (tools that are unavailable are
               skipped with a warning, not a failure)
  4. serve     http://localhost:8000/nexus-os/  (Ctrl-C to stop)

If any stage fails, the server is NOT started and the exit code is 1.
"""
from __future__ import annotations

import argparse
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIBTOOL = ROOT / "tools" / "libtool.py"


def banner(step: str, title: str) -> None:
    print(f"\n=== [{step}] {title} ===", flush=True)


def run(cmd, **kw) -> int:
    print("+ " + " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, cwd=str(ROOT), **kw).returncode


def have_libs() -> list[str]:
    return sorted(str(p) for p in ROOT.glob("*.LIB"))


def stage(verify_only_libs: list[str]) -> list[str]:
    """Run verify + rebuild + tests. Returns list of failed stage names."""
    failures: list[str] = []
    libs = verify_only_libs

    banner("1/4", "Verify stock .LIB files")
    if libs:
        if run([sys.executable, str(LIBTOOL), "verify", *libs]) != 0:
            failures.append("verify")
    else:
        print("  ! no *.LIB files in repo root -- skipping verify/rebuild")

    if libs:
        banner("2/4", "Rebuild salvage artifacts + web data")
        rebuild = [
            [sys.executable, str(LIBTOOL), "salvage-mp3", "M3U.LIB",
             "-o", "salvage/m3u-ghost-song.mp3"],
            [sys.executable, str(LIBTOOL), "json", *libs,
             "-o", "salvage/inventory.json"],
            [sys.executable, str(LIBTOOL), "libdata",
             "-o", "nexus-os/js/libdata.js"],
        ]
        for cmd in rebuild:
            if run(cmd) != 0:
                failures.append("rebuild: " + " ".join(cmd[2:4]))
                break

    banner("3/4", "Test (Python unittests)")
    if run([sys.executable, "-m", "unittest", "discover", "-s",
            "tests", "-v"]) != 0:
        failures.append("python tests")

    banner("3/4", "Test (C port host test)")
    if shutil.which("make") and (shutil.which("cc") or shutil.which("gcc")) \
            and (ROOT / "MUSIC.LIB").exists():
        rc = run(["make", "-C", "port", "test"])
        run(["make", "-C", "port", "clean"])
        if rc != 0:
            failures.append("C port test")
    else:
        print("  ! make/cc or stock .LIB files unavailable -- skipping C test")

    banner("3/4", "Test (browser JS syntax)")
    if shutil.which("node"):
        for js in ("nexus-os/js/nexus.js", "nexus-os/js/libparse.js"):
            if run(["node", "--check", js]) != 0:
                failures.append(f"node --check {js}")
    else:
        print("  ! node unavailable -- skipping JS syntax check")

    return failures


def serve(port: int) -> int:
    banner("4/4", "Serve Nexus OS")
    # Fail fast with a clear hint if the port is already taken.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("0.0.0.0", port))
        except OSError:
            print(f"  ! port {port} is already in use. "
                  f"Try: python3 nexus.py --port {port + 1}")
            # Something may already be serving this repo -- check.
            return 1
    url = f"http://localhost:{port}/nexus-os/"
    print(f"  Nexus OS for Conrain MP3 -> {url}")
    print("  (boot -> tap the lock screen; Ctrl-C to stop)")
    try:
        return subprocess.run(
            [sys.executable, "-m", "http.server", str(port),
             "--bind", "0.0.0.0"], cwd=str(ROOT)).returncode
    except KeyboardInterrupt:
        print("\n  stopped.")
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Nexus OS for Conrain MP3: verify + rebuild + test + serve")
    ap.add_argument("--check", action="store_true",
                    help="run verify/rebuild/test only, do not start the server")
    ap.add_argument("--port", type=int, default=8000,
                    help="port for the web server (default 8000)")
    args = ap.parse_args(argv)

    print("Nexus OS for Conrain MP3 -- one-commandEverything")
    print(f"repo: {ROOT}")
    failures = stage(have_libs())

    if failures:
        print("\nFAILED stages: " + ", ".join(failures))
        print("Fix the above, then re-run:  python3 nexus.py")
        return 1

    print("\nAll checks passed.")
    if args.check:
        print("(--check: server not started. Run `python3 nexus.py` to serve.)")
        return 0
    print("Starting server...")
    return serve(args.port)


if __name__ == "__main__":
    sys.exit(main())
