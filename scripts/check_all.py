#!/usr/bin/env python3
"""One command for every guard rail. CI runs this, and so should you before any merge.

    python3 scripts/check_all.py            # the fast checks CI runs (about 20 seconds)
    python3 scripts/check_all.py --full     # adds the slow ones (generator sync rebuilds every page: minutes)
    python3 scripts/check_all.py --list     # print the order and stop

It runs every check even when one fails, then lists what failed, so one run shows all the problems.
Add a new check to FAST (quick, runs on every pull request) or SLOW (rebuilds pages, local only).
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FAST = [
    ("Facts have id, status and verified_on", ["scripts/check_facts.py"]),
    ("Hub layout", ["scripts/check_hub_layout.py"]),
    ("Consistency (glossary, pill labels, banned terms)", ["scripts/check_consistency.py"]),
    ("Every region and city is listed everywhere", ["scripts/check_region_coverage.py"]),
    ("French pages match their facts", ["scripts/check_fr_pages.py"]),
    ("Internal links, redirects and shadowed pages", ["scripts/check_internal_links.py"]),
    ("Redirect rule limit (2,000 static, 100 dynamic)", ["scripts/compact_redirects.py", "--check"]),
    ("No new one-off stylesheet combinations", ["scripts/check_stylesheet_combos.py"]),
    ("Critical CSS is in step with the stylesheets", ["scripts/check_critical_css.py"]),
    ("Heat pump vs gas: US rates and page", ["scripts/check_hp_gas_tool.py"]),
    ("Heat pump vs gas: Canada rates and page", ["scripts/check_hp_gas_ca.py"]),
    ("Heat pump vs oil and propane: prices and page", ["scripts/check_hp_oil.py"]),
    ("Installer profiles match their ranking pages", ["scripts/check_profile_rankings.py"]),
    ("Heat pump vs baseboard: page matches the model", ["scripts/check_hp_baseboard.py"]),
    ("Running-cost tools: hub boxes, Dataset markup, llms.txt", ["scripts/check_cost_seo.py"]),
]

SLOW = [
    ("Rebuild equals live (generator sync)", ["scripts/check_generator_sync.py"]),
    ("Colour contrast (needs Chrome)", ["scripts/check_contrast.py"]),
    ("Near-duplicate pages", ["scripts/check_duplicate_content.py", "--near-duplicate-threshold", "0.90"]),
]


def main() -> int:
    args = set(sys.argv[1:])
    steps = FAST + (SLOW if "--full" in args else [])
    if "--list" in args:
        for name, cmd in steps:
            print(f"{name}: python3 {' '.join(cmd)}")
        return 0
    failed = []
    for name, cmd in steps:
        start = time.time()
        print(f"\n=== {name}", flush=True)
        result = subprocess.run([sys.executable, *cmd], cwd=ROOT)
        status = "ok" if result.returncode == 0 else "FAILED"
        print(f"--- {status} ({time.time() - start:.0f}s)", flush=True)
        if result.returncode != 0:
            failed.append(name)
    print("\n" + "=" * 60)
    if failed:
        print(f"{len(failed)} of {len(steps)} checks failed:")
        for name in failed:
            print(f"  - {name}")
        return 1
    print(f"All {len(steps)} checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
