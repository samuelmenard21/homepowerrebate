#!/usr/bin/env python3
"""/heat-pump-vs-gas-cost-by-state/: yearly heating cost, heat pump vs gas furnace, 50 states + DC and our U.S. cities.
Inputs: data/hp-vs-gas/eia-rates.json (scripts/pull_eia_rates.py), data/hp-vs-gas/climate-bins.json (scripts/pull_climate_bins.py),
data/hp-vs-gas/model.json (assumptions printed on the page), _partials/hp-gas-engine.js (inlined; also run by node here for the static table).
Usage: python3 scripts/build_hp_gas_tool.py   then the restamp for this page."""
import html, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_canonical_nav_footer as navfooter  # noqa: E402
import page_kit as kit  # noqa: E402

e = html.escape
PATH = "/heat-pump-vs-gas-cost-by-state/"
TITLE = "Heat Pump vs Gas Furnace Cost by State (2026 EIA Rates)"
DESC = "Heat pump or gas furnace? See yearly heating cost in all 50 states using EIA rates and local winter weather, then test your own home and quote."
D = ROOT / "data/hp-vs-gas"
M = json.loads((D / "model.json").read_text())
R = json.loads((D / "eia-rates.json").read_text())
CL = json.loads((D / "climate-bins.json").read_text())
ENGINE = (ROOT / "_partials/hp-gas-engine.js").read_text()
READ = R["read_on"]
MCF = R["mcf_to_therm"]

ABBR = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}
CENSUS = {"Northeast": "CT ME MA NH RI VT NJ NY PA", "Midwest": "IL IN MI OH WI IA KS MN MO NE ND SD", "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX", "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA"}
REGION_OF = {a: r for r, s in CENSUS.items() for a in s.split()}
STATE_OF_CODE = {"ca": "California", "ma": "Massachusetts", "ny": "New York", "pa": "Pennsylvania", "co": "Colorado", "vt": "Vermont", "mi": "Michigan", "nj": "New Jersey", "il": "Illinois", "wa": "Washington", "mn": "Minnesota"}
CALC = {n: f"/calculator/{c}/" for c, n in STATE_OF_CODE.items() if (ROOT / "calculator" / c / "index.html").exists()}
DEFAULT = {"sqft": int(M["default"]["size"]), "insulation": M["default"]["insulation"], "quality": M["default"]["quality"], "afue": M["default"]["afue"], "gasFixed": 0, "dropFixed": False}

# states in the table, with their rates and the climate of their representative city
states = []
for name, ab in ABBR.items():
    key = name + "|state"
    if key not in CL:
        continue
    elec = R["electricity"]["values"][name]
    gas = round(R["gas"]["values"][name] / MCF, 4)
    states.append({"name": name, "ab": ab, "region": REGION_OF[ab], "elec": elec, "gas": gas, "key": key})
# our cities
cities = []
regs = json.loads((ROOT / "data/regions.json").read_text())["regions"]
for r in regs:
    st = STATE_OF_CODE.get(r["code"])
    if not st:
        continue
    for href, nm in r["cities"]:
        k = f"{r['code']}/{href.strip('/').split('/')[-1]}"
        if k in CL:
            cities.append({"name": nm, "state": st, "key": k})
cities.sort(key=lambda c: (c["state"], c["name"]))

# engine results for the static table (node runs the same file the page runs)
payload = {"M": M, "CL": CL, "rows": [{"key": s["key"], "o": dict(DEFAULT, elec=s["elec"], gas=s["gas"])} for s in states]}
js = "const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(p.rows.map(r=>E.run(p.M,p.CL[r.key],r.o))))"
res = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps(payload), capture_output=True, text=True, check=True).stdout)
for s, r in zip(states, res):
    s["r"] = r


def money(v):
    return ("-" if v < 0 else "") + "${:,.0f}".format(abs(v))


def verdict(sav):
    return ("hp", "Heat pump") if sav > 50 else (("gas", "Gas") if sav < -50 else ("even", "About even"))


def row(s):
    r = s["r"]
    cls, lab = verdict(r["savings"])
    if r["noHeat"]:
        return (f'<tr data-region="{s["region"]}" data-name="{e(s["name"].lower())}"><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>${s["gas"]:.2f}</td>'
                f'<td>&ndash;</td><td>{r["breakEvenCop"]:.2f}</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td><span class="hg-badge even">Little heating</span></td></tr>')
    return (f'<tr data-region="{s["region"]}" data-name="{e(s["name"].lower())}"><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>${s["gas"]:.2f}</td>'
            f'<td>{r["seasonalCop"]:.2f}</td><td>{r["breakEvenCop"]:.2f}</td><td>{money(r["hpCost"])}</td><td>{money(r["gasAllCost"])}</td>'
            f'<td>{money(r["savings"])}</td><td><span class="hg-badge {cls}">{lab}</span></td></tr>')


