#!/usr/bin/env python3
"""Fail when shared or family CSS changed since the critical CSS was last built.

Critical CSS (_partials/critical/*.css) is the first-screen rules inlined in each page. It is built from the stylesheets a page links
(index.json lists them per combination). If one of those files changes and the critical CSS is not rebuilt, the first paint
is styled from old rules until the full CSS loads. This records a hash of every linked stylesheet when the critical CSS is built
(_partials/critical/source-hashes.json) and fails when a file no longer matches.

  python3 scripts/check_critical_css.py            # check (CI)
  python3 scripts/check_critical_css.py --stamp    # record current hashes (build_critical_css.py does this after a build)
Fix a failure: run scripts/build_critical_css.py (see its header), restamp, commit the new files.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRIT = ROOT / "_partials" / "critical"
HASHES = CRIT / "source-hashes.json"


def digest(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()[:12]


def linked_files():
    index = json.loads((CRIT / "index.json").read_text())
    files = {link for entry in index.values() for link in entry["links"]}
    return sorted(files)


def current():
    out = {}
    for link in linked_files():
        p = ROOT / link.lstrip("/")
        out[link] = digest(p) if p.exists() else None
    return out


def main():
    now = current()
    if "--stamp" in sys.argv:
        HASHES.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
        print(f"Recorded {len(now)} stylesheet hashes.")
        return 0
    if not HASHES.exists():
        print("No source-hashes.json: run with --stamp once the critical CSS is current.")
        return 1
    saved = json.loads(HASHES.read_text())
    bad = [f"{k}: {'missing' if v is None else 'changed'}" for k, v in now.items() if saved.get(k) != v]
    if bad:
        print(f"{len(bad)} stylesheet(s) changed since the critical CSS was built:")
        for line in bad[:40]:
            print("  ", line)
        print("Run scripts/build_critical_css.py (needs a local server and Chrome), restamp, and commit.")
        return 1
    print(f"Critical CSS is in step with {len(now)} stylesheets.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
