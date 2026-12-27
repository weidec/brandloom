#!/usr/bin/env python3
"""Capture BrandLoom with headless Chrome using an ephemeral local server.

Usage (from the repository root):
    python tools/capture_screenshot.py
    python tools/capture_screenshot.py --width 1440 --height 3400 --out docs/screenshots/studio-full.png

The helper is deliberately optional: the app and the unit tests do not need
Chrome. It starts BrandLoom in-process on 127.0.0.1 with a free port, launches
Chrome with a throw-away profile, waits for the SPA to render, writes a PNG and
cleans everything up.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brandloom.server import create_server  # noqa: E402


def find_chrome(explicit: str | None = None) -> str | None:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    for name in ("BRANDLOOM_CHROME", "CHROME_PATH"):
        value = os.environ.get(name)
        if value:
            candidates.append(value)
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    if os.name == "nt":
        for root in (os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", ""), os.environ.get("LOCALAPPDATA", "")):
            if root:
                candidates.append(os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"))
    elif sys.platform == "darwin":
        candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="explicit path to a Chrome/Chromium executable")
    parser.add_argument("--out", default="docs/screenshots/studio.png", help="PNG path, relative to the repo root")
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=1040)
    parser.add_argument("--budget-ms", type=int, default=5000, help="Chrome virtual time budget")
    args = parser.parse_args(argv)

    chrome = find_chrome(args.chrome)
    if not chrome:
        print("Chrome/Chromium was not found. Pass --chrome or set BRANDLOOM_CHROME.", file=sys.stderr)
        return 2
    out_path = (ROOT / args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    server = create_server(0, quiet=True)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}/"
    profile = tempfile.mkdtemp(prefix="brandloom-chrome-")
    try:
        command = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--force-device-scale-factor=1",
            f"--user-data-dir={profile}",
            f"--window-size={args.width},{args.height}",
            f"--virtual-time-budget={args.budget_ms}",
            f"--screenshot={out_path}",
            url,
        ]
        process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            process.wait(timeout=75)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
            print("Chrome timed out while capturing the screenshot.", file=sys.stderr)
            return 1
        deadline = time.time() + 5
        while not out_path.is_file() and time.time() < deadline:
            time.sleep(0.1)
        if not out_path.is_file():
            print("Chrome exited without writing the screenshot.", file=sys.stderr)
            return 1
        print(f"Saved {out_path} ({out_path.stat().st_size} bytes) from {url}")
        return 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
