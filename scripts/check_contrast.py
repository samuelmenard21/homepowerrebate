#!/usr/bin/env python3
"""Colour-contrast ratchet: one page per template at 390 and 1280 px (needs Chrome and scripts/og/node_modules).

  python3 scripts/check_contrast.py                  # fail if any text/background pair is under WCAG AA that is not in the baseline
  python3 scripts/check_contrast.py --update-baseline # accept today's list (counts only go down: fix, then update)
  python3 scripts/check_contrast.py --list            # print every failing pair

Runs a local server on a spare port, so it is a local check (in check_all.py --full), not a CI one. The baseline is
_partials/contrast-baseline.json. Flat colours only: text over images or gradients is skipped.
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "_partials" / "contrast-baseline.json"
PORT = 8890
# One page per template family. Paths must exist as <path>/index.html.
PAGES = [
    "/", "/ca/bc/", "/ca/bc/kelowna/", "/ca/bc/kelowna/heat-pump/", "/blog/", "/programs/", "/programs/bc-hydro-rebates/",
    "/get-quotes/", "/powerscore/", "/calculator/bc/", "/installers/heat-pump/", "/heating-assistance/",
    "/heat-pump-vs-gas-cost-by-state/", "/us/ny/",
]


def scan():
    missing = [p for p in PAGES if not (ROOT / p.strip("/") / "index.html").exists() and p != "/"]
    if missing:
        sys.exit(f"Pages missing, update PAGES: {missing}")
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    try:
        with tempfile.NamedTemporaryFile(suffix=".json") as tmp:
            subprocess.run(["node", str(ROOT / "scripts" / "contrast_scan.js"), f"http://127.0.0.1:{PORT}", tmp.name, *PAGES],
                           check=True)
            return json.load(open(tmp.name))
    finally:
        server.terminate()


def flatten(result):
    return {f"{page} :: {pair}": n for page, pairs in result.items() for pair, n in pairs.items()}


def main():
    now = flatten(scan())
    if "--list" in sys.argv:
        for k, n in sorted(now.items()):
            print(n, k)
        return 0
    if "--update-baseline" in sys.argv:
        BASELINE.write_text(json.dumps(sorted(now), indent=1) + "\n")
        print(f"Baseline: {len(now)} failing pairs.")
        return 0
    old = set(json.load(open(BASELINE))) if BASELINE.exists() else set()
    new = sorted(set(now) - old)
    fixed = len(old - set(now))
    if new:
        print(f"{len(new)} new contrast failures (WCAG AA, 4.5:1 or 3:1 for large text):")
        for k in new[:40]:
            print("  ", k)
        print("Use --amber-text (not --amber) for small amber text and white-on-amber buttons.")
        return 1
    print(f"No new contrast failures ({len(now)} known, {fixed} fixed since the baseline: run --update-baseline).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
