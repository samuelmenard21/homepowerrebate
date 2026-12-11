#!/usr/bin/env python3
"""Weekly refresh of /heat-pump-vs-oil-propane-cost/ (added 2026-12-10). EIA posts new residential heating oil and propane prices each Monday, October to March.

Pulls the EIA page, and if the week is newer than the one on file rebuilds the page and runs only the steps that touch it (never the site-wide post-steps):
the oil page, its Dataset block and quick answers (add_cost_seo), the state hub boxes, the restamp, the checker and the sitemap. Prints the old and new week.
Then commit the changed files and open a PR. `--force` rebuilds even when the week is unchanged."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data/hp-vs-gas/eia-oil-propane.json"


def run(*a):
    r = subprocess.run([sys.executable, *[str(ROOT / "scripts" / x) if x.endswith(".py") else x for x in a]], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{a[0]} failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    return r.stdout


def week():
    return json.loads(DATA.read_text())["week_of"]["heating_oil"]


def main():
    old = week()
    run("pull_eia_oil_propane.py")
    new = week()
    if new == old and "--force" not in sys.argv:
        print(f"no new EIA week (still {old}); nothing to do")
        return
    run("build_hp_oil.py")
    run("add_cost_seo.py")
    run("apply_canonical_nav_footer.py")
    run("check_hp_oil.py")
    run("generate_sitemap.py")
    print(f"EIA week {old} -> {new}: rebuilt /heat-pump-vs-oil-propane-cost/, hub boxes and dataset dates. Review `git status`, then commit and open a PR.")


if __name__ == "__main__":
    main()