by_sav = sorted([x for x in states if not x["r"]["noHeat"]], key=lambda s: -s["r"]["savings"])
us = {"elec": R["electricity"]["values"]["U.S. Total"], "gas": round(R["gas"]["values"]["U.S. Total"] / MCF, 4)}
us_be = us["elec"] / 100 * M["therm_kwh"] * 0.95 / us["gas"]
n_hp = sum(1 for s in states if verdict(s["r"]["savings"])[0] == "hp")
n_gas = sum(1 for s in states if verdict(s["r"]["savings"])[0] == "gas")
n_even = len(states) - n_hp - n_gas - sum(1 for s in states if s["r"]["noHeat"])
n_none = sum(1 for s in states if s["r"]["noHeat"])
top, bot = by_sav[0], by_sav[-1]


def bars(items, cls):
    mx = max(abs(s["r"]["savings"]) for s in items) or 1
    return "".join(f'<div class="hg-bar-row"><span class="hg-bar-label">{e(s["name"])}</span><div class="hg-bar-track"><div class="hg-bar-fill {cls}" style="width:{max(4, abs(s["r"]["savings"]) / mx * 100):.0f}%"></div></div><span class="hg-bar-val">{money(abs(s["r"]["savings"]))}</span></div>' for s in items)


# JSON the page's script reads
page_data = {"M": M, "states": [{k: s[k] for k in ("name", "ab", "region", "elec", "gas", "key")} for s in states],
             "cities": cities, "CL": {k: CL[k] for k in CL if k in {s["key"] for s in states} | {c["key"] for c in cities}},
             "calc": CALC, "default": DEFAULT, "us": us}
data_js = json.dumps(page_data, separators=(",", ":")).replace("</", "<\\/")


table_rows = "".join(row(s) for s in states)
tabs = '<button type="button" class="hg-tab active" data-region="All">All</button>' + "".join(f'<button type="button" class="hg-tab" data-region="{r}">{r}</button>' for r in CENSUS)
size_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["size"] else ""}>{v}</option>' for k, v in M["sizes"].items())
ins_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["insulation"] else ""}>{ {"leaky": "Drafty or poorly insulated", "average": "About average", "tight": "Well insulated and sealed"}[k] }</option>' for k in M["insulation"])
qual_chips = "".join(f'<button type="button" class="hg-chip{" active" if k == M["default"]["quality"] else ""}" data-quality="{k}">{e(v["label"])}</button>' for k, v in M["quality"].items())
place_opts = ('<optgroup label="Each state (largest or a mid-state city\'s weather)">' + "".join(f'<option value="s:{e(s["name"])}">{e(s["name"])}</option>' for s in states) + "</optgroup>"
              + '<optgroup label="Our cities">' + "".join(f'<option value="c:{c["key"]}">{e(c["name"])}, {ABBR[c["state"]]}</option>' for c in cities) + "</optgroup>")
cop_rows = "".join(f"<tr><th scope=\"row\">{t}&deg;F</th><td>{c:.1f}</td></tr>" for t, c in M["cop_curve_f"])

