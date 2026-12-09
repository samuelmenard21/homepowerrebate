#!/usr/bin/env python3
"""SEO and answer-engine layer for the six heat pump cost tools (added 2026-12-09). A post-step; every block sits between markers, so a re-run replaces it.

1. REGION-COST-BOX on every state and province hub whose rates and winter weather we have (11 states, 5 provinces): the region's own yearly cost for a heat pump, a gas
   furnace, electric baseboards and (U.S., where EIA reports a price) oil and propane, as plain text a crawler or an answer engine can quote. Numbers come from the same
   engine and data as the tool pages (build_hp_bill, build_hp_oil, build_hp_baseboard), so nothing is typed by hand.
2. COST-DATASET: Dataset JSON-LD in the head of each tool page (Google Dataset Search and AI engines read it).
3. COST-ANSWERS: a short "Quick answers" block near the top of the comparison pages, with the answer in the first sentence.
4. COST-TOOLS-LINK: a "More running-cost tools" strip at the end of each tool page, so the six tools link to each other.
Run after the builders; never hand-edit the blocks."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402
import build_hp_bill as B  # noqa: E402
import build_hp_oil as O  # noqa: E402
import build_hp_baseboard as P  # noqa: E402

e = html.escape
D = ROOT / "data/hp-vs-gas"
EIA = json.loads((D / "eia-rates.json").read_text())
CAR = json.loads((D / "ca-rates.json").read_text())
OIL = json.loads((D / "eia-oil-propane.json").read_text())
BASE = "https://homepowerrebate.com"
STATE = "/heat-pump-vs-gas-cost-by-state/"
PROV = "/ca/heat-pump-vs-gas-cost-by-province/"
BILL = "/heat-pump-electric-bill-increase/"
COLD = "/heat-pump-cold-weather-ranking/"
OILP = "/heat-pump-vs-oil-propane-cost/"
BBP = "/heat-pump-vs-electric-baseboard-cost/"
TOOLS = [(STATE, "Heat pump vs gas, by state"), (PROV, "Heat pump vs gas, by province"), (BILL, "How much a heat pump raises your electric bill"),
         (COLD, "Cold-weather ranking of cities"), (OILP, "Heat pump vs oil and propane"), (BBP, "Heat pump vs electric baseboard")]
NAME_OF = {t[0]: t[1] for t in TOOLS}


CSS_HUB = '<style>.region-cost .cb-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0 0}.region-cost .cb-tiles>div{background:var(--paper,#faf7f2);border-radius:10px;padding:12px 14px}.region-cost .cb-tiles span{display:block;font-size:14px;color:var(--muted,#52666a)}.region-cost .cb-tiles strong{display:block;font-size:1.7rem;line-height:1.2;color:var(--teal,#0d4f5c)}.region-cost .cb-note{font-size:14px;color:var(--muted,#52666a);margin:12px 0 0}</style>'
CSS_TOOL = '<style>.cost-tools ul{list-style:none;margin:12px 0 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}.cost-tools li a{display:block;padding:12px 14px;border:1px solid var(--card-rule,#d9cdb8);border-radius:10px;background:var(--paper,#faf7f2);font-weight:600;text-decoration:none}.cost-tools li a:hover{border-color:var(--amber,#d4751c)}.cost-answers{margin:22px 0;padding:16px 20px;background:var(--paper,#faf7f2);border:1px solid var(--card-rule,#d9cdb8);border-radius:12px}.cost-answers h2{margin-top:0}</style>'


def money(v):
    return "${:,.0f}".format(abs(v))


def swap(s, mark, blk, where):
    """Replace the marker block (or add one) and place it with where(base) -> index."""
    a, b = f"<!-- {mark}-START -->", f"<!-- {mark}-END -->"
    base = re.sub(re.escape(a) + ".*?" + re.escape(b) + r"\n?", "", s, flags=re.S)
    if blk is None:
        return base
    i = where(base)
    return base[:i] + blk + "\n" + base[i:]


# ---------------------------------------------------------------- 1. region hub boxes
OILBY = {s["name"]: s for s in O.places}
BBBY = {s["name"]: s for s in P.places}


def region_box(s):
    r = s["r"]
    if r["noHeat"]:
        return None
    ca = s["country"] == "Canada"
    cur = "Canadian dollars" if ca else "U.S. dollars"
    nm = s["name"]
    bb = BBBY[nm]
    o = OILBY.get(nm)
    parts = [f"a heat pump about {money(r['hpCost'])}", f"a gas furnace about {money(r['gasCost'])}", f"electric baseboards about {money(bb['bb_cost'])}"]
    tiles = [("Heat pump", r["hpCost"]), ("Gas furnace", r["gasCost"]), ("Electric baseboard", bb["bb_cost"])]
    if o and o.get("g_oil") and not o["g_oil"]["noHeat"]:
        parts.append(f"heating oil about {money(o['g_oil']['gasCost'])}")
        tiles.append(("Heating oil", o["g_oil"]["gasCost"]))
    if o and o.get("g_prop") and not o["g_prop"]["noHeat"]:
        parts.append(f"propane about {money(o['g_prop']['gasCost'])}")
    sav = r["gasCost"] - r["hpCost"]
    verdict = (f"a heat pump costs about {money(sav)} a year less to run than gas" if sav > 50 else
               f"gas costs about {money(-sav)} a year less to run than a heat pump" if sav < -50 else "a heat pump and gas cost about the same to run")
    wx = (f"hourly winter weather for {s['key'].split('/')[1].replace('-', ' ').title()}" if ca else "hourly winter weather for a representative place in the state")
    tool = PROV if ca else STATE
    read = CAR["read_on"] if ca else EIA["read_on"]
    src = "the provincial utility rates" if ca else "EIA state average residential rates"
    tile_html = "".join(f"<div><span>{e(l)}, a year</span><strong>{money(v)}</strong></div>" for l, v in tiles)
    answer = (f"In {nm} at today's rates, {verdict}. To heat a typical 2,000 square foot home for a year (modelled), " + ", ".join(parts[:-1]) + f" and {parts[-1]}." if len(parts) > 1 else "")
    return f"""<!-- REGION-COST-BOX-START -->{CSS_HUB}<section class="cb region-cost" aria-labelledby="rc-h"><div class="cb-top"><span class="cb-tag">Running costs</span><h2 id="rc-h">What does heating cost in {e(nm)}?</h2></div>
