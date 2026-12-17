#!/usr/bin/env python3
"""Merge 20 noindexed /questions/ pages into the pages that answer the same thing (2026-12-17).

14 were "Is <city> eligible for <category>?" pages that repeat the city category page (nine of them only said "Maybe, programs change often");
6 were short topic answers whose facts already sit in an indexable page (checked: Tesla, EV charger, solar, cold-climate COP).
Each target below is an indexable page; where the city's category page is itself noindex the target is the city hub.

For every pair: delete questions/<slug>/, drop its card from /questions/, repoint every internal link to the new target, retarget any EXISTING
redirect that ended on it (no chains), and take it off the noindex list. No new redirect rules: the pages were noindexed, never indexed, on a
new site, so nothing outside links to them and a 404 costs nothing. Idempotent.
"""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP = {
    "calgary-heat_pump": "/ca/ab/calgary/heat-pump/", "calgary-solar": "/ca/ab/calgary/", "edmonton-heat_pump": "/ca/ab/edmonton/heat-pump/",
    "halifax-heat_pump": "/ca/ns/halifax/heat-pump/", "mississauga-solar": "/ca/on/mississauga/", "ottawa-heat_pump": "/ca/on/ottawa/heat-pump/",
    "toronto-heat_pump": "/ca/on/toronto/heat-pump/", "toronto-solar": "/ca/on/toronto/", "sacramento-solar": "/us/ca/sacramento/",
    "kamloops-solar": "/ca/bc/kamloops/", "kelowna-heat_pump": "/ca/bc/kelowna/heat-pump/", "kelowna-solar": "/ca/bc/kelowna/",
    "vancouver-heat_pump": "/ca/bc/vancouver/heat-pump/", "victoria-heat_pump": "/ca/bc/victoria/",
    "is-tesla-powerwall-eligible-bc-hydro-rebate": "/blog/tesla-powerwall-bc-hydro-rebate-not-qualified-alternatives/",
    "bc-hydro-solar-rebate-2026": "/programs/bc-hydro-rebates/", "double-heat-pump-and-solar": "/programs/bc-hydro-rebates/",
    "ev-charger-rebate-bc-2026": "/ca/bc/ev-charger/", "heat-pump-winter-performance-cold-bc": "/heat-pump-cold-weather-ranking/",
    "hpcn-certified-installers-list-bc": "/programs/bc-hydro-rebates/",
}


def main():
    red = (ROOT / "_redirects").read_text(encoding="utf-8").splitlines()
    idx = (ROOT / "questions" / "index.html").read_text(encoding="utf-8")
    cfg_path = ROOT / "data" / "noindex-sections.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    have = {l.split()[0] for l in red if l.strip() and not l.startswith("#")}
    for slug, target in MAP.items():
        d = ROOT / "questions" / slug
        if d.exists():
            shutil.rmtree(d)
        idx = re.sub(r'\s*<a href="/questions/' + re.escape(slug) + r'/" class="list-card">.*?</a>', "", idx, flags=re.S)
        red = [re.sub(r"(\S+\s+)/questions/" + re.escape(slug) + r"/?(\s+\d+)", lambda m: m.group(1) + target + m.group(2), l) if re.search(r"\s/questions/" + re.escape(slug) + r"/?\s", l) else l for l in red]
        for f in ROOT.rglob("*.html"):  # every internal link to the removed page now goes to the target
            rel = f.relative_to(ROOT).as_posix()
            if rel.startswith(("node_modules", ".claude", "dist", "installers/profiles")):
                continue
            h = f.read_text(encoding="utf-8", errors="ignore")
            if f'href="/questions/{slug}/"' in h:
                f.write_text(h.replace(f'href="/questions/{slug}/"', f'href="{target}"'), encoding="utf-8")
        cfg["pages"] = [p for p in cfg["pages"] if p != f"questions/{slug}/"]
    idx = re.sub(r"<!-- ORPHAN-LINKS-START -->.*?<!-- ORPHAN-LINKS-END -->\n?", "", idx, flags=re.S)  # its two links were to removed pages; link_orphans.py no longer writes it
    (ROOT / "_redirects").write_text("\n".join(red) + "\n", encoding="utf-8")
    (ROOT / "questions" / "index.html").write_text(idx, encoding="utf-8")
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"merged {len(MAP)} question pages")


if __name__ == "__main__":
    main()
