#!/usr/bin/env python3
"""Winter check box on city hubs and cold-sensitive category pages (added 2026-12-08). A post-step; marker CITY-COLD-BOX-START/END.

Puts the city's own cold-weather numbers (99% design temperature, hours below 5 F and -15 F, heating degree-days, seasonal COP of a heat pump in our model, rank among the
cities on /heat-pump-cold-weather-ranking/, and three cities with a similar winter) on each city hub and on its heat pump, insulation, windows, water heater and smart
thermostat pages, with a sentence written for the category. Numbers come from data/hp-vs-gas/cold-ranks.json (written by build_hp_cold.py), so nothing is typed by hand.
City heat pump pages that carry the running-cost box get the same facts inside that box instead (add_city_cost_box.py). Never hand-edit the block."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402

MARK = "CITY-COLD-BOX"
COLD = json.loads((ROOT / "data/hp-vs-gas/cold-ranks.json").read_text())
RANKING = "/heat-pump-cold-weather-ranking/"
CATS = ("heat-pump", "insulation", "windows", "water-heater", "smart-thermostats")
e = html.escape


def names():
    out = {}
    for r in json.loads((ROOT / "data/regions.json").read_text())["regions"]:
        for href, nm in r["cities"]:
            out[(r["code"], href.strip("/").split("/")[-1])] = (nm, r["country"], r["name"])
    return out


def temp(f, ca):
    return f"{round((f - 32) * 5 / 9)}°C" if ca else f"{round(f)}°F"


def lead(cat, name, c, ca):
    deg_days = round(c["hdh"] / 24 * (5 / 9 if ca else 1))
    unit = "°C" if ca else "°F"
    base = "15.5°C" if ca else "60°F"
    if cat == "insulation" or cat == "windows":
        what = "insulation" if cat == "insulation" else "windows and doors"
        return (f"{name} has about {deg_days:,} heating degree-days a year (counted from {base}). The more of those a home has, the more heat it loses through the walls, roof and "
                f"{'attic' if cat == 'insulation' else 'glass'}, so better {what} matter more here than in a milder city.")
    if cat == "water-heater":
        return (f"A heat pump water heater works best when the air around it is warm, and a cold winter lowers the house's heating bill more than the water heater's. "
                f"In {name} the design temperature is {temp(c['design'], ca)}, so the heating system is the bigger winter load.")
    if cat == "smart-thermostats":
        return (f"A smart thermostat saves the most when the heating runs a lot. {name} has about {deg_days:,} heating degree-days a year, "
                f"so scheduling matters here more than in a city with a short heating season.")
    return (f"This is how hard winter is on a heat pump in {name}, from five years of hourly weather. "
            f"On the coldest night of a typical winter it is {temp(c['design'], ca)} or colder.")


def block(cat, name, key, ca):
    c = COLD[key]
    r = f"#{c['rank']} of {c['total']}"
    tiers = {"easy": "Almost never below the cold limit for our heat pump model", "ok": "A few very cold nights a year", "hard": "Plan a backup heat source"}
    sim = ", ".join(f'<a href="{s["href"]}">{e(s["name"])}</a>' for s in c["similar"])
    cold_hrs = f"{c['hres']:,} hours below -15°F ({temp(-15, ca)})" if c["hres"] else f"no hours below -15°F ({temp(-15, ca)})"
    return f"""<!-- {MARK}-START --><section class="cb cold-box" aria-labelledby="cold-h"><div class="cb-top"><span class="cb-tag">Winter check</span><h2 id="cold-h">How cold is winter in {e(name)}?</h2></div>
<p>{e(lead(cat, name, c, ca))}</p>
<div class="cb-tiles"><div><span>Coldest-night temperature</span><strong>{temp(c['design'], ca)}</strong></div><div><span>Hours a year below 5°F ({temp(5, ca)})</span><strong>{c['h5']:,}</strong></div><div><span>Seasonal COP, typical heat pump</span><strong>{c['cop']:.1f}</strong></div></div>
<p class="cb-note">In a typical year {e(name)} has {cold_hrs}. Rank {r} for how hard winter is on a heat pump (1 is the hardest). {tiers[c['tier']]}. Cities with a similar winter: {sim}. <a href="{RANKING}">See all {c['total']} cities ranked</a>. Weather: Open-Meteo, 2020 to 2024; COP is our model, not a maker's data sheet.</p>
</section><!-- {MARK}-END -->"""


def insert(s, blk):
    a, b = f"<!-- {MARK}-START -->", f"<!-- {MARK}-END -->"
    base = re.sub(re.escape(a) + ".*?" + re.escape(b) + r"\n?", "", s, flags=re.S)
    # sits just before the calculators box (add_calculator_links puts that one right above the quiz or article), so the two never move each other
    m = re.search(r"<!-- CITY-CALC-LINK-START -->", base) or re.search(r"<!-- LEARN-QUIZ-START -->", base) or re.search(r"<article\b", base)
    i = m.start() if m else content_insert_point(base)
    return base[:i] + blk + "\n" + base[i:]


def main():
    nm = names()
    changed = total = 0
    for (code, slug), (name, country, _region) in sorted(nm.items()):
        key = f"{code}/{slug}"
        if key not in COLD:
            continue
        folder = ROOT / ("ca" if country == "ca" else "us") / code / slug
        ca = country == "ca"
        for cat in (None,) + CATS:
            f = folder / "index.html" if cat is None else folder / cat / "index.html"
            if not f.exists():
                continue
            s = f.read_text(encoding="utf-8")
            if cat == "heat-pump" and "<!-- CITY-COST-BOX-START -->" in s:
                continue  # the running-cost box carries the winter facts
            total += 1
            new = insert(s, block(cat or "hub", name, key, ca))
            if new != s:
                f.write_text(new, encoding="utf-8")
                changed += 1
    print(f"{changed} of {total} city pages updated")


if __name__ == "__main__":
    main()