CSS = """<style>
.hg-kpis{display:grid;gap:12px;grid-template-columns:1fr;margin:22px 0}
.hg-kpi{padding:14px 16px;border:1px solid var(--card-rule);border-radius:var(--radius-card);background:#fff}
.hg-kpi span{display:block;font-size:13px;color:var(--muted);font-weight:600}
.hg-kpi strong{display:block;margin:2px 0;font-size:24px;color:var(--ink);font-family:Fraunces,serif}
.hg-kpi small{color:var(--muted);font-size:13px}
.hg-charts{display:grid;gap:16px;grid-template-columns:1fr;margin:22px 0}
.hg-chart{padding:16px;border:1px solid var(--card-rule);border-radius:var(--radius-card);background:#fff}
.hg-chart h2{margin:0 0 2px;font-size:17px}.hg-chart p{margin:0 0 10px;font-size:14px;color:var(--muted)}
.hg-bar-row{display:grid;grid-template-columns:104px 1fr 64px;gap:8px;align-items:center;margin:6px 0;font-size:14px}
.hg-bar-track{height:12px;background:#efe8da;border-radius:6px;overflow:hidden}
.hg-bar-fill{display:block;height:100%;background:var(--green-money);border-radius:6px}.hg-bar-fill.gas{background:var(--amber)}
.hg-bar-val{text-align:right;font-weight:700}
.hg-box{margin:22px 0;padding:20px;border:1px solid var(--card-rule);border-radius:var(--radius-card);background:#f6f0e6}
.hg-grid{display:grid;gap:14px;grid-template-columns:1fr;margin:14px 0}
.hg-grid label,.hg-label{display:block;margin:0 0 4px;font-weight:700;color:var(--ink);font-size:15px}
.hg-grid small{display:block;margin-top:4px;color:var(--muted);font-size:13px}
.hg-grid select,.hg-grid input[type=number]{width:100%;min-height:46px;padding:0 10px;font:inherit;font-size:16px;color:var(--ink);background:#fff;border:1px solid #b9ae9c;border-radius:8px}
.hg-chips{display:flex;flex-wrap:wrap;gap:8px}
.hg-chip,.hg-tab{min-height:40px;padding:0 14px;font:inherit;font-size:15px;font-weight:600;color:var(--ink);background:#fff;border:1px solid #b9ae9c;border-radius:999px;cursor:pointer}
.hg-chip.active,.hg-tab.active{color:#fff;background:var(--teal-deep);border-color:var(--teal-deep)}
.hg-summary{display:flex;flex-wrap:wrap;gap:6px 22px;margin:14px 0;padding:12px 16px;border-radius:12px;background:#eaf2ec;border:1px solid #cfe0d4;font-size:15px}
.hg-toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin:14px 0}
.hg-toolbar input[type=search],.hg-toolbar select{min-height:42px;padding:0 10px;font:inherit;font-size:16px;border:1px solid #b9ae9c;border-radius:8px;background:#fff}
.hg-tabs{display:flex;flex-wrap:wrap;gap:8px}
.hg-wrap{overflow-x:auto;border:1px solid var(--card-rule);border-radius:12px;background:#fff}
.hg-table{width:100%;min-width:760px;border-collapse:collapse;font-size:15px}
.hg-table th,.hg-table td{padding:10px 12px;text-align:right;border-bottom:1px solid var(--card-rule);white-space:nowrap}
.hg-table th[scope=row],.hg-table thead th:first-child{text-align:left;position:sticky;left:0;background:#fff}
.hg-table thead th{background:#f6f0e6;font-size:13px;vertical-align:bottom;white-space:normal}
.hg-badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:13px;font-weight:700}
.hg-badge.hp{background:#d8f3dc;color:#1b4332}.hg-badge.gas{background:#fae6d8;color:#8a3d12}.hg-badge.even{background:#ece8df;color:#4a4437}
.hg-btn{min-height:48px;padding:0 22px;font:inherit;font-weight:700;color:#fff;background:#a4540a;border:0;border-radius:8px;cursor:pointer}
.hg-out{margin:20px 0}.hg-out[hidden]{display:none}
.hg-verdict{padding:18px 20px;border-radius:var(--radius-card);color:var(--paper);background:linear-gradient(165deg,#0f5361,#08363f)}
.tpl-article .hg-verdict h2,.hg-verdict h2{margin:0 0 6px;color:var(--paper) !important;font-size:24px}.hg-verdict h2::before,.hg-verdict h2::after{display:none}
.tpl-article .hg-verdict p,.hg-verdict p{margin:0;color:var(--paper) !important;max-width:none}
.hg-cards{display:grid;gap:12px;grid-template-columns:1fr 1fr;margin:14px 0}
.hg-card{padding:14px;border:1px solid var(--card-rule);border-radius:12px;background:#fff}
.hg-card span{display:block;font-size:13px;color:var(--muted);font-weight:600}.hg-card strong{font-size:22px;font-family:Fraunces,serif}
.hg-sens{width:100%;border-collapse:collapse;font-size:14px}.hg-sens th,.hg-sens td{padding:8px;border:1px solid var(--card-rule);text-align:center}.hg-sens th{background:#f6f0e6}
.hg-pos{color:#1b6b3a;font-weight:700}.hg-neg{color:#9a3a10;font-weight:700}
.hg-cum{width:100%;height:auto;margin:8px 0}
@media(min-width:720px){.hg-kpis{grid-template-columns:repeat(4,1fr)}.hg-charts{grid-template-columns:1fr 1fr}.hg-grid{grid-template-columns:1fr 1fr}.hg-cards{grid-template-columns:repeat(4,1fr)}}
</style>"""

