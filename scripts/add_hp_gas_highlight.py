#!/usr/bin/env python3
"""Highlight the heat pump vs gas cost pages on the core pages (added 2026-12-07).

A marker-wrapped callout (HPGAS-LINK-START/END, so the sitemap hash ignores it and re-runs replace it) sits right after the hero
(`header.hero`) where a page has one, otherwise above the shared footer. Canadian pages link the province page, U.S. pages the state page.
The text states no result, so it cannot go stale when a rate changes. Run with the post-steps.
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402

CA = "/ca/heat-pump-vs-gas-cost-by-province/"
US = "/heat-pump-vs-gas-cost-by-state/"
MARK = "HPGAS-LINK"
BOX = ('<section style="max-width:880px;margin:20px auto;padding:0 20px;"><div style="border:1px solid #d9cdb8;border-left:6px solid #d4751c;'
       'background:#fff;border-radius:8px;padding:14px 18px;"><b>{head}</b> {text} <a href="{href}">{anchor}</a></div></section>')
TEXT_CA = ("See the yearly cost of heating with a heat pump and with a gas furnace in BC, Saskatchewan, Manitoba, Ontario and Quebec, "
           "from 2026 utility rates and each province&rsquo;s winter weather, then test your own home.")
TEXT_US = ("See the yearly cost of heating with a heat pump and with a gas furnace in all 50 states and DC, "
           "from 2026 EIA rates and each state&rsquo;s winter weather, then test your own home.")

# page -> (target, anchor). Canadian pages get the province page, U.S. pages the state page.
PAGES = {"/": None}
PAGES.update({p: (CA, a) for p, a in [
    ("/ca/", "Heat pump vs gas cost by province"), ("/ca/bc/", "Compare running costs in BC"), ("/ca/on/", "Compare running costs in Ontario"),
    ("/ca/mb/", "Compare running costs in Manitoba"), ("/ca/sk/", "Compare running costs in Saskatchewan"), ("/ca/qc/", "Compare running costs in Quebec"),
    ("/programs/national-heat-pump-rebate/", "Running cost by province"),
]})
PAGES.update({p: (US, a) for p, a in [
    ("/us/", "Heat pump vs gas cost by state"), ("/us/ma/", "Compare running costs in Massachusetts"), ("/us/ny/", "Compare running costs in New York"),
    ("/us/pa/", "Compare running costs in Pennsylvania"), ("/us/co/", "Compare running costs in Colorado"), ("/us/vt/", "Compare running costs in Vermont"),
    ("/us/ca/", "Compare running costs in California"),
]})
PAGES.update({p: (US, a) for p, a in [("/installers/heat-pump/", "Heat pump vs gas cost in every state"), ("/guides/heat-pump-buyers-guide/", "Heat pump vs gas cost by state")]})
del PAGES["/"]  # the homepage is built by build_home.py (never hand-edited)


def main():
    changed = 0
    for page, (href, anchor) in PAGES.items():
        f = ROOT / page.strip("/") / "index.html"
        if not f.exists() or not (ROOT / href.strip("/") / "index.html").exists():
            print("skip", page)
            continue
        s = f.read_text(encoding="utf-8")
        if "<!-- HUB-STATS-START -->" in s:  # region hubs: the calculators box links it; the banner overlapped the stats strip (2026-12-07)
            new = re.sub(r"\n?<!-- HPGAS-LINK-START -->.*?<!-- HPGAS-LINK-END -->", "", s, flags=re.S)
            if new != s:
                f.write_text(new, encoding="utf-8")
                changed += 1
            continue
        text = TEXT_CA if href == CA else TEXT_US
        block = f"<!-- {MARK}-START -->{BOX.format(head='New: does a heat pump cost less to run than gas?', text=text, href=href, anchor=html.escape(anchor))}<!-- {MARK}-END -->"
        a, b = f"<!-- {MARK}-START -->", f"<!-- {MARK}-END -->"
        if a in s:
            new = s[:s.index(a)] + block + s[s.index(b) + len(b):]
        else:
            m = re.search(r'<header class="hero.*?</header>', s, re.S)
            i = m.end() if m else content_insert_point(s)
            new = s[:i] + block + s[i:]
        if new != s:
            f.write_text(new, encoding="utf-8")
            changed += 1
    print(f"{changed} pages updated")


if __name__ == "__main__":
    main()
