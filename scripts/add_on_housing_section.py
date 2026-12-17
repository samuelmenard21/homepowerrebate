#!/usr/bin/env python3
"""Ontario city hubs: a "Barrie's homes" section built from that city's own 2021 Census counts (2026-12-17).

The 25 /ca/on/<city>/ hubs are legacy pages with no generator, and 110 of 128 text lines were identical after swapping the city
name (Barrie and Brampton scored 0.903 on the 90% duplicate rule). This adds one section per hub, from data/on-housing-census2021.json
(Statistics Canada table 98-10-0233-01, see pull_on_census.py): the city's own counts, where it ranks among the 25 Ontario cities we
cover, and, where a program document states it, what that means for the Home Renovation Savings rules. Nothing is invented:
every figure is a count or a rank from the Census file.

Wrapped in ON-HOUSING-START/END markers so a rerun replaces the block. Placed just before the "Renting or in a condo?" section, in the
page body (above the footer markers). Post-step, idempotent.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- ON-HOUSING-START -->", "<!-- ON-HOUSING-END -->"
CENSUS = json.loads((ROOT / "data" / "on-housing-census2021.json").read_text(encoding="utf-8"))
SRC = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810023301"


def stats(c):
    h = c["households"]
    st = c["struct"]
    pre81 = sum(c["period"][str(p)] for p in range(2, 7))
    new01 = sum(c["period"][str(p)] for p in range(10, 14))
    apts = st["apt5"] + st["apt<5"]
    return {
        "hh": h, "detached": c["single_detached"] / h, "renter": c["renter"] / h, "owner": c["owner"] / h,
        "pre81": pre81 / h, "pre81_n": pre81, "new01": new01 / h, "semi": st["semi"] / h, "row": st["row"] / h,
        "duplex": st["duplex"] / h, "apts": apts / h, "apts_n": apts, "repairs": c["major_repairs"] / h,
        "osfh_pre81": c["owner_sfh_pre1981"], "osfh_pre81_share": c["owner_sfh_pre1981"] / h,
    }


S = {k: stats(v) for k, v in CENSUS.items() if k in {p.parent.name for p in (ROOT / "ca" / "on").glob("*/index.html")}}
N = len(S)

# (stat key, wording when the city is near the top, wording when near the bottom, what it means for rebates)
ANGLES = [
    # (stat, wording near the top, wording near the bottom, rebate rule it connects to: only rules read in the program documents, facts on-21, on-22, on-24)
    ("detached", "detached houses make up {v} of homes", "only {v} of homes are detached houses", ""),
    ("semi", "semi-detached homes are {v} of households", "semi-detached homes are only {v} of households",
     "In the assessment stream, wall and basement insulation for a semi or an end row home pays 75% of the full maximum, and a middle row home 50% (fact on-22)."),
    ("row", "row and townhomes are {v} of households", "row and townhomes are only {v} of households",
     "In the assessment stream, wall and basement insulation for an end row home pays 75% of the full maximum, and a middle row home 50% (fact on-22)."),
    ("duplex", "duplexes are {v} of households", "duplexes are only {v} of households", ""),
    ("apts", "apartments and condos are {v} of households", "apartments and condos are only {v} of households",
     "Condos and apartments are excluded from the heat pump water heater rebate (fact on-24). The renting and condo section below covers the rest."),
    ("renter", "{v} of households rent", "only {v} of households rent", "The renting and condo section below covers what applies if you rent."),
    ("pre81", "{v} of homes were built before 1981", "only {v} of homes were built before 1981",
     "The insulation amounts scale with how little insulation you start with, so older homes can earn more (facts on-21 and on-22)."),
    ("new01", "{v} of homes were built in 2001 or later", "only {v} of homes were built in 2001 or later",
     "The attic tables stop at a starting R-35, so a newer attic above that earns nothing from insulation (fact on-22)."),
    ("repairs", "{v} of households report major repairs needed", "only {v} of households report major repairs needed", ""),
]


def pct(x):
    return f"{round(100 * x)}%"


def ordinal_rank(key, slug, high):
    order = sorted(S, key=lambda s: S[s][key], reverse=high)
    return order.index(slug) + 1


def pick(slug):
    """The two angles where this city is most unusual among the cities we cover (rank 1 to 3 from either end)."""
    cand = []
    for key, up, down, meaning in ANGLES:
        top, bot = ordinal_rank(key, slug, True), ordinal_rank(key, slug, False)
        if top <= 3:
            cand.append((top, key, up, meaning, True, top))
        elif bot <= 3:
            cand.append((bot, key, down, meaning, False, bot))
    cand.sort(key=lambda x: x[0])
    return cand[:2]


def block(slug, name):
    s = S[slug]
    ang = pick(slug)
    items = []
    for _, key, text, meaning, high, rk in ang:
        who = "the highest share" if rk == 1 and high else "the lowest share" if rk == 1 else f"{'one of the three highest' if high else 'one of the three lowest'} shares"
        items.append(f"<li><strong>{text.format(v=pct(s[key]))[0].upper()}{text.format(v=pct(s[key]))[1:]}</strong>, {who} of the {N} Ontario cities we cover.{(" " + meaning) if meaning else ""}</li>")
    if not items:
        items.append(f"<li>{name} sits close to the middle of the {N} Ontario cities we cover on housing type and age, so the general Ontario rules on this page are the ones to read first.</li>")
    return f'''{START}
<section class="section" id="local-homes">
  <div class="wrap">
    <div class="eyebrow">{name}'s homes</div>
    <h2>What the Census says about homes in {name}</h2>
    <p>The 2021 Census counted <strong>{s["hh"]:,.0f}</strong> households in {name}. <strong>{pct(s["detached"])}</strong> live in detached houses, <strong>{pct(s["semi"] + s["row"])}</strong> in semis, rows and townhomes, <strong>{pct(s["apts"])}</strong> in apartments and condos, and <strong>{pct(s["renter"])}</strong> rent. <strong>{pct(s["pre81"])}</strong> of homes ({s["pre81_n"]:,.0f}) were built before 1981, and <strong>{pct(s["new01"])}</strong> in 2001 or later. There are {s["osfh_pre81"]:,.0f} owner-occupied detached houses from before 1981, the homes where the insulation measures have the most to give.</p>
    <p>Where {name} stands out:</p>
    <ul>{"".join(items)}</ul>
    <p class="source-line">Source: <a href="{SRC}" rel="noopener">Statistics Canada, 2021 Census, table 98-10-0233-01</a>.</p>
  </div>
</section>
{END}
'''


def main():
    done = 0
    for slug in sorted(S):
        f = ROOT / "ca" / "on" / slug / "index.html"
        h = f.read_text(encoding="utf-8")
        h = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", h, flags=re.S)
        m = re.search(r'<div class="eyebrow">Renting or in a condo\?</div>', h)
        if not m:
            print("no anchor:", slug)
            continue
        i = h.rfind("<section", 0, m.start())
        name = re.search(r"<h1[^>]*>(?:Home Energy Rebates in )?([^<]*?)(?: Home Energy Rebates| Rebates)?[^<]*</h1>", h)
        city = CENSUS[slug].get("name") or slug.replace("-", " ").title()
        label = re.search(r'Renting or living in a condo in ([^?]+)\?', h)
        label = label.group(1).strip() if label else slug.replace("-", " ").title()
        h = h[:i] + block(slug, label) + h[i:]
        f.write_text(h, encoding="utf-8")
        done += 1
    print(f"{done} Ontario hubs updated")


if __name__ == "__main__":
    main()