FAQ = [
    ("In which states is a heat pump cheaper to run than a gas furnace?", f"At the default home (2,000 square feet, average insulation, a typical cold-climate heat pump, a 95% efficient furnace), the heat pump costs less to run in {n_hp} of {len(states)} places, the gas furnace in {n_gas}, and {n_even} are within $50 a year. The table above updates when you change the home."),
    ("What is break-even COP?", "COP is how many units of heat a heat pump delivers for each unit of electricity. Break-even COP is the number where the heat pump costs the same as your gas furnace. If your heat pump's seasonal COP is higher than the break-even number, it costs less to run. Break-even COP = electricity price per kWh x 29.3083 x furnace efficiency, divided by the gas price per therm."),
    ("Why does your table use weather and not one COP slider?", "A heat pump makes less heat per unit of electricity as it gets colder. A single COP number treats Miami and Minneapolis the same. We count the hours at each outdoor temperature in each state's weather and use a COP for each temperature, so the seasonal COP in the table is different for each place."),
    ("Does the table include the gas connection fee?", "Not by default, because the fee differs by utility and we have not verified it for each one. Use the home calculator: enter the monthly gas charge from your bill and tick the box if you would cancel gas. If your range or water heater still uses gas, you cannot drop the charge."),
    ("Are the electricity and gas prices exact for my home?", "No. They are state averages from the U.S. Energy Information Administration, and they fold in fixed fees. Your utility, your rate plan and the season change the real price. Type the rates from your own bill into the home calculator."),
    ("Does this include cooling?", "No. A heat pump also replaces your air conditioner, which can change the answer, especially when the furnace and the air conditioner both need replacing. Put the price of the furnace and air conditioner together in the gas quote box to compare fairly."),
]

