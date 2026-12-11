#!/usr/bin/env python3
"""Calculator boxes on every city page and every /learn/ page (added 2026-12-07). A post-step.

Markers: CITY-CALC-LINK-START/END (city hubs and city category pages) and LEARN-CALC-LINK-START/END (/learn/ pages). Both end in -LINK, so the sitemap
lastmod hash ignores them (generate_sitemap.py). Every run removes the old block first, so it never doubles.

City pages: the city is any folder listed under a region's `cities` in data/regions.json (so state topic pages such as /ca/bc/ev-charger/ are not cities).
  - the region's rebate calculator, opened on this city (and on the page's upgrade when the calculator has it): /calculator/<code>/?city=&plan=
  - hubs and category pages that have no running-cost box: the heat pump vs gas cost tool for the country or province
  - a link to /calculator/, the page that lists every calculator
  City heat pump pages that already carry the running-cost box (CITY-COST-BOX, add_city_cost_box.py) are skipped: the box links the calculator itself.
/learn/ pages: the calculators for that topic, and /calculator/.
Which calculators exist comes from calculator/data/<code>.json; the cost tools come from data/hp-vs-gas/ca-rates.json. Never hand-edit the block."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402

e = html.escape
CITY_MARK, LEARN_MARK = "CITY-CALC-LINK", "LEARN-CALC-LINK"
# folder name -> calculator upgrade id and the words used in the link
PLAN = {"heat-pump": ("heat-pump", "heat pump"), "solar": ("solar", "solar"), "battery": ("battery", "battery"),
        "water-heater": ("water-heater", "water heater"), "insulation": ("insulation", "insulation"),
        "windows-doors": ("insulation", "windows and doors"), "windows": ("insulation", "windows"),
        "ev-charger": ("ev", "EV charger"), "smart-thermostats": ("thermostat", "smart thermostat"),
        "appliances": (None, "appliance"), "hrv": (None, "ventilation")}
LEARN = {"heat-pumps": ("heat-pump", "heat pump"), "solar": ("solar", "solar"), "batteries": ("battery", "battery"),
         "insulation": ("insulation", "insulation"), "windows": ("insulation", "windows"), "water-heating": ("water-heater", "water heater"),
         "ev-chargers": ("ev", "EV charger"), "smart-thermostats": ("thermostat", "smart thermostat"), "appliances": (None, "appliance")}
COST_STATE = "/heat-pump-vs-gas-cost-by-state/"
COST_PROV = "/ca/heat-pump-vs-gas-cost-by-province/"
BILL = "/heat-pump-electric-bill-increase/"
OIL = "/heat-pump-vs-oil-propane-cost/"
BB = "/heat-pump-vs-electric-baseboard-cost/"
COST_PROV_CODES = {p["rep"].split("/")[0] for p in json.loads((ROOT / "data/hp-vs-gas/ca-rates.json").read_text())["provinces"]}


def calc_upgrades():
    out = {}
    for f in (ROOT / "calculator/data").glob("*.json"):
        out[f.stem] = {u["id"] for u in json.loads(f.read_text()).get("upgrades", [])}
    return out


def card(heading, intro, links):
    items = "".join(f'<li><a href="{h}">{e(t)}</a></li>' for h, t in links)
    return (f'<section class="cb calc-links" aria-labelledby="cl-h"><div class="cb-top"><span class="cb-tag">Calculators</span><h2 id="cl-h">{e(heading)}</h2></div>'
            f'<p>{e(intro)}</p><ul>{items}</ul></section>')


def place(s, blk, mark):
    a, b = f"<!-- {mark}-START -->", f"<!-- {mark}-END -->"
    pat = re.compile(re.escape(a) + ".*?" + re.escape(b), re.S)
    if pat.search(s):  # a box already on the page is replaced where it sits (re-inserting it at the anchor moved it past boxes placed beside it)
        first = pat.search(s)
        return s[:first.start()] + a + blk + b + pat.sub("", s[first.end():])
    m = re.search(r"<!-- LEARN-QUIZ-START -->", s) or re.search(r"<article\b", s)
    i = m.start() if m else content_insert_point(s)
    return s[:i] + a + blk + b + "\n" + s[i:]


def strip(s, mark):
    return re.sub(r"\n?<!-- " + mark + r"-START -->.*?<!-- " + mark + r"-END -->", "", s, flags=re.S)


def city_jobs():
    ups = calc_upgrades()
    regs = json.loads((ROOT / "data/regions.json").read_text())["regions"]
    for r in regs:
        code, country = r["code"], r["country"]
        for href, name in r["cities"]:
            d = ROOT / href.strip("/")
            if not d.is_dir():
                continue
            slug = d.name
            pages = [(d / "index.html", None)] + [(p / "index.html", p.name) for p in sorted(d.iterdir()) if (p / "index.html").exists() and p.name in PLAN]
            for f, cat in pages:
                if f.exists():
                    yield f, code, country, slug, name, cat, ups.get(code), href


def city_block(code, country, slug, name, cat, have, href):
    links = []
    if have is not None:
        q = [f"city={slug}"]
        plan, word = PLAN.get(cat, (None, ""))
        if plan and plan in have:
            q.append(f"plan={plan}")
        label = f"Estimate my {word} rebate in {name}" if cat and word else f"Estimate my rebates in {name}"
        links.append((f"/calculator/{code}/?" + "&amp;".join(q + ["src=city"]), label))
    if cat in (None, "heat-pump"):
        if country == "us":
            links.append((COST_STATE, f"Heat pump or gas: what does heating cost in {name}?"))
        elif code in COST_PROV_CODES:
            links.append((COST_PROV, f"Heat pump or gas: what does heating cost in {name}?"))
        links.append((BILL, "How much will a heat pump add to your electric bill?"))
        if country == "us":
            links.append((OIL, "Heating with oil or propane? Compare the yearly cost"))
            links.append((BB, "Heating with baseboards? See what a heat pump saves"))
    if cat == "solar":
        links.append(("/solar-quote-checker/", "Is your solar quote fair? Check the price"))
    if (ROOT / "stacking-calculator" / href.strip("/") / "index.html").exists() and cat in (None, "battery", "solar", "insulation", "water-heater", "windows-doors", "windows"):
        links.append((f"/stacking-calculator/{href.strip('/')}/", f"Which {name} rebates can I combine?"))
    if cat is None and (ROOT / "rebate-sheet" / code / slug / "index.html").exists():
        links.append((f"/rebate-sheet/{code}/{slug}/", f"Print a one-page rebate sheet for {name}"))
    links.append(("/calculator/", "See all our calculators"))
    if cat:
        heading, intro = f"Run the numbers for {name}", f"Answer a few questions and see which {PLAN[cat][1]} rebates fit your home, with the official source for each."
    else:
        heading, intro = f"Calculators for {name}", f"See which rebates your home can claim in {name}, and what heating costs with a heat pump or with gas."
    return card(heading, intro, links)


def region_jobs():
    ups = calc_upgrades()
    for r in json.loads((ROOT / "data/regions.json").read_text())["regions"]:
        d = ROOT / r["path"]
        yield d / "index.html", r, None, ups.get(r["code"])
        for sub in sorted(d.iterdir()) if d.is_dir() else []:
            if sub.name in PLAN and (sub / "index.html").exists():
                yield sub / "index.html", r, sub.name, ups.get(r["code"])


def region_block(r, cat, have):
    code, country, name = r["code"], r["country"], r["name"]
    links = []
    if have is not None:
        q = []
        plan, word = PLAN.get(cat, (None, ""))
        if plan and plan in have:
            q.append(f"plan={plan}")
        label = f"Estimate my {word} rebate in {name}" if cat else f"Estimate my rebates in {name}"
        links.append((f"/calculator/{code}/?" + "&amp;".join(q + ["src=region"]) if q else f"/calculator/{code}/?src=region", label))
    if cat in (None, "heat-pump"):
        if country == "us":
            links.append((COST_STATE, f"Heat pump or gas: what does heating cost in {name}?"))
        elif code in COST_PROV_CODES:
            links.append((COST_PROV, f"Heat pump or gas: what does heating cost in {name}?"))
        links.append((BILL, "How much will a heat pump add to your electric bill?"))
        if country == "us":
            links.append((OIL, "Heating with oil or propane? Compare the yearly cost"))
            links.append((BB, "Heating with baseboards? See what a heat pump saves"))
    if cat == "solar":
        links.append(("/solar-quote-checker/", "Is your solar quote fair? Check the price"))
    if cat is None:
        links.append(("/stacking-calculator/", "Which rebates can I combine?"))
    links.append(("/calculator/", "See all our calculators"))
    heading = f"Calculators for {name}" if not cat else f"Run the numbers in {name}"
    intro = (f"See which rebates your home can claim in {name}, with the official source for each." if not cat
             else f"Answer a few questions and see which {PLAN[cat][1]} rebates fit your home in {name}.")
    return card(heading, intro, links)


def main():
    changed = n = 0
    for f, r, cat, have in region_jobs():
        if not f.exists():
            continue
        s = f.read_text(encoding="utf-8")
        n += 1
        new = place(s, region_block(r, cat, have), CITY_MARK)
        if new != s:
            f.write_text(new, encoding="utf-8")
            changed += 1
    for f, code, country, slug, name, cat, have, href in city_jobs():
        s = f.read_text(encoding="utf-8")
        n += 1
        if "<!-- CITY-COST-BOX-START -->" in s:
            new = strip(s, CITY_MARK)
        else:
            new = place(s, city_block(code, country, slug, name, cat, have, href), CITY_MARK)
        if new != s:
            f.write_text(new, encoding="utf-8")
            changed += 1
    for slug, (plan, word) in LEARN.items():
        f = ROOT / "learn" / slug / "index.html"
        if not f.exists():
            continue
        links = [("/calculator/", f"Estimate my {word} rebate: pick your province or state")]
        if slug in ("solar", "batteries"):
            links.append(("/solar-quote-checker/", "Is your solar quote fair? Check the price"))
        links.append(("/stacking-calculator/", "Which rebates can I combine in my city?"))
        if slug == "heat-pumps":
            links += [(COST_STATE, "Heat pump or gas: yearly heating cost in every U.S. state"),
                      (COST_PROV, "Heat pump or gas: yearly heating cost by Canadian province"),
                      (BILL, "How much will a heat pump raise your electric bill?"),
                      (OIL, "Heat pump vs heating oil and propane, by state")]
        links.append(("/get-quotes/", "See my rebates and top-rated installers near me"))
        blk = card("Try the calculators", f"Work out what a {word} could save you and which rebates are open where you live.", links)
        s = f.read_text(encoding="utf-8")
        new = place(s, blk, LEARN_MARK)
        if new != s:
            f.write_text(new, encoding="utf-8")
            changed += 1
        n += 1
    print(f"Calculator links: {changed} of {n} pages updated")


if __name__ == "__main__":
    main()
