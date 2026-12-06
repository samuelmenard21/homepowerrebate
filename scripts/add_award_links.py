#!/usr/bin/env python3
"""Internal links to the 2026 awards (2026-11-04). A post-step; idempotent; does nothing until data/awards/2026.json has "live": true.
For every city with winners it puts an AWARD-LINK box on the city's installer ranking pages (all categories that exist for the city) and on the
city hub, linking to that city's winners row (/installers/awards/2026/<category>/#<city>). Also a footer-independent "winners" link on the homepage
is handled by build_home.py at launch. Usage: python3 scripts/add_award_links.py [--preview] [--remove]"""
import argparse, json, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402

S, E_ = "<!-- AWARD-LINK-START -->", "<!-- AWARD-LINK-END -->"
RE = re.compile(re.escape(S) + r".*?" + re.escape(E_) + r"\n?", re.S)
LABEL = {"heat-pump": "heat pump", "battery": "home battery", "solar": "solar"}


def box(city, year, cats, names=None):
    """The big dark band: one shield per category the city has winners in, the winners for the page's own category when known."""
    shields = "".join(f'<a href="/installers/awards/{year}/{c}/#{slug}"><img src="/assets/awards/shield-{c}-{year}.svg" width="118" height="122" alt="Award Winner {year}: {LABEL[c]} installers in {city}"></a>' for c, slug in cats)
    links = " &middot; ".join(f'<a href="/installers/awards/{year}/{c}/#{slug}">{LABEL[c]}</a>' for c, slug in cats)
    who = f'<p class="aw-band-p"><b>The winners:</b> {names}.</p>' if names else ""
    return (f'{S}<aside class="aw-band" aria-label="{year} award winners in {city}"><div class="aw-band-shields">{shields}</div><div>'
            f'<span class="aw-band-k">{year} Best Installers</span><b class="aw-band-t">Meet the {year} winners in {city}</b>{who}'
            f'<p class="aw-band-p">See the winners: {links}.</p><a class="aw-band-go" href="/installers/awards/{year}/">See every winning city</a></div></aside>{E_}\n')


FLAG_RE = re.compile(r'<span class="aw-flag">.*?</span>', re.S)
BODY_ANCHOR = '<section class="body"><div class="wrap">\n'


def flag_rows(s, winners, sv, year):
    """Mark the winners' rows on a ranking page: class aw-win on the <li> and a small 'Award winner' pill after the name. Idempotent."""
    s = FLAG_RE.sub("", s)
    s = re.sub(r'(<li class="rank[^"]*?)(?: aw-win)+(?=[ "])', r'\1', s)
    done = set()
    for w in winners:
        prof = w["profile"]
        if not prof or prof in done:
            continue
        done.add(prof)
        m = re.search(r'<li class="rank([^"]*)"([^>]*)>(?:(?!</li>).)*?<div class="nm"><a href="' + re.escape(prof) + r'">[^<]*</a>', s, re.S)
        if not m:
            continue
        li_start = s.rfind("<li class=\"rank", 0, m.end())
        head_end = s.index(">", li_start)
        li = s[li_start:head_end]
        li2 = li.replace('class="rank', 'class="rank aw-win', 1)
        pill = f'<span class="aw-flag"><img src="/assets/awards/shield-{sv}-{year}.svg" width="22" height="23" alt="">{year} Award Winner</span>'
        name_end = m.end()
        s = s[:li_start] + li2 + s[head_end:name_end] + pill + s[name_end:]
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    d = json.loads((ROOT / "data/awards/2026.json").read_text(encoding="utf-8"))
    year = d["year"]
    pages = [p for p in ROOT.glob("installers/*/*/*/index.html")] + [p for p in ROOT.glob("ca/*/*/index.html")] + [p for p in ROOT.glob("us/*/*/index.html")]
    if a.remove:
        n = 0
        for f in pages:
            s = f.read_text(encoding="utf-8")
            t = RE.sub("", s)
            if t != s:
                f.write_text(t, encoding="utf-8"); n += 1
        print(n, "award link boxes removed"); return
    if not d.get("live") and not a.preview:
        print("awards are not live: nothing to do"); return
    regions = {r["code"]: r["path"] for r in json.loads((ROOT / "data/regions.json").read_text(encoding="utf-8"))["regions"]}
    cities = defaultdict(lambda: {"cats": [], "name": ""})
    for sv, lst in d["winners"].items():
        for c in lst:
            k = (c["region"], c["slug"]); cities[k]["name"] = c["city"]; cities[k]["cats"].append((sv, c["slug"]))
    n = 0
    win_by = {}
    for sv, lst in d["winners"].items():
        for c in lst:
            win_by[(c["region"], c["slug"], sv)] = c["winners"]
    for (reg, slug), v in cities.items():
        cats = sorted(v["cats"])
        for cat in ("heat-pump", "battery", "solar", "insulation", "energy-advisor"):
            f = ROOT / "installers" / reg / slug / cat / "index.html"
            if not f.exists():
                continue
            s = f.read_text(encoding="utf-8")
            ws = win_by.get((reg, slug, cat))
            names = ", ".join(f'<a href="{w["profile"]}">{w["name"]}</a>' if w["profile"] else w["name"] for w in ws) if ws else None
            b = box(v["name"], year, cats, names)
            s = RE.sub("", s)
            if BODY_ANCHOR in s:
                new = s.replace(BODY_ANCHOR, BODY_ANCHOR + b, 1)
            else:
                i = content_insert_point(s)
                if i < 0:
                    continue
                new = s[:i] + b + s[i:]
            if ws:
                new = flag_rows(new, ws, cat, year)
            if new != f.read_text(encoding="utf-8"):
                f.write_text(new, encoding="utf-8"); n += 1
        if reg in regions:
            f = ROOT / regions[reg] / slug / "index.html"
            if f.exists():
                s = f.read_text(encoding="utf-8")
                b = box(v["name"], year, cats)
                if S in s:
                    new = RE.sub(lambda m: b, s, count=1)
                else:
                    i = content_insert_point(s)
                    new = s[:i] + b + s[i:] if i >= 0 else s
                if new != s:
                    f.write_text(new, encoding="utf-8"); n += 1
    print(n, "pages updated")


if __name__ == "__main__":
    main()