DOC = f"""<p>Will a heat pump cost less to run than a gas furnace where you live? It depends on two things: the price of electricity compared with gas, and how cold your winters get. A heat pump does well in mild weather and works harder when it is freezing. This page counts both, state by state, then lets you test your own home and quotes.</p>
<div class="hg-kpis" aria-label="Key findings">
<div class="hg-kpi"><span>U.S. average break-even COP</span><strong>{us_be:.2f}</strong><small>{us["elec"]:.2f}&cent;/kWh vs ${us["gas"]:.2f}/therm, 95% furnace</small></div>
<div class="hg-kpi"><span>Heat pump cheaper to run</span><strong>{n_hp} of {len(states)}</strong><small>states and DC at the default home</small></div>
<div class="hg-kpi"><span>Biggest yearly saving</span><strong>{e(top["name"])}</strong><small>{money(top["r"]["savings"])} a year at the default home</small></div>
<div class="hg-kpi"><span>Gas wins by the most</span><strong>{e(bot["name"])}</strong><small>{money(-bot["r"]["savings"])} a year more for the heat pump</small></div>
</div>
<div class="hg-charts">
<div class="hg-chart" role="region" aria-label="Five states where the heat pump saves the most"><h2>Heat pump saves the most</h2><p>Yearly running cost, default home.</p><div id="hg-top">{bars(by_sav[:5], "")}</div></div>
<div class="hg-chart" role="region" aria-label="Five states where gas saves the most"><h2>Gas saves the most</h2><p>How much more the heat pump costs each year.</p><div id="hg-bot">{bars(list(reversed(by_sav[-5:])), "gas")}</div></div>
</div>
<h2 id="explorer">50-state heating cost explorer</h2>
<p>Change the home or the equipment and every state updates. The seasonal COP column comes from each state's winter weather, not from a slider.</p>
<div class="hg-box">
<div class="hg-grid">
<div><label for="hg-size">Home size</label><select id="hg-size">{size_opts}</select></div>
<div><label for="hg-ins">Insulation</label><select id="hg-ins">{ins_opts}</select></div>
<div class="hg-wide"><span class="hg-label">Heat pump</span><div class="hg-chips" id="hg-qual" role="group" aria-label="Heat pump efficiency">{qual_chips}</div></div>
<div><label for="hg-afue">Gas furnace efficiency: <strong id="hg-afue-out">{M["default"]["afue"]}%</strong></label><input id="hg-afue" type="range" min="78" max="98" step="1" value="{M["default"]["afue"]}" style="width:100%"><small>80% is a standard furnace, 95% a high-efficiency one.</small></div>
</div>
<div class="hg-summary" id="hg-summary" aria-live="polite"><span><strong>{n_hp}</strong> cheaper with a heat pump</span><span><strong>{n_even}</strong> about even (within $50)</span><span><strong>{n_gas}</strong> cheaper with gas</span></div>
</div>
<div class="hg-toolbar"><div class="hg-tabs" role="group" aria-label="Filter by region">{tabs}</div>
<div><input id="hg-search" type="search" placeholder="Search a state" aria-label="Search a state"> <select id="hg-sort" aria-label="Sort"><option value="name">Sort: name</option><option value="savings" selected>Sort: heat pump saving</option><option value="cop">Sort: seasonal COP</option><option value="elec">Sort: electricity price</option></select> <button type="button" class="hg-chip" id="hg-csv">Download CSV</button></div></div>
<div class="hg-wrap" tabindex="0" role="region" aria-label="Heating cost by state"><table class="hg-table"><thead><tr><th scope="col">State</th><th scope="col">Electricity &cent;/kWh</th><th scope="col">Gas $/therm</th><th scope="col">Seasonal COP here</th><th scope="col">Break-even COP</th><th scope="col">Heat pump $/yr</th><th scope="col">Gas $/yr</th><th scope="col">Heat pump saves</th><th scope="col">Cheaper</th></tr></thead><tbody id="hg-body">{table_rows}</tbody></table></div>
<p style="font-size:14px;color:var(--muted)">Rates: U.S. Energy Information Administration, residential electricity ({e(R["electricity"]["period"])}) and residential natural gas ({e(R["gas"]["period"])}), read {READ}. Weather: hourly temperatures for each state's representative city, 2020 to 2024. Negative numbers mean gas is cheaper.</p>
<h2 id="your-home">Test your own home and quote</h2>
<p>State averages hide a lot. Type the rates from your own bill and the prices from your quotes, and see yearly cost, the payback and what would change the answer.</p>
<form class="hg-box" id="hg-form">
<div class="hg-grid">
<div class="hg-wide" style="grid-column:1/-1"><label for="hg-place">Where is the home?</label><select id="hg-place">{place_opts}</select></div>
<div><label for="hg-elec">Electricity price, &cent;/kWh</label><input id="hg-elec" type="number" min="1" max="100" step="0.01"><small>Your bill's total charge divided by kWh used, or the winter rate.</small></div>
<div><label for="hg-gas">Gas price, $/therm</label><input id="hg-gas" type="number" min="0.1" max="10" step="0.01"><small>Use the delivery plus supply charge per therm.</small></div>
<div><label for="hg-therms">Gas you use for heating, therms a year (optional)</label><input id="hg-therms" type="number" min="0" step="10" placeholder="Leave blank to estimate"><small>Winter gas use minus summer use, times 12 months, is a good guess. It sets the size of your home's heat need.</small></div>
<div><label for="hg-fixed">Monthly gas connection charge, $</label><input id="hg-fixed" type="number" min="0" step="1" value="0"><small>It is on your bill, often $10 to $70.</small></div>
<div class="hg-wide" style="grid-column:1/-1"><label><input type="checkbox" id="hg-drop"> I would cancel gas service if I switch (no gas range, dryer or water heater)</label></div>
<div><label for="hg-eesc">Electricity price rise, % a year</label><input id="hg-eesc" type="number" min="0" max="20" step="0.5" value="0"></div>
<div><label for="hg-gesc">Gas price rise, % a year</label><input id="hg-gesc" type="number" min="0" max="20" step="0.5" value="0"></div>
<div><label for="hg-qgas">Quote for the gas option, $</label><input id="hg-qgas" type="number" min="0" step="100" placeholder="Furnace, or furnace plus air conditioner"></div>
<div><label for="hg-qhp">Quote for the heat pump, $</label><input id="hg-qhp" type="number" min="0" step="100" placeholder="Before rebates"></div>
<div><label for="hg-rebate">Rebates you will get, $</label><input id="hg-rebate" type="number" min="0" step="100" value="0"><small id="hg-rebate-note">Add up the rebates you qualify for with our calculator.</small></div>
</div>
<button class="hg-btn" type="submit">Show my cost</button>
</form>
<div class="hg-out" id="hg-out" hidden aria-live="polite"></div>
<h2 id="method">How we worked it out</h2>
<p>For each state we use the hours at every outdoor temperature in a typical year (hourly weather for a representative city, 2020 to 2024). The home needs heat in proportion to how far the outdoor temperature falls below 60&deg;F. At each temperature the gas furnace burns fuel at its efficiency, and the heat pump uses electricity based on its COP at that temperature. Where the heat pump cannot keep up on the coldest hours, electric backup heat covers the rest at COP 1. Add up the hours and you get a yearly cost for each.</p>
<div class="hg-wrap" tabindex="0" role="region" aria-label="Heat pump COP by outdoor temperature"><table class="hg-table" style="min-width:0"><thead><tr><th scope="col">Outdoor temperature</th><th scope="col">COP, typical cold-climate unit</th></tr></thead><tbody>{cop_rows}</tbody></table></div>
<p>These COP numbers are our modelling assumption for a typical cold-climate heat pump, not one maker's data sheet. "Meets the cold-climate minimum" multiplies them by {M["quality"]["minimum"]["factor"]} and "Top-efficiency unit" by {M["quality"]["premium"]["factor"]}. Your installer can give you the rated COP of the exact unit at 17&deg;F and 5&deg;F, which is the best way to check this. A default home is {M["sizes"][M["default"]["size"]]} with average insulation, which loses about {M["ua_per_sqft"]} Btu an hour per square foot for each degree of cold. We do not model cooling, defrost details, duct losses or time-of-use electricity rates.</p>
<h2 id="faq">Common questions</h2>
{kit.faq({"faq": FAQ})}
<p style="font-size:14px;">By <a href="/author/sam-menard/">Sam Menard</a>. Sources, read {READ}: <a href="{R["electricity"]["source"]}" rel="noopener" target="_blank">EIA Electric Power Monthly, table 5.6.B</a>, <a href="{R["gas"]["source"]}" rel="noopener" target="_blank">EIA residential natural gas price</a>, <a href="https://open-meteo.com/en/docs/historical-weather-api" rel="noopener" target="_blank">Open-Meteo historical weather</a>. Natural gas converted at {MCF} therms per thousand cubic feet. We are an independent site.</p>
<p style="font-size:14px;">Living in Canada? See the <a href="/ca/heat-pump-vs-gas-cost-by-province/">heat pump vs gas furnace cost by province</a>, with 2026 rates for BC, Saskatchewan, Manitoba, Ontario and Quebec.</p>
<script>{ENGINE}</script>
<script type="application/json" id="hg-data">{data_js}</script>
<script>
(function () {{
  var D = JSON.parse(document.getElementById('hg-data').textContent), M = D.M, E = window.HPGAS;
  var $ = function (id) {{ return document.getElementById(id); }};
  var money = function (v) {{ return (v < 0 ? '-' : '') + '$' + Math.round(Math.abs(v)).toLocaleString('en-US'); }};
  var st = {{ quality: M.default.quality, region: 'All' }};
  function home() {{ return {{ sqft: +$('hg-size').value, insulation: $('hg-ins').value, quality: st.quality, afue: +$('hg-afue').value, gasFixed: 0, dropFixed: false }}; }}
  function verdict(s) {{ return s > 50 ? ['hp', 'Heat pump'] : (s < -50 ? ['gas', 'Gas'] : ['even', 'About even']); }}
  function compute() {{
    var h = home();
    return D.states.map(function (s) {{ var o = Object.assign({{}}, h, {{ elec: s.elec, gas: s.gas }}); return Object.assign({{}}, s, {{ r: E.run(M, D.CL[s.key], o) }}); }});
  }}
  function bars(items, cls) {{
    var mx = Math.max.apply(null, items.map(function (s) {{ return Math.abs(s.r.savings); }})) || 1;
    return items.map(function (s) {{ return '<div class="hg-bar-row"><span class="hg-bar-label">' + s.name + '</span><div class="hg-bar-track"><div class="hg-bar-fill ' + cls + '" style="width:' + Math.max(4, Math.abs(s.r.savings) / mx * 100).toFixed(0) + '%"></div></div><span class="hg-bar-val">' + money(Math.abs(s.r.savings)) + '</span></div>'; }}).join('');
  }}
  function renderTable() {{
    var rows = compute(), q = $('hg-search').value.toLowerCase(), sort = $('hg-sort').value;
    var by = rows.filter(function (s) {{ return !s.r.noHeat; }}).sort(function (a, b) {{ return b.r.savings - a.r.savings; }});
    var nh = 0, ng = 0, nn = 0; rows.forEach(function (s) {{ if (s.r.noHeat) {{ nn++; return; }} var v = verdict(s.r.savings)[0]; if (v === 'hp') nh++; else if (v === 'gas') ng++; }});
    $('hg-summary').innerHTML = '<span><strong>' + nh + '</strong> cheaper with a heat pump</span><span><strong>' + (rows.length - nh - ng - nn) + '</strong> about even (within $50)</span><span><strong>' + ng + '</strong> cheaper with gas</span>';
    $('hg-top').innerHTML = bars(by.slice(0, 5), ''); $('hg-bot').innerHTML = bars(by.slice(-5).reverse(), 'gas');
    var f = rows.filter(function (s) {{ return (st.region === 'All' || s.region === st.region) && (!q || s.name.toLowerCase().indexOf(q) > -1); }});
    f.sort(function (a, b) {{ return sort === 'name' ? a.name.localeCompare(b.name) : sort === 'cop' ? b.r.seasonalCop - a.r.seasonalCop : sort === 'elec' ? a.elec - b.elec : b.r.savings - a.r.savings; }});
    $('hg-body').innerHTML = f.map(function (s) {{ var v = verdict(s.r.savings);
      if (s.r.noHeat) {{ return '<tr><th scope="row">' + s.name + '</th><td>' + s.elec.toFixed(2) + '</td><td>$' + s.gas.toFixed(2) + '</td><td>&ndash;</td><td>' + s.r.breakEvenCop.toFixed(2) + '</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td><span class="hg-badge even">Little heating</span></td></tr>'; }}
      return '<tr><th scope="row">' + s.name + '</th><td>' + s.elec.toFixed(2) + '</td><td>$' + s.gas.toFixed(2) + '</td><td>' + s.r.seasonalCop.toFixed(2) + '</td><td>' + s.r.breakEvenCop.toFixed(2) + '</td><td>' + money(s.r.hpCost) + '</td><td>' + money(s.r.gasAllCost) + '</td><td>' + money(s.r.savings) + '</td><td><span class="hg-badge ' + v[0] + '">' + v[1] + '</span></td></tr>'; }}).join('');
    return rows;
  }}
  ['hg-size', 'hg-ins', 'hg-search', 'hg-sort'].forEach(function (id) {{ $(id).addEventListener('input', renderTable); }});
  $('hg-afue').addEventListener('input', function () {{ $('hg-afue-out').textContent = this.value + '%'; renderTable(); }});
  document.querySelectorAll('#hg-qual .hg-chip').forEach(function (b) {{ b.addEventListener('click', function () {{ st.quality = b.dataset.quality; document.querySelectorAll('#hg-qual .hg-chip').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  document.querySelectorAll('.hg-tab').forEach(function (b) {{ b.addEventListener('click', function () {{ st.region = b.dataset.region; document.querySelectorAll('.hg-tab').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  $('hg-csv').addEventListener('click', function () {{
    var rows = compute(), out = ['state,electricity_cents_per_kwh,gas_dollars_per_therm,seasonal_cop,break_even_cop,heat_pump_cost_per_year,gas_cost_per_year,heat_pump_saves_per_year'];
    rows.forEach(function (s) {{ out.push([s.name, s.elec, s.gas, s.r.seasonalCop.toFixed(2), s.r.breakEvenCop.toFixed(2), Math.round(s.r.hpCost), Math.round(s.r.gasAllCost), Math.round(s.r.savings)].join(',')); }});
    var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([out.join('\\n')], {{ type: 'text/csv' }})); a.download = 'heat-pump-vs-gas-by-state.csv'; a.click();
    if (window.gtag) gtag('event', 'hpgas_csv', {{ page_path: location.pathname }});
  }});
  // home tool
  function place() {{
    var v = $('hg-place').value, sName, key;
    if (v.indexOf('s:') === 0) {{ sName = v.slice(2); key = sName + '|state'; }}
    else {{ key = v.slice(2); var c = D.cities.filter(function (x) {{ return x.key === key; }})[0]; sName = c.state; }}
    var s = D.states.filter(function (x) {{ return x.name === sName; }})[0];
    return {{ state: s, key: key }};
  }}
  function fillRates() {{ var p = place(); $('hg-elec').value = p.state.elec.toFixed(2); $('hg-gas').value = p.state.gas.toFixed(2);
    var link = D.calc[p.state.name]; $('hg-rebate-note').innerHTML = link ? 'See what you qualify for with the <a href="' + link + '">' + p.state.name + ' rebate calculator</a>.' : 'Add up the rebates from your utility and state energy office.'; }}
  $('hg-place').addEventListener('change', fillRates); fillRates();
  function homeFor() {{ var h = home(), t = +$('hg-therms').value; if (t > 0) h.gasTherms = t; return h; }}
  $('hg-form').addEventListener('submit', function (ev) {{
    ev.preventDefault();
    var p = place(), C = D.CL[p.key], h = homeFor();
    var o = Object.assign({{}}, h, {{ elec: +$('hg-elec').value, gas: +$('hg-gas').value, gasFixed: +$('hg-fixed').value || 0, dropFixed: $('hg-drop').checked, elecEsc: +$('hg-eesc').value || 0, gasEsc: +$('hg-gesc').value || 0 }});
    var r = E.run(M, C, o), v = verdict(r.savings), qg = +$('hg-qgas').value, qh = +$('hg-qhp').value, rb = +$('hg-rebate').value || 0;
    var rows = E.tenYear(M, r, o), have = qg > 0 && qh > 0, extra = have ? qh - rb - qg : null, pb = have ? E.payback(rows, extra) : null;
    var head = r.savings > 50 ? 'The heat pump should cost about ' + money(r.savings) + ' a year less to run' : (r.savings < -50 ? 'Gas should cost about ' + money(-r.savings) + ' a year less to run' : 'Running costs are about the same');
    var sub = 'Your heat pump should deliver a seasonal COP of ' + r.seasonalCop.toFixed(2) + ' here. It needs ' + r.breakEvenCop.toFixed(2) + ' to match gas at these prices.' + (r.backupShare > 0.05 ? ' About ' + Math.round(r.backupShare * 100) + '% of its electricity is backup heat on the coldest hours, so ask about sizing.' : '');
    var h2 = '<div class="hg-verdict"><h2>' + head + '</h2><p>' + sub + '</p></div>';
    h2 += '<div class="hg-cards"><div class="hg-card"><span>Heat pump, per year</span><strong>' + money(r.hpCost) + '</strong></div><div class="hg-card"><span>Gas, per year' + (o.dropFixed && o.gasFixed ? ' (with connection charge)' : '') + '</span><strong>' + money(r.gasAllCost) + '</strong></div><div class="hg-card"><span>Heat pump saves</span><strong>' + money(r.savings) + '</strong></div><div class="hg-card"><span>Heat your home needs</span><strong>' + r.heatMMBtu.toFixed(0) + ' MMBtu</strong></div></div>';
    if (have) {{
      var line = extra <= 0 ? 'The heat pump costs ' + money(-extra) + ' less than the gas option after rebates, so you start ahead.' :
        (pb === null ? 'After rebates the heat pump costs ' + money(extra) + ' more up front, and at these prices the savings do not pay that back within 15 years.' : 'After rebates the heat pump costs ' + money(extra) + ' more up front. At these prices it pays that back in about ' + pb.toFixed(1) + ' years.');
      h2 += '<h3>Payback</h3><p>' + line + '</p>';
    }}
    h2 += '<h3>What changes the answer</h3><p>Yearly saving if the prices move. Green means the heat pump saves money.</p><table class="hg-sens"><thead><tr><th>Electricity \\\\ Gas</th><th>Gas -20%</th><th>Gas as entered</th><th>Gas +20%</th></tr></thead><tbody>';
    [0.8, 1, 1.2].forEach(function (e) {{
      h2 += '<tr><th>Electricity ' + (e === 1 ? 'as entered' : (e < 1 ? '-20%' : '+20%')) + '</th>';
      [0.8, 1, 1.2].forEach(function (g) {{ var x = E.run(M, C, Object.assign({{}}, o, {{ elec: o.elec * e, gas: o.gas * g }})).savings; h2 += '<td class="' + (x > 0 ? 'hg-pos' : 'hg-neg') + '">' + money(x) + '</td>'; }});
      h2 += '</tr>';
    }});
    h2 += '</tbody></table><p style="font-size:14px;color:var(--muted)">An estimate from state-level weather and the prices you entered. It does not include cooling. Ask your installer for the heat pump\\'s rated COP at 17&deg;F and 5&deg;F and for a written heat-load calculation.</p>';
    $('hg-out').innerHTML = h2; $('hg-out').hidden = false; $('hg-out').scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    if (window.gtag) gtag('event', 'hpgas_calc', {{ page_path: location.pathname, place: p.state.name, result: v[0], has_quote: have }});
  }});
  renderTable();
}})();
</script>"""


def main():
    trail = [("Home", "/"), ("Heat pump vs gas furnace cost by state", PATH)]
    lds = kit.ld_scripts([kit.article_ld(TITLE, DESC, READ, PATH, published=READ), kit.breadcrumb_ld(trail, home_slash=True), kit.faq_ld({"faq": FAQ})])
    hero = {"badge": "50 states + DC", "h1": "Heat Pump vs Gas Furnace: Yearly Cost by State",
            "lead": "Official 2026 energy prices and each state's winter weather, then your own home and quotes."}
    kit.write_page(PATH, TITLE, DESC, lds, navfooter.render_nav("", ""), kit.breadcrumb(trail), kit.hero(hero), None, DOC, navfooter.render_footer("", "", "", PATH), extra_css=CSS)
    print("built", PATH, len(states), "states", len(cities), "cities;", n_hp, "hp /", n_even, "even /", n_gas, "gas")


if __name__ == "__main__":
    main()
