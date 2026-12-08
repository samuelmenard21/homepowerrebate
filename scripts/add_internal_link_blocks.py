#!/usr/bin/env python3
"""
add_internal_link_blocks.py — idempotent injection of server-rendered internal
link blocks so no page in these groups is an orphan (fewer than 4 body inbound
links). Added after the 2026-10-27 internal-link audit (reports/internal-links-2026-10-27.md).

Blocks (each carries data-auto-links="..." so a rerun replaces it, never duplicates):
  1. Blog city series (free-heat-pump-bc-income-qualified-*, window-doors-replacement-
     rebates-bc-guide-*, energy-saving-ideas-bc-home-*): "same guide in other BC cities"
     plus "more guides for this city" (the same city's posts in the other series and the
     city heat pump rebate guide).
  2. Blog regional families (water-heater-buying-guide-*, heat-pump-or-solar-*,
     energy-saving-ideas-*-home): "same guide for other regions".
  3. powerscore/compare/*: "more comparisons" (pairs that share a city).
  4. powerscore/leaderboard/: "compare two cities" list of every comparison page.

The generators (build_powerscore_compare.py, build_powerscore_leaderboard.py,
build_bc_blog_city_guides.py, ...) overwrite these pages. RERUN THIS SCRIPT after
any of them, same as add_hero_stat_strip.py.

Usage:
  python3 scripts/add_internal_link_blocks.py          # apply
  python3 scripts/add_internal_link_blocks.py --check  # report what would change
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOG = ROOT / "blog"
COMPARE = ROOT / "powerscore" / "compare"
LEADERBOARD = ROOT / "powerscore" / "leaderboard" / "index.html"
CHECK = "--check" in sys.argv

BC_SERIES = [
    ("free-heat-pump-bc-income-qualified", "Free heat pump in {c}"),
    ("window-doors-replacement-rebates-bc-guide", "Window and door rebates in {c}"),
    ("energy-saving-ideas-bc-home", "Energy saving ideas in {c}"),
]
CITY_GUIDE = ("heat-pump-rebate-guide-{s}-2026", "Heat pump rebate guide for {c}")

REGION_NAMES = {
    "ab": "Alberta", "bc": "British Columbia", "ca": "California", "ma": "Massachusetts",
    "ns": "Nova Scotia", "ny": "New York", "bay-area": "the California Bay Area",
    "inland-empire": "the Inland Empire", "california": "California",
    "massachusetts": "Massachusetts", "new-york": "New York", "ontario": "Ontario",
    "san-diego": "San Diego", "ontario": "Ontario",
}
REGIONAL_FAMILIES = [
    # (dir prefix, dir suffix, anchor template, heading)
    ("water-heater-buying-guide-", "", "Water heater buying guide: {r}", "Water heater buying guide for other regions"),
    ("heat-pump-or-solar-", "", "Heat pump or solar in {r}", "Heat pump or solar in other regions"),
    ("energy-saving-ideas-", "-home", "Energy saving ideas in {r}", "Energy saving ideas for other regions"),
]


def title_city(slug):
    return " ".join(w.capitalize() for w in slug.split("-"))


def inject_before_content_end(html, block, marker):
    """Insert block before the closing </div> that precedes the last </article>.
    Removes any earlier block carrying the same data-auto-links marker first."""
    html = re.sub(r'\s*<div class="related" data-auto-links="%s">.*?</div>' % re.escape(marker), "", html, flags=re.S)
    i = html.rfind("</article>")
    if i < 0:
        return None
    j = html.rfind("</div>", 0, i)
    if j < 0:
        return None
    return html[:j] + block + "\n  " + html[j:]


def related_div(marker, heading, links):
    inner = "".join(f'<a href="{u}">{t}</a>' for u, t in links)
    return f'<div class="related" data-auto-links="{marker}"><h3 style="font-size:14px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin:0 0 16px">{heading}</h3>{inner}</div>'


def write(path, new, old):
    if new is None or new == old:
        return False
    if not CHECK:
        path.write_text(new, encoding="utf-8")
    return True


def blog_blocks():
    changed = 0
    dirs = {d.name for d in BLOG.iterdir() if (d / "index.html").is_file()}
    # 1. BC city series
    cities = {}
    for pre, _ in BC_SERIES:
        for d in dirs:
            if d.startswith(pre + "-"):
                cities.setdefault(pre, set()).add(d[len(pre) + 1:])
    common = set.intersection(*(cities[p] for p, _ in BC_SERIES)) if cities else set()
    for pre, label in BC_SERIES:
        for c in sorted(cities.get(pre, ())):
            path = BLOG / f"{pre}-{c}" / "index.html"
            html = path.read_text(encoding="utf-8")
            sib = [(f"/blog/{pre}-{o}/", label.format(c=title_city(o))) for o in sorted(cities[pre]) if o != c]
            new = inject_before_content_end(
                html, "\n" + related_div("city-siblings", "The same guide for other BC cities", sib), "city-siblings")
            if c in common:
                more = [(f"/blog/{p}-{c}/", l.format(c=title_city(c))) for p, l in BC_SERIES if p != pre]
                gp = CITY_GUIDE[0].format(s=c)
                if gp in dirs:
                    more.append((f"/blog/{gp}/", CITY_GUIDE[1].format(c=title_city(c))))
                new = inject_before_content_end(new, "\n" + related_div("city-guides", f"More guides for {title_city(c)}", more), "city-guides")
            changed += write(path, new, html)
    # 2. regional families
    for pre, suf, tmpl, heading in REGIONAL_FAMILIES:
        members = {}
        for d in dirs:
            if d.startswith(pre) and d.endswith(suf):
                key = d[len(pre):len(d) - len(suf)] if suf else d[len(pre):]
                if key in REGION_NAMES:
                    members[key] = d
        if len(members) < 3:
            continue
        for key, d in sorted(members.items()):
            path = BLOG / d / "index.html"
            html = path.read_text(encoding="utf-8")
            sib = [(f"/blog/{od}/", tmpl.format(r=REGION_NAMES[ok])) for ok, od in sorted(members.items()) if ok != key]
            new = inject_before_content_end(html, "\n" + related_div("region-siblings", heading, sib), "region-siblings")
            changed += write(path, new, html)
    return changed


def compare_label(slug):
    h = (COMPARE / slug / "index.html").read_text(encoding="utf-8")
    m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
    t = re.sub(r"<[^>]+>", "", m.group(1)) if m else slug
    return t.split(":")[0].strip()


def powerscore_blocks():
    changed = 0
    slugs = sorted(d.name for d in COMPARE.iterdir() if (d / "index.html").is_file())
    labels = {s: compare_label(s) for s in slugs}
    # each pair's two city slugs: split on the "-vs-" that yields known neighbours
    def parts(s):
        return s.split("-vs-")
    by_city = {}
    for s in slugs:
        for p in parts(s):
            by_city.setdefault(p, []).append(s)
    for s in slugs:
        sib = []
        for p in parts(s):
            for o in by_city[p]:
                if o != s and o not in sib:
                    sib.append(o)
        # pad pages with few siblings from the same first city's neighbours' pairs
        if len(sib) < 3:
            for o in slugs:
                if o != s and o not in sib and len(sib) < 3:
                    sib.append(o)
        sib = sib[:10]
        lis = "".join(f'<li><a href="/powerscore/compare/{o}/">{labels[o]}</a></li>' for o in sib)
        block = ('\n    <section data-auto-links="compare-siblings"><h2>More city comparisons</h2>'
                 f'<ul>{lis}</ul></section>\n')
        path = COMPARE / s / "index.html"
        html = path.read_text(encoding="utf-8")
        html = re.sub(r'    <section data-auto-links="compare-siblings">.*?</section>\n    (?=<a class="back-link")', "", html, flags=re.S)
        k = html.find('<a class="back-link"')
        if k < 0:
            continue
        changed += write(path, html[:k] + block.lstrip("\n") + "    " + html[k:], path.read_text(encoding="utf-8"))
    # leaderboard
    html = LEADERBOARD.read_text(encoding="utf-8")
    html = re.sub(r'<section data-auto-links="compare-all">.*?</section>\n?', "", html, flags=re.S)
    lis = "".join(f'<li><a href="/powerscore/compare/{s}/">{labels[s]}</a></li>' for s in slugs)
    block = (f'<section data-auto-links="compare-all"><h2 id="compare">Compare two cities side by side</h2>'
             f'<p>Each page lines up two cities upgrade by upgrade. Pick a pair below.</p>'
             f'<ul style="columns:2;column-gap:32px;padding-left:20px">{lis}</ul></section>\n')
    k = html.find('<h2 id="faq">')
    if k >= 0:
        changed += write(LEADERBOARD, html[:k] + block + html[k:], LEADERBOARD.read_text(encoding="utf-8"))
    # hub (/powerscore/): all comparisons beyond the ten featured chips
    hp = ROOT / "powerscore" / "index.html"
    html = hp.read_text(encoding="utf-8")
    html = re.sub(r'<details data-auto-links="compare-all"[^>]*>.*?</details>', "", html, flags=re.S)
    m = re.search(r'<div class="ps-chips"><a href="/powerscore/compare/.*?</div>', html, re.S)
    if m:
        feat = set(re.findall(r'/powerscore/compare/([^/]+)/', m.group(0)))
        rest = "".join(f'<a href="/powerscore/compare/{s}/">{labels[s]}</a>' for s in slugs if s not in feat)
        det = (f'<details data-auto-links="compare-all" style="margin-top:14px"><summary style="cursor:pointer;font-weight:600">'
               f'All {len(slugs)} city comparisons</summary><div class="ps-chips">{rest}</div></details>')
        changed += write(hp, html[:m.end()] + det + html[m.end():], hp.read_text(encoding="utf-8"))
    return changed


if __name__ == "__main__":
    b = blog_blocks()
    p = powerscore_blocks()
    print(("would change" if CHECK else "changed"), b, "blog pages,", p, "powerscore pages")