<p>{e(answer)}</p>
<div class="cb-tiles">{tile_html}</div>
<p class="cb-note">Modelled for a 2,000 square foot home with average insulation, in {cur}, using {src} (read {e(read)}) and {e(wx)}. An estimate, not a quote. Compare every {'province' if ca else 'state'} on <a href="{tool}">{NAME_OF[tool].lower()}</a>, see <a href="{BBP}">heat pump vs electric baseboard</a>{'' if ca else f', <a href="{OILP}">heat pump vs oil and propane</a>'} and <a href="{BILL}">how a heat pump changes your electric bill</a>.</p>
</section><!-- REGION-COST-BOX-END -->"""


def hub_insert(base):
    m = re.search(r"<!-- CITY-CALC-LINK-START -->", base) or re.search(r"<!-- LEARN-QUIZ-START -->", base) or re.search(r"<!-- CALC-LINK-START -->", base)
    return m.start() if m else content_insert_point(base)


def do_hubs():
    changed = total = 0
    for s in B.places:
        f = ROOT / ("ca" if s["country"] == "Canada" else "us") / s["ab"].lower() / "index.html"
        if not f.exists():
            continue
        total += 1
        txt = f.read_text(encoding="utf-8")
        new = swap(txt, "REGION-COST-BOX", region_box(s), hub_insert)
        if new != txt:
            f.write_text(new, encoding="utf-8")
            changed += 1
    print(f"region cost box: {changed} of {total} hubs updated")


# ---------------------------------------------------------------- 2-4. tool pages
def us_h():
    return [s for s in B.places if s["country"] == "United States" and not s["r"]["noHeat"]]


def answers():
    out = {}
    us = us_h()
    ca = [s for s in B.places if s["country"] == "Canada" and not s["r"]["noHeat"]]
    mean = lambda xs: sum(xs) / len(xs)
    hp_win = [s for s in us if s["r"]["hpCost"] < s["r"]["gasCost"]]
    best = max(us, key=lambda s: s["r"]["gasCost"] - s["r"]["hpCost"])
    worst = min(us, key=lambda s: s["r"]["gasCost"] - s["r"]["hpCost"])
    out[STATE] = [
        ("Is a heat pump cheaper to run than a gas furnace?",
         f"In {len(hp_win)} of {len(us)} U.S. places a heat pump costs less to run than gas at the state's average rates. Across the places that need heating, the average is about {money(mean([s['r']['hpCost'] for s in us]))} a year for a heat pump and {money(mean([s['r']['gasCost'] for s in us]))} for gas, for a modelled 2,000 square foot home."),
        ("Where is the heat pump saving biggest, and smallest?",
         f"Biggest in {best['name']}, about {money(best['r']['gasCost'] - best['r']['hpCost'])} a year. "
         + (f"Smallest in {worst['name']}, where gas is about {money(worst['r']['hpCost'] - worst['r']['gasCost'])} a year cheaper." if worst['r']['hpCost'] > worst['r']['gasCost'] else f"Smallest in {worst['name']}, about {money(worst['r']['gasCost'] - worst['r']['hpCost'])} a year.")),
        ("Where do these numbers come from?", f"Electricity and gas prices are U.S. Energy Information Administration state averages (read {EIA['read_on']}); winter weather is hourly data for 2020 to 2024. The heat pump efficiency curve is our modelling assumption.")]
    out[PROV] = [("What does a heat pump cost to run compared with gas in each province?",
                  " ".join(f"{s['name']}: heat pump {money(s['r']['hpCost'])}, gas {money(s['r']['gasCost'])} a year." for s in ca)
                  + f" Modelled for a 2,000 square foot home, in Canadian dollars, with utility rates read {CAR['read_on']}."),
                 ("Which provinces are missing?", "Alberta, Nova Scotia, New Brunswick, Prince Edward Island and Newfoundland and Labrador are not compared yet. The page says why for each one.")]
    oil = [s for s in O.places if s.get("g_oil") and not s["r"]["noHeat"]]
    prop = [s for s in O.places if s.get("g_prop") and not s["r"]["noHeat"]]
    out[OILP] = [("Is a heat pump cheaper than heating with oil or propane?",
                  f"In {sum(1 for s in oil if s['g_oil']['gasCost'] > s['r']['hpCost'])} of the {len(oil)} states where EIA reports a heating oil price, a heat pump costs less to run than an oil furnace, and in {sum(1 for s in prop if s['g_prop']['gasCost'] > s['r']['hpCost'])} of {len(prop)} for propane. The U.S. average prices were ${OIL['heating_oil']['U.S. Average']:.2f} a gallon for heating oil and ${OIL['propane']['U.S. Average']:.2f} for propane (EIA, week of {OIL['week_of']['heating_oil']})."),
                 ("Why does the page not show every state?", "EIA collects residential oil prices in about 21 states and propane in about 38. We do not fill the rest from other sources.")]
    bbp = [s for s in B.places if not s["r"]["noHeat"]]
    avg = mean([100 * (1 - s["r"]["kwh"] / BBBY[s["name"]]["bb_kwh"]) for s in us])
    bst = max(bbp, key=lambda s: BBBY[s["name"]]["bb_cost"] - s["r"]["hpCost"])
    out[BBP] = [("How much less electricity does a heat pump use than baseboard heat?",
                 f"About {avg:.0f}% less in the average U.S. state, for the same home. At each place's rates the yearly saving ranges up to about {money(BBBY[bst['name']]['bb_cost'] - bst['r']['hpCost'])} ({bst['name']})."),
                ("Does this apply to an electric furnace?", "Yes. Baseboards and electric furnaces both turn one kWh into one kWh of heat, so the comparison is the same.")]
    return out


def ans_html(qa):
    body = "".join(f"<p><strong>{e(q)}</strong> {e(a)}</p>" for q, a in qa)
    return f'<!-- COST-ANSWERS-START --><section class="cost-answers" aria-labelledby="qa-h"><h2 id="qa-h">Quick answers</h2>{body}</section><!-- COST-ANSWERS-END -->'


def dataset(path):
    us_src = [EIA["electricity"]["source"], EIA["gas"]["source"]]
    ca_src = sorted({x for p in CAR["provinces"] for x in (p["elec"]["source"], p["gas"]["source"]) if str(x).startswith("http")})
    base = {"@context": "https://schema.org", "@type": "Dataset", "creator": {"@type": "Organization", "name": "HomePowerRebate", "url": BASE + "/"},
            "inLanguage": "en", "isAccessibleForFree": True, "url": BASE + path, "measurementTechnique": "Modelled yearly heating energy and cost for a 2,000 square foot home: hourly outdoor temperatures (Open-Meteo, 2020 to 2024) run through a heat pump efficiency curve and a furnace efficiency, priced at utility or EIA average rates. Estimates, not quotes."}
    spec = {
        STATE: ("Yearly heating cost by U.S. state: heat pump vs gas furnace", "Modelled yearly heating cost and electricity use of a heat pump and a gas furnace in 50 states and DC, from EIA residential electricity and gas prices and hourly winter weather.", "United States", us_src, EIA["read_on"],
                ["Electricity price (cents per kWh)", "Heat pump kWh a year", "Heat pump cost a year", "Gas furnace cost a year"]),
        PROV: ("Yearly heating cost by Canadian province: heat pump vs gas furnace", "Modelled yearly heating cost of a heat pump and a gas furnace in British Columbia, Saskatchewan, Manitoba, Ontario and Quebec, from utility electricity and gas tariffs.", "Canada", ca_src, CAR["read_on"],
                ["Electricity price (cents per kWh)", "Gas price (dollars per GJ)", "Heat pump cost a year", "Gas furnace cost a year"]),
        BILL: ("Extra electricity a heat pump adds to a monthly bill, by state and province", "Modelled extra kWh and dollars per month a heat pump adds to an electric bill after the gas furnace is retired, by state and province.", "United States and Canada", us_src + ca_src, EIA["read_on"],
               ["Extra kWh a year", "Extra cost a month", "Gas saved a year"]),
        COLD: ("How hard winter is on a heat pump: ranking of 140 cities", "Cities ranked by hours below 5 degrees F and -15 degrees F, coldest-night design temperature and modelled seasonal heat pump efficiency (COP), from hourly weather 2020 to 2024.", "United States and Canada", ["https://open-meteo.com/en/docs/historical-weather-api"], EIA["read_on"],
                ["Design temperature", "Hours below 5 F", "Hours below -15 F", "Seasonal COP"]),
        OILP: ("Heat pump vs heating oil and propane: yearly cost by state", "Modelled yearly cost of heating a home with a heat pump, an oil furnace or a propane furnace, from EIA weekly residential oil and propane prices.", "United States", [OIL["source"]] + us_src[:1], OIL["read_on"],
               ["Heating oil price (dollars per gallon)", "Propane price (dollars per gallon)", "Oil furnace cost a year", "Heat pump cost a year"]),
        BBP: ("Heat pump vs electric baseboard heat: yearly kWh and cost by state and province", "Modelled yearly electricity use and cost of electric baseboard heat compared with a heat pump, by state and province.", "United States and Canada", us_src + ca_src, EIA["read_on"],
              ["Baseboard kWh a year", "Heat pump kWh a year", "Baseboard cost a year", "Heat pump cost a year"]),
    }[path]
    name, desc, area, srcs, mod, vars_ = spec
    d = dict(base, name=name, description=desc, spatialCoverage={"@type": "Place", "name": area}, dateModified=mod, temporalCoverage="2020-01-01/2024-12-31",
             isBasedOn=srcs, variableMeasured=[{"@type": "PropertyValue", "name": v} for v in vars_], keywords=["heat pump", "heating cost", "energy prices", "rebates"])
    return '<!-- COST-DATASET-START --><script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script><!-- COST-DATASET-END -->"


def strip(path):
    items = "".join(f'<li><a href="{p}">{e(n)}</a></li>' for p, n in TOOLS if p != path)
    return (f'<!-- COST-TOOLS-LINK-START -->{CSS_TOOL}<nav class="cost-tools" aria-label="More running-cost tools"><h2 id="cost-tools-h">More running-cost tools</h2><ul>{items}'
            f'<li><a href="/calculator/">All our calculators</a></li></ul></nav><!-- COST-TOOLS-LINK-END -->')


def do_tools():
    ans = answers()
    for path in [p for p, _ in TOOLS]:
        f = ROOT / path.strip("/") / "index.html"
        if not f.exists():
            print("missing", path)
            continue
        s = f.read_text(encoding="utf-8")
        s = swap(s, "COST-DATASET", dataset(path), lambda b: b.index("</head>"))
        if path in ans:
            s = swap(s, "COST-ANSWERS", ans_html(ans[path]), lambda b: m.start() if (m := re.search(r"<h2\b", b[b.index("<article"):])) and False else b.index("<article") + b[b.index("<article"):].index("<h2"))
        s = swap(s, "COST-TOOLS-LINK", strip(path), lambda b: b.rindex("</article>"))
        f.write_text(s, encoding="utf-8")
    print("cost tool pages updated:", len(TOOLS))


if __name__ == "__main__":
    do_hubs()
    do_tools()
