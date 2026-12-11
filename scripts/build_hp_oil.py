#!/usr/bin/env python3
"""/heat-pump-vs-oil-propane-cost/: yearly heating cost, heat pump vs heating oil and propane furnace, by state (added 2026-12-08).

Same engine, weather and model as /heat-pump-vs-gas-cost-by-state/. Prices: EIA weekly residential heating oil and propane ($/gal, no taxes,
data/hp-vs-gas/eia-oil-propane.json from scripts/pull_eia_oil_propane.py) and EIA residential electricity. A state EIA does not report gets no fuel price (never filled).
Fuel price per gallon is turned into the engine's price per therm of fuel input with EIA's Btu per gallon. Furnace efficiency defaults are model assumptions, shown and adjustable.
Usage: python3 scripts/build_hp_oil.py, then the restamp and post_steps for this page."""
import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_canonical_nav_footer as navfooter  # noqa: E402
import page_kit as kit  # noqa: E402
import build_hp_gas_tool as US  # noqa: E402

e = html.escape
PATH = "/heat-pump-vs-oil-propane-cost/"
TITLE = "Heat Pump vs Oil and Propane Heat: Yearly Cost"
DESC = "Compare a heat pump with a heating oil or propane furnace in your state: yearly fuel and electric cost, using EIA's latest weekly prices."
M, CL, ENGINE, DEFAULT, READ, CSS = US.M, US.CL, US.ENGINE, US.DEFAULT, US.READ, US.CSS
P = json.loads((ROOT / "data/hp-vs-gas/eia-oil-propane.json").read_text())
BTU = P["btu_per_gallon"]
OIL, PROP = P["heating_oil"], P["propane"]
AFUE = {"oil": 83, "propane": 90}  # model assumptions, adjustable on the page
OIL_US, PROP_US = OIL["U.S. Average"], PROP["U.S. Average"]
WEEK = P["week_of"]["heating_oil"]


def per_therm(price, fuel):
    return price / (BTU[fuel] / M["btu_per_therm"])


places = []
for s in US.states:
    places.append({"name": s["name"], "ab": s["ab"], "elec": s["elec"], "key": s["key"], "oil": OIL.get(s["name"]), "prop": PROP.get(s["name"])})

rows_in = []
for s in places:
    base = dict(DEFAULT, elec=s["elec"])
    rows_in.append({"key": s["key"], "o": dict(base, gas=0.0001, afue=AFUE["oil"])})
    if s["oil"]:
        rows_in.append({"key": s["key"], "o": dict(base, gas=per_therm(s["oil"], "heating_oil"), afue=AFUE["oil"]), "tag": "oil", "name": s["name"]})
    if s["prop"]:
        rows_in.append({"key": s["key"], "o": dict(base, gas=per_therm(s["prop"], "propane"), afue=AFUE["propane"]), "tag": "prop", "name": s["name"]})
js = "const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(p.rows.map(r=>E.run(p.M,p.CL[r.key],r.o))))"
res = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps({"M": M, "CL": CL, "rows": rows_in}), capture_output=True, text=True, check=True).stdout)
# the first row per place is the electric-only run (heat pump kWh); fuel runs follow
it = iter(res)
cur = None
for r_in, r in zip(rows_in, res):
    if "tag" not in r_in:
        cur = next(s for s in places if s["key"] == r_in["key"]); cur["r"] = r
    else:
        cur["g_" + r_in["tag"]] = r
heated = [s for s in places if not s["r"]["noHeat"]]


def money(v):
    return ("-" if v < 0 else "") + "${:,.0f}".format(abs(v))


def cell(s, tag):
    g = s.get("g_" + tag)
    if s["r"]["noHeat"] or not g:
        return "<td>n/a</td><td>n/a</td>"
    return f"<td>{money(g['gasCost'])}</td><td>{money(g['gasCost'] - s['r']['hpCost'])}</td>"


def row(s):
    price = lambda v: f"${v:.2f}" if v else "n/a"
    if s["r"]["noHeat"]:
        return f'<tr><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>&ndash;</td><td>{price(s["oil"])}</td><td>&ndash;</td><td>&ndash;</td><td>{price(s["prop"])}</td><td>&ndash;</td><td>&ndash;</td></tr>'
    return (f'<tr><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>{money(s["r"]["hpCost"])}</td><td>{price(s["oil"])}</td>{cell(s, "oil")}<td>{price(s["prop"])}</td>{cell(s, "prop")}</tr>')


