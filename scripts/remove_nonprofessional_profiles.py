#!/usr/bin/env python3
"""Remove profiles of businesses that are not home energy installers (solar panel cleaners, window tinters, a photo studio, a bar...).

Their Google listing matched a "solar" search, so they were scraped into installers/json, but they have no ranking row.
For each profile path below: block the business (data/installer-blocklist.json: rankings builder and Places scraper skip it),
strip it from installers/json, delete the profile with a 301 to the city's installer list, and drop links to it.
Then rebuild /get-quotes/ and compact redirects. Run from a worktree of origin/main; idempotent (a removed profile is skipped).
"""
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import installer_blocklist as bl  # noqa: E402
import remove_installer as ri  # noqa: E402

REASON = "not a home energy installer (cleaning, tinting, shades, studio, bar or marketplace)"
PATHS = """ab/st-albert/lose-the-lint-dryer-vent-cleaning ca/bakersfield/solar-panel-guide
ca/chula-vista/onpoint-solar-panel-cleaning-chula-vista ca/chula-vista/saturn-solar-cleaning ca/escondido/sunclear-window-and-solar-cleaning
ca/folsom/folsom-solar-cleaning ca/fremont/california-solar-care-solar-panel-cleaning ca/fresno/ca-solar-wash
ca/fresno/golden-rays-solar-cleaning-co ca/fresno/jl-solar-panel-cleaning-services ca/glendale/solar-studios
ca/long-beach/guru-solar-cleaning ca/long-beach/jts-solar-and-window-cleaning ca/los-angeles/smart-solar-panel-cleaning-los-angeles
ca/moreno-valley/moval-solar-panel-cleaning ca/pasadena/prestige-solar-cleaning ca/roseville/norcal-solar-gutter-cleaning
ca/sacramento/panel-pros-solar-cleaning-and-maintenance ca/sacramento/premium-solar-cleaning ca/sacramento/suns-solar-cleaning
ca/san-diego/onpoint-solar-panel-cleaning-clairemont ca/san-jose/smart-solar-panel-cleaning-san-jose ca/santa-monica/sm-solar-window-cleaning
co/fort-collins/skylight-specialists-inc ma/boston/energysage ny/newburgh/eclipse-solar-control-products
ny/poughkeepsie/solar-shades-window-tinting ny/smithtown/metrosolar-window-films
ny/syracuse/cny-solar-protection-window-tinting-and-remote-car-starters
on/brampton/tints-films-ltd-security-film-solar-film-frosted-film-bird-film-installation on/cambridge/solar-dental
on/hamilton/solarproof-mobile-tint on/london/rainforest-sprinklers-lighting on/peterborough/daylight-pro-solatube-skylights
pa/philadelphia/solar-myth""".split()


def redirect_for(region, city):
    for sv in ("heat-pump", "solar", "insulation", "battery"):
        u = f"/installers/{region}/{city}/{sv}/"
        if (ROOT / u.strip("/") / "index.html").exists():
            return u
    u = f"/installers/{region}/{city}/"
    return u if (ROOT / u.strip("/") / "index.html").exists() else "/installers/"


def main():
    entries = json.loads(bl.FILE.read_text()) if bl.FILE.exists() else []
    gone = []
    for p in PATHS:
        d = ROOT / "installers" / "profiles" / p
        f = d / "index.html"
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8")
        name = re.sub(r"&amp;", "&", re.search(r"<h1>(.*?)</h1>", t).group(1))
        region, city = p.split("/")[:2]
        site = (re.search(r'href="(https?://[^"]+)"[^>]*class="ip-btn ip-btn-primary"', t) or [0, ""])[1]
        cid = bl._cid((re.search(r'href="(https://maps\.google\.com/[^"]+)"', t) or [0, ""])[1])
        entries.append({"name": name, "city": city.replace("-", " ").title(), "email": "", "website": site, "cid": cid,
                        "reason": REASON, "date": date.today().isoformat()})
        bl.FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        bl._KEYS = None
        gone += ri.remove_profiles(name, [city.replace("-", " ")], redirect_for(region, city))
    print(f"{ri.strip_json()} installers/json entries removed; {len(gone)} profiles deleted")
    for cmd in ("scripts/build_get_quotes.py", "scripts/compact_redirects.py"):
        subprocess.run([sys.executable, cmd], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