oil_rows = [s for s in heated if s.get("g_oil")]
prop_rows = [s for s in heated if s.get("g_prop")]
n_oil_win = sum(1 for s in oil_rows if s["g_oil"]["gasCost"] > s["r"]["hpCost"])
n_prop_win = sum(1 for s in prop_rows if s["g_prop"]["gasCost"] > s["r"]["hpCost"])
top_oil = max(oil_rows, key=lambda s: s["g_oil"]["gasCost"] - s["r"]["hpCost"])
ex = next(s for s in places if s["name"] == "Massachusetts")
ex_mn = next(s for s in places if s["name"] == "Minnesota")
no_oil = sorted(s["name"] for s in places if not s["oil"])
no_prop = sorted(s["name"] for s in places if not s["prop"])

page_data = {"M": M, "places": [{k: s[k] for k in ("name", "elec", "key", "oil", "prop")} for s in places], "CL": {s["key"]: CL[s["key"]] for s in places},
             "default": DEFAULT, "btu": BTU, "afue": AFUE, "us": {"oil": OIL_US, "prop": PROP_US}}
data_js = json.dumps(page_data, separators=(",", ":")).replace("</", "<\\/")
size_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["size"] else ""}>{v}</option>' for k, v in M["sizes"].items())
ins_label = {"leaky": "Drafty or poorly insulated", "average": "About average", "tight": "Well insulated and sealed"}
ins_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["insulation"] else ""}>{ins_label[k]}</option>' for k in M["insulation"])
qual_chips = "".join(f'<button type="button" class="hg-chip{" active" if k == M["default"]["quality"] else ""}" data-quality="{k}">{e(v["label"])}</button>' for k, v in M["quality"].items())
place_opts = "".join(f'<option value="{i}">{e(s["name"])}</option>' for i, s in enumerate(places))
table_rows = "".join(row(s) for s in sorted(places, key=lambda s: s["name"]))

FAQ = [
    ("Is a heat pump cheaper to run than heating oil?",
     f"At EIA's {WEEK} prices and our default home (2,000 square feet, average insulation, typical cold-climate heat pump, 83% efficient oil furnace), the heat pump costs less to run than oil in {n_oil_win} of the {len(oil_rows)} states where EIA reports a heating oil price. "
     f"The gap is biggest in {top_oil['name']}, about {money(top_oil['g_oil']['gasCost'] - top_oil['r']['hpCost'])} a year. Change the home in the controls to see your own case."),
    ("Is a heat pump cheaper to run than propane?",
     f"At the same prices, the heat pump costs less to run than a 90% efficient propane furnace in {n_prop_win} of the {len(prop_rows)} states where EIA reports a propane price. Propane is much cheaper per gallon than heating oil, but it holds less heat per gallon, so the gap is smaller."),
    ("Where do the fuel prices come from?",
     f"From the U.S. Energy Information Administration's weekly Heating Oil and Propane Update: average residential price in dollars per gallon, excluding taxes, for the week of {WEEK}. EIA reports only some states, and only during the heating season (October to March). "
     "States EIA does not report show n/a. Your local dealer's price will differ, so type it into the estimator."),
    ("How do you compare a gallon of oil with a kWh?",
     f"We use EIA's heat content: {BTU['heating_oil']:,} Btu in a gallon of heating oil and {BTU['propane']:,} Btu in a gallon of propane. We turn the price per gallon into a price per unit of fuel heat, and then account for the furnace's efficiency. The furnace efficiencies ({AFUE['oil']}% for oil, {AFUE['propane']}% for propane) are our modelling assumptions. You can change them."),
    ("Do the numbers include the cost of the heat pump or rebates?",
     "No. This page compares running costs only. The price of the heat pump, rebates and the cost of removing an oil tank change how soon it pays back. Use the rebate calculator for your region to see the rebates."),
    ("What if I have baseboard heat or a wood stove?",
     "This page covers oil and propane furnaces and boilers. We have not built the baseboard or wood comparison."),
]

DOC = f"""<p>If you heat with oil or propane, the price of a gallon decides your winter bill, and it moves every week. EIA's latest prices ({WEEK}) put the U.S. average at <strong>${OIL_US:.2f} a gallon for heating oil</strong> and <strong>${PROP_US:.2f} for propane</strong>, before taxes. We turned those prices, your state's electricity rate and its winter weather into a yearly cost for a heat pump and for a furnace that burns each fuel.</p>
<div class="hg-kpis" aria-label="Key findings">
<div class="hg-kpi"><span>Heat pump cheaper than oil</span><strong>{n_oil_win} of {len(oil_rows)}</strong><small>states where EIA reports an oil price</small></div>
<div class="hg-kpi"><span>Heat pump cheaper than propane</span><strong>{n_prop_win} of {len(prop_rows)}</strong><small>states where EIA reports a propane price</small></div>
<div class="hg-kpi"><span>Biggest saving against oil</span><strong>{e(top_oil["name"])}</strong><small>{money(top_oil["g_oil"]["gasCost"] - top_oil["r"]["hpCost"])} a year at the default home</small></div>
<div class="hg-kpi"><span>EIA prices, week of</span><strong>{WEEK}</strong><small>oil ${OIL_US:.2f}, propane ${PROP_US:.2f} a gallon, before taxes</small></div>
</div>
<p>Two examples at the default home: in {ex["name"]} a heat pump costs about {money(ex["r"]["hpCost"])} a year to run, an oil furnace about {money(ex["g_oil"]["gasCost"])}, and a propane furnace about {money(ex["g_prop"]["gasCost"])} at EIA's prices. In {ex_mn["name"]}, with colder weather, it is {money(ex_mn["r"]["hpCost"])} for the heat pump against {money(ex_mn["g_oil"]["gasCost"])} for oil and {money(ex_mn["g_prop"]["gasCost"])} for propane.</p>
<h2 id="explorer">Yearly cost by state: heat pump, oil and propane</h2>
<p>Change the home and every row updates. The last column in each fuel block is how much more the furnace costs you than the heat pump each year. A negative number means the heat pump costs more to run.</p>
<div class="hg-box"><div class="hg-grid">
<div><label for="hg-size">Home size</label><select id="hg-size">{size_opts}</select></div>
<div><label for="hg-ins">Insulation</label><select id="hg-ins">{ins_opts}</select></div>
<div class="hg-wide"><span class="hg-label">Heat pump</span><div class="hg-chips" id="hg-qual" role="group" aria-label="Heat pump efficiency">{qual_chips}</div></div>
<div><label for="hg-afue-oil">Oil furnace efficiency: <strong id="hg-afue-oil-out">{AFUE["oil"]}%</strong></label><input id="hg-afue-oil" type="range" min="60" max="98" step="1" value="{AFUE["oil"]}" style="width:100%"></div>
<div><label for="hg-afue-prop">Propane furnace efficiency: <strong id="hg-afue-prop-out">{AFUE["propane"]}%</strong></label><input id="hg-afue-prop" type="range" min="60" max="98" step="1" value="{AFUE["propane"]}" style="width:100%"></div>
</div></div>
<div class="hg-toolbar"><div><input id="hg-search" type="search" placeholder="Search a state" aria-label="Search a state"> <select id="hg-sort" aria-label="Sort"><option value="name">Sort: name</option><option value="oil" selected>Sort: saving against oil</option><option value="prop">Sort: saving against propane</option></select></div></div>
<div class="hg-wrap" tabindex="0" role="region" aria-label="Heat pump, oil and propane yearly cost by state"><table class="hg-table"><thead><tr><th scope="col">State</th><th scope="col">Electricity &cent;/kWh</th><th scope="col">Heat pump a year</th><th scope="col">Oil $/gal</th><th scope="col">Oil furnace a year</th><th scope="col">Oil costs more by</th><th scope="col">Propane $/gal</th><th scope="col">Propane furnace a year</th><th scope="col">Propane costs more by</th></tr></thead><tbody id="hg-body">{table_rows}</tbody></table></div>
<p style="font-size:14px;color:var(--muted)">n/a: EIA does not report that fuel for that state. EIA reports a heating oil price for {len(oil_rows)} of the {len(places)} places here and a propane price for {len(prop_rows)}; we do not fill the rest from other sources. Use the estimator below with your dealer's price.</p>
<h2 id="your-case">Estimate your own case</h2>
<form class="hg-box" id="hg-form"><div class="hg-grid">
<div class="hg-wide" style="grid-column:1/-1"><label for="hg-place">Where is the home?</label><select id="hg-place">{place_opts}</select></div>
<div><label for="hg-fuel">What do you burn now?</label><select id="hg-fuel"><option value="oil">Heating oil</option><option value="prop">Propane</option></select></div>
<div><label for="hg-gal">Gallons you burn a year (optional)</label><input id="hg-gal" type="number" min="0" step="10" placeholder="Leave blank to estimate"><small>From your dealer's delivery slips.</small></div>
<div><label for="hg-price">Price you pay, $ a gallon</label><input id="hg-price" type="number" min="0.5" max="15" step="0.01"><small id="hg-price-note"></small></div>
<div><label for="hg-elec">Electricity price, &cent;/kWh</label><input id="hg-elec" type="number" min="1" max="100" step="0.01"></div>
</div><button class="hg-btn" type="submit">Compare my costs</button></form>
<div class="hg-out" id="hg-out" hidden aria-live="polite"></div>
<h2 id="method">How we worked it out</h2>
<p>This page uses the same model as our <a href="/heat-pump-vs-gas-cost-by-state/">heat pump vs gas cost by state</a> page. For each state we count the hours at every outdoor temperature in a typical year (hourly weather for a representative city, 2020 to 2024), work out the heat the home needs, and divide by a heat pump COP that falls as it gets colder, with electric backup in the coldest hours. For the furnace we divide the same heat by its efficiency and by the fuel's heat content ({BTU["heating_oil"]:,} Btu a gallon for heating oil and {BTU["propane"]:,} for propane, from <a href="{P["btu_source"]}" rel="noopener" target="_blank">EIA</a>). Prices are EIA's <a href="{P["source"]}" rel="noopener" target="_blank">Heating Oil and Propane Update</a> for the week of {WEEK}, read {P["read_on"]}, and EIA residential electricity ({e(US.R["electricity"]["period"])}). EIA posts a new week of prices each Monday from October to March, and this page shows the latest week we have loaded. Heating oil and propane prices change every week and spike in cold snaps, so treat these as a snapshot.</p>
<h2 id="faq">Common questions</h2>
{kit.faq({"faq": FAQ})}
<p style="font-size:14px;">By <a href="/author/sam-menard/">Sam Menard</a>. See also: <a href="/heat-pump-vs-gas-cost-by-state/">heat pump vs gas furnace cost by state</a>, <a href="/heat-pump-electric-bill-increase/">how much a heat pump raises your electric bill</a> and <a href="/calculator/">all our calculators</a>.</p>
<script>{ENGINE}</script>
<script type="application/json" id="hg-data">{data_js}</script>
<script>
(function () {{
  var D = JSON.parse(document.getElementById('hg-data').textContent), M = D.M, E = window.HPGAS;
  var $ = function (id) {{ return document.getElementById(id); }};
  var money = function (v) {{ return (v < 0 ? '-' : '') + '$' + Math.round(Math.abs(v)).toLocaleString('en-US'); }};
  var st = {{ quality: M.default.quality }};
  var FUEL = {{ oil: 'heating_oil', prop: 'propane' }};
  function pt(price, f) {{ return price / (D.btu[FUEL[f]] / M.btu_per_therm); }}
  function home(f) {{ return {{ sqft: +$('hg-size').value, insulation: $('hg-ins').value, quality: st.quality, afue: +$(f === 'oil' ? 'hg-afue-oil' : 'hg-afue-prop').value, gasFixed: 0, dropFixed: false }}; }}
  function run(s, f) {{ var h = home(f); return E.run(M, D.CL[s.key], Object.assign({{}}, h, {{ elec: s.elec, gas: s[f] ? pt(s[f], f) : 0.0001 }})); }}
  function renderTable() {{
    var q = $('hg-search').value.toLowerCase(), sort = $('hg-sort').value;
    var rows = D.places.filter(function (s) {{ return !q || s.name.toLowerCase().indexOf(q) > -1; }}).map(function (s) {{
      var hp = run(s, 'oil'), o = s.oil ? run(s, 'oil') : null, p = s.prop ? run(s, 'prop') : null;
      return {{ s: s, hp: hp, o: o, p: p, so: o ? o.gasCost - hp.hpCost : -1e9, sp: p ? p.gasCost - hp.hpCost : -1e9 }}; }});
    rows.sort(function (a, b) {{ return sort === 'name' ? a.s.name.localeCompare(b.s.name) : sort === 'prop' ? b.sp - a.sp : b.so - a.so; }});
    $('hg-body').innerHTML = rows.map(function (r) {{
      var pr = function (v) {{ return v ? '$' + v.toFixed(2) : 'n/a'; }};
      if (r.hp.noHeat) return '<tr><th scope="row">' + r.s.name + '</th><td>' + r.s.elec.toFixed(2) + '</td><td>&ndash;</td><td>' + pr(r.s.oil) + '</td><td>&ndash;</td><td>&ndash;</td><td>' + pr(r.s.prop) + '</td><td>&ndash;</td><td>&ndash;</td></tr>';
      return '<tr><th scope="row">' + r.s.name + '</th><td>' + r.s.elec.toFixed(2) + '</td><td>' + money(r.hp.hpCost) + '</td><td>' + pr(r.s.oil) + '</td>' + (r.o ? '<td>' + money(r.o.gasCost) + '</td><td>' + money(r.so) + '</td>' : '<td>n/a</td><td>n/a</td>') + '<td>' + pr(r.s.prop) + '</td>' + (r.p ? '<td>' + money(r.p.gasCost) + '</td><td>' + money(r.sp) + '</td>' : '<td>n/a</td><td>n/a</td>'); }}).join('');
  }}
  ['hg-size', 'hg-ins', 'hg-search', 'hg-sort'].forEach(function (id) {{ $(id).addEventListener('input', renderTable); }});
  ['oil', 'prop'].forEach(function (f) {{ var id = 'hg-afue-' + f; $(id).addEventListener('input', function () {{ $(id + '-out').textContent = this.value + '%'; renderTable(); }}); }});
  document.querySelectorAll('#hg-qual .hg-chip').forEach(function (b) {{ b.addEventListener('click', function () {{ st.quality = b.dataset.quality; document.querySelectorAll('#hg-qual .hg-chip').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  function place() {{ return D.places[+$('hg-place').value]; }}
  function fill() {{ var p = place(), f = $('hg-fuel').value; $('hg-elec').value = p.elec.toFixed(2);
    var v = p[f] || D.us[f]; $('hg-price').value = v.toFixed(2);
    $('hg-price-note').textContent = p[f] ? 'EIA price for ' + p.name + '. Use your dealer\\'s price.' : 'EIA does not report ' + p.name + ' for this fuel, so this is the U.S. average. Use your dealer\\'s price.'; }}
  $('hg-place').addEventListener('change', fill); $('hg-fuel').addEventListener('change', fill); fill();
  $('hg-form').addEventListener('submit', function (ev) {{
    ev.preventDefault();
    var p = place(), f = $('hg-fuel').value, h = home(f), gal = +$('hg-gal').value;
    if (gal > 0) h.gasTherms = gal * D.btu[FUEL[f]] / M.btu_per_therm;
    var elec = +$('hg-elec').value, price = +$('hg-price').value;
    var r = E.run(M, D.CL[p.key], Object.assign({{}}, h, {{ elec: elec, gas: pt(price, f) }}));
    if (r.noHeat) {{ $('hg-out').innerHTML = '<div class="hg-verdict"><h2>Very little heating here</h2><p>This place needs so little heat that the fuel you burn is small either way.</p></div>'; $('hg-out').hidden = false; return; }}
    var diff = r.gasCost - r.hpCost, name = f === 'oil' ? 'heating oil' : 'propane', gals = r.therms * M.btu_per_therm / D.btu[FUEL[f]];
    var out = '<div class="hg-verdict"><h2>' + (diff > 0 ? 'The heat pump should cost about ' + money(diff) + ' a year less to run' : 'The ' + name + ' furnace should cost about ' + money(-diff) + ' a year less to run') + '</h2><p>At ' + elec.toFixed(2) + '&cent; a kWh and $' + price.toFixed(2) + ' a gallon, a heat pump uses about ' + Math.round(r.kwh).toLocaleString('en-US') + ' kWh (' + money(r.hpCost) + '). Your furnace burns about ' + Math.round(gals).toLocaleString('en-US') + ' gallons of ' + name + ' (' + money(r.gasCost) + ').</p></div>';
    out += '<p style="font-size:14px;color:var(--muted)">An estimate from the weather for ' + p.name + '. It does not include the cost of the heat pump, rebates, or removing an oil tank.</p>';
    $('hg-out').innerHTML = out; $('hg-out').hidden = false; $('hg-out').scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    if (window.gtag) gtag('event', 'hpoil_calc', {{ page_path: location.pathname, place: p.name, fuel: f }});
  }});
  renderTable();
}})();
</script>"""


def main():
    trail = [("Home", "/"), ("Heat pump vs oil and propane cost", PATH)]
    lds = kit.ld_scripts([kit.article_ld(TITLE, DESC, READ, PATH, published=READ), kit.breadcrumb_ld(trail, home_slash=True), kit.faq_ld({"faq": FAQ})])
    hero = {"badge": "Oil and propane homes", "h1": "Heat Pump vs Oil and Propane Heat: Yearly Cost",
            "lead": "What a heat pump, a heating oil furnace and a propane furnace cost to run in your state, at EIA's latest prices."}
    kit.write_page(PATH, TITLE, DESC, lds, navfooter.render_nav("", ""), kit.breadcrumb(trail), kit.hero(hero), None, DOC, navfooter.render_footer("", "", "", PATH), extra_css=CSS)
    print("built", PATH, "oil wins", n_oil_win, "/", len(oil_rows), "prop", n_prop_win, "/", len(prop_rows), "top", top_oil["name"])


if __name__ == "__main__":
    main()
