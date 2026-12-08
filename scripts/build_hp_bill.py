#!/usr/bin/env python3
"""/heat-pump-electric-bill-increase/: how much a heat pump adds to the electric bill, 50 states + DC and five provinces (added 2026-12-08).

Same inputs and engine as /heat-pump-vs-gas-cost-by-state/ and /ca/heat-pump-vs-gas-cost-by-province/ (EIA and utility rates, hourly winter weather, the
COP-by-temperature model in data/hp-vs-gas/model.json, _partials/hp-gas-engine.js), read from the other angle: kWh added, dollars added, the gas you stop buying.
Importing build_hp_gas_tool gives the shared rates, weather, CSS and engine without writing that page (its main() is guarded).
Usage: python3 scripts/build_hp_bill.py, then the restamp and post_steps for this page."""
import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_canonical_nav_footer as navfooter  # noqa: E402
import page_kit as kit  # noqa: E402
import build_hp_gas_tool as US  # noqa: E402  (shared data and CSS; does not write its page)

e = html.escape
PATH = "/heat-pump-electric-bill-increase/"
TITLE = "How Much Will a Heat Pump Raise Your Electric Bill?"
DESC = "A heat pump adds kWh and dollars to your electric bill, and takes the gas bill away. See the yearly and monthly increase in every state and five provinces."
M, CL, ENGINE, DEFAULT, READ, CSS = US.M, US.CL, US.ENGINE, US.DEFAULT, US.READ, US.CSS
CA = json.loads((ROOT / "data/hp-vs-gas/ca-rates.json").read_text())
TH = 1 / CA["gj_per_therm_inverse"]

places = []
for s in US.states:
    places.append({"name": s["name"], "country": "United States", "ab": s["ab"], "elec": s["elec"], "gas": s["gas"], "key": s["key"]})
for p in CA["provinces"]:
    places.append({"name": p["name"], "country": "Canada", "ab": p["ab"], "elec": p["elec"]["cents"], "gas": round(p["gas"]["per_gj"] * TH, 4), "key": p["rep"]})

payload = {"M": M, "CL": CL, "rows": [{"key": s["key"], "o": dict(DEFAULT, elec=s["elec"], gas=s["gas"])} for s in places]}
js = "const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(p.rows.map(r=>E.run(p.M,p.CL[r.key],r.o))))"
res = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps(payload), capture_output=True, text=True, check=True).stdout)
for s, r in zip(places, res):
    s["r"] = r
heated = [s for s in places if not s["r"]["noHeat"]]


def money(v):
    return ("-" if v < 0 else "") + "${:,.0f}".format(abs(v))


def num(v):
    return "{:,.0f}".format(v)


def row(s):
    r = s["r"]
    if r["noHeat"]:
        return (f'<tr data-country="{s["country"]}"><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td></tr>')
    net = r["hpCost"] - r["gasCost"]
    return (f'<tr data-country="{s["country"]}"><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>{num(r["kwh"])}</td><td>{money(r["hpCost"])}</td>'
            f'<td>{money(r["hpCost"] / 12)}</td><td>{money(r["gasCost"])}</td><td>{money(net)}</td></tr>')


ordered = sorted(places, key=lambda s: s["name"])
hi, lo = max(heated, key=lambda s: s["r"]["hpCost"]), min(heated, key=lambda s: s["r"]["hpCost"])
us_h = [s for s in heated if s["country"] == "United States"]
us_avg_m = sum(s["r"]["hpCost"] for s in us_h) / len(us_h) / 12
us_avg_kwh = sum(s["r"]["kwh"] for s in us_h) / len(us_h)
ex = next(s for s in places if s["name"] == "Massachusetts")
ex_tx = next(s for s in places if s["name"] == "Texas")
ex_mn = next(s for s in places if s["name"] == "Minnesota")

page_data = {"M": M, "places": [{k: s[k] for k in ("name", "country", "ab", "elec", "gas", "key")} for s in places],
             "CL": {s["key"]: CL[s["key"]] for s in places}, "default": DEFAULT}
data_js = json.dumps(page_data, separators=(",", ":")).replace("</", "<\\/")

size_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["size"] else ""}>{v}</option>' for k, v in M["sizes"].items())
ins_label = {"leaky": "Drafty or poorly insulated", "average": "About average", "tight": "Well insulated and sealed"}
ins_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["insulation"] else ""}>{ins_label[k]}</option>' for k in M["insulation"])
qual_chips = "".join(f'<button type="button" class="hg-chip{" active" if k == M["default"]["quality"] else ""}" data-quality="{k}">{e(v["label"])}</button>' for k, v in M["quality"].items())
place_opts = ('<optgroup label="United States">' + "".join(f'<option value="{i}">{e(s["name"])}</option>' for i, s in enumerate(places) if s["country"] == "United States") + "</optgroup>"
              + '<optgroup label="Canada">' + "".join(f'<option value="{i}">{e(s["name"])}</option>' for i, s in enumerate(places) if s["country"] == "Canada") + "</optgroup>")
tabs = "".join(f'<button type="button" class="hg-tab{" active" if t == "All" else ""}" data-country="{t}">{t}</button>' for t in ("All", "United States", "Canada"))
table_rows = "".join(row(s) for s in ordered)
sources = ('<a href="{0}" rel="noopener" target="_blank">EIA Electric Power Monthly, table 5.6.B</a>, <a href="{1}" rel="noopener" target="_blank">EIA natural gas prices</a>, and the utility pages listed on '
           '<a href="/ca/heat-pump-vs-gas-cost-by-province/">the province tool</a>').format(US.R["electricity"]["source"], US.R["gas"]["source"])

FAQ = [
    ("How much will a heat pump raise my electric bill?",
     f"For a 2,000 square foot home with average insulation and a typical cold-climate heat pump, our model adds about {num(us_avg_kwh)} kWh a year in the average U.S. state, or roughly {money(us_avg_m)} a month averaged over the year. "
     f"It ranges from about {money(lo['r']['hpCost'] / 12)} a month in {lo['name']} to about {money(hi['r']['hpCost'] / 12)} a month in {hi['name']}. The increase comes with a smaller or gone gas, oil or propane bill, so the number that matters is the net change in what you pay to heat."),
    ("Why is the increase bigger in winter?",
     "Almost all of the heating happens in the cold months, so the extra kWh are not spread evenly. The table shows the yearly total and the average month. Your January bill goes up by much more than the average, and your summer bills do not go up at all."),
    ("Does a heat pump use less electricity than electric baseboard heat?",
     "Yes. Baseboard heaters turn each kWh into one kWh of heat. A heat pump moves heat and delivers about two to four units of heat for each kWh, so a home that switches from baseboard to a heat pump can use far fewer kWh. This page measures the kWh a heat pump uses for heating. To find the saving over baseboard, compare it with your own winter kWh."),
    ("How do you work out the extra kWh?",
     f"We take the hours at each outdoor temperature in a typical year for a representative city in each state or province, work out how much heat the home needs at each temperature, and divide by the heat pump's COP at that temperature. COP is the heat delivered per unit of electricity, and our curve falls from {M['cop_curve_f'][-1][1]:.1f} at 60°F to {M['cop_curve_f'][0][1]:.1f} at -15°F, where the model switches to electric backup heat. The curve is our modelling assumption for a typical cold-climate unit, not one maker's data sheet."),
    ("Does this include air conditioning?",
     "No. A heat pump that also cools can change the summer part of your bill. This page counts heating only, so use your own bills to judge the summer."),
    ("Will a heat pump make my panel or service too small?",
     "That depends on the home and on the unit, and we have not verified a general rule, so we do not give one. Ask your installer for a load calculation and a written answer about your electrical panel before you sign."),
]

DOC = f"""<p>A heat pump runs on electricity, so your electric bill goes up when you install one. At the same time the gas, oil or propane you used for heating goes down or disappears. In the average U.S. state our model adds about <strong>{num(us_avg_kwh)} kWh a year</strong> to the bill of a 2,000 square foot home, which is about <strong>{money(us_avg_m)} a month</strong> averaged over the year. Where you live changes that a lot, because the price of a kWh and the length of the cold season both change.</p>
<div class="hg-kpis" aria-label="Key findings">
<div class="hg-kpi"><span>Average U.S. state, extra kWh a year</span><strong>{num(us_avg_kwh)}</strong><small>2,000 sq ft, average insulation, typical cold-climate unit</small></div>
<div class="hg-kpi"><span>Average U.S. state, extra a month</span><strong>{money(us_avg_m)}</strong><small>averaged over 12 months; winter months are higher</small></div>
<div class="hg-kpi"><span>Smallest increase</span><strong>{e(lo["name"])}</strong><small>{money(lo["r"]["hpCost"] / 12)} a month on average</small></div>
<div class="hg-kpi"><span>Largest increase</span><strong>{e(hi["name"])}</strong><small>{money(hi["r"]["hpCost"] / 12)} a month on average</small></div>
</div>
<p>Two examples from the table, at the default home: in {ex["name"]} the heat pump adds {num(ex["r"]["kwh"])} kWh and {money(ex["r"]["hpCost"])} a year at {ex["elec"]:.2f}&cent; a kWh. In {ex_tx["name"]}, with a much shorter heating season, it adds {num(ex_tx["r"]["kwh"])} kWh and {money(ex_tx["r"]["hpCost"])} a year. In {ex_mn["name"]} it adds {num(ex_mn["r"]["kwh"])} kWh and {money(ex_mn["r"]["hpCost"])}. The last column of the table subtracts the gas you stop buying, which is what most households care about.</p>
<h2 id="explorer">Electric bill increase by state and province</h2>
<p>Change the home or the heat pump and every row updates. The gas column counts only the price per therm of the gas you stop buying. It does not include the monthly connection charge.</p>
<div class="hg-box">
<div class="hg-grid">
<div><label for="hg-size">Home size</label><select id="hg-size">{size_opts}</select></div>
<div><label for="hg-ins">Insulation</label><select id="hg-ins">{ins_opts}</select></div>
<div class="hg-wide"><span class="hg-label">Heat pump</span><div class="hg-chips" id="hg-qual" role="group" aria-label="Heat pump efficiency">{qual_chips}</div></div>
<div><label for="hg-afue">Gas furnace you replace: <strong id="hg-afue-out">{M["default"]["afue"]}%</strong> efficient</label><input id="hg-afue" type="range" min="78" max="98" step="1" value="{M["default"]["afue"]}" style="width:100%"></div>
</div>
</div>
<div class="hg-toolbar"><div class="hg-tabs" role="group" aria-label="Filter by country">{tabs}</div>
<div><input id="hg-search" type="search" placeholder="Search a state or province" aria-label="Search a state or province"> <select id="hg-sort" aria-label="Sort"><option value="name">Sort: name</option><option value="kwh">Sort: extra kWh</option><option value="month" selected>Sort: extra a month</option><option value="net">Sort: net change</option></select></div></div>
<div class="hg-wrap" tabindex="0" role="region" aria-label="Electric bill increase by state and province"><table class="hg-table"><thead><tr><th scope="col">Place</th><th scope="col">Electricity &cent;/kWh</th><th scope="col">Extra kWh a year</th><th scope="col">Extra electric a year</th><th scope="col">Extra electric a month (average)</th><th scope="col">Gas you stop buying a year</th><th scope="col">Net change a year</th></tr></thead><tbody id="hg-body">{table_rows}</tbody></table></div>
<p style="font-size:14px;color:var(--muted)">U.S. rates: U.S. Energy Information Administration, residential electricity ({e(US.R["electricity"]["period"])}) and residential natural gas ({e(US.R["gas"]["period"])}), read {READ}. Canadian rates are the utility prices on <a href="/ca/heat-pump-vs-gas-cost-by-province/">our province tool</a>. A negative net change means you pay less in total. Canadian dollars for Canada.</p>
<h2 id="your-bill">Estimate your own bill</h2>
<p>Pick where you live and type what you use now. We add the heat pump's kWh to it.</p>
<form class="hg-box" id="hg-form">
<div class="hg-grid">
<div class="hg-wide" style="grid-column:1/-1"><label for="hg-place">Where is the home?</label><select id="hg-place">{place_opts}</select></div>
<div><label for="hg-kwh">Your electricity use now, kWh a month</label><input id="hg-kwh" type="number" min="0" step="10" value="900"><small>The average of your last 12 bills. It is on every bill.</small></div>
<div><label for="hg-elec">Electricity price, &cent;/kWh</label><input id="hg-elec" type="number" min="1" max="100" step="0.01"><small>Your bill's total charge divided by kWh used.</small></div>
<div><label for="hg-therms">Gas you use for heating, therms a year (optional)</label><input id="hg-therms" type="number" min="0" step="10" placeholder="Leave blank to estimate"><small>Winter gas use minus summer use, times the months. Oil and propane homes can leave this blank.</small></div>
<div><label for="hg-gas">Gas price, $/therm</label><input id="hg-gas" type="number" min="0.1" max="10" step="0.01"></div>
</div>
<button class="hg-btn" type="submit">Show my new bill</button>
</form>
<div class="hg-out" id="hg-out" hidden aria-live="polite"></div>
<h2 id="lower">What lowers the increase</h2>
<ul><li><strong>A better insulated home.</strong> Less heat needed means fewer kWh. Change the insulation in the controls above to see how much.</li>
<li><strong>An efficient unit.</strong> A top-efficiency heat pump uses fewer kWh than one that only meets the cold-climate minimum.</li>
<li><strong>Rebates and a lower upfront price.</strong> They do not change the kWh, but they change how soon the savings pay back. Use the <a href="/calculator/">rebate calculator for your region</a>.</li>
<li><strong>The price of a kWh.</strong> Ask your utility whether it has a lower winter rate or a heat pump rate. We have not checked each utility, so confirm it on your utility's own page.</li></ul>
<h2 id="method">How we worked it out</h2>
<p>This page uses the same model as our <a href="/heat-pump-vs-gas-cost-by-state/">heat pump vs gas cost by state</a> and <a href="/ca/heat-pump-vs-gas-cost-by-province/">by province</a> pages. For each place we count the hours at every outdoor temperature in a typical year (hourly weather for a representative city, 2020 to 2024). The home needs heat in proportion to how far the outdoor temperature falls below 60&deg;F. A heat pump delivers that heat at a COP that falls as it gets colder, and in the coldest hours electric backup heat covers what the heat pump cannot. The kWh in the table are the sum over the year. These are estimates for a default home, not a quote.</p>
<h2 id="faq">Common questions</h2>
{kit.faq({"faq": FAQ})}
<p style="font-size:14px;">By <a href="/author/sam-menard/">Sam Menard</a>. Sources, read {READ}: {sources}. See also: <a href="/heat-pump-vs-gas-cost-by-state/">heat pump vs gas furnace cost by state</a> and <a href="/calculator/">all our calculators</a>.</p>
<script>{ENGINE}</script>
<script type="application/json" id="hg-data">{data_js}</script>
<script>
(function () {{
  var D = JSON.parse(document.getElementById('hg-data').textContent), M = D.M, E = window.HPGAS;
  var $ = function (id) {{ return document.getElementById(id); }};
  var money = function (v) {{ return (v < 0 ? '-' : '') + '$' + Math.round(Math.abs(v)).toLocaleString('en-US'); }};
  var num = function (v) {{ return Math.round(v).toLocaleString('en-US'); }};
  var st = {{ quality: M.default.quality, country: 'All' }};
  function home() {{ return {{ sqft: +$('hg-size').value, insulation: $('hg-ins').value, quality: st.quality, afue: +$('hg-afue').value, gasFixed: 0, dropFixed: false }}; }}
  function compute() {{ var h = home(); return D.places.map(function (s) {{ return Object.assign({{}}, s, {{ r: E.run(M, D.CL[s.key], Object.assign({{}}, h, {{ elec: s.elec, gas: s.gas }})) }}); }}); }}
  function renderTable() {{
    var rows = compute(), q = $('hg-search').value.toLowerCase(), sort = $('hg-sort').value;
    var f = rows.filter(function (s) {{ return (st.country === 'All' || s.country === st.country) && (!q || s.name.toLowerCase().indexOf(q) > -1); }});
    f.sort(function (a, b) {{ return sort === 'name' ? a.name.localeCompare(b.name) : sort === 'kwh' ? b.r.kwh - a.r.kwh : sort === 'net' ? (a.r.hpCost - a.r.gasCost) - (b.r.hpCost - b.r.gasCost) : b.r.hpCost - a.r.hpCost; }});
    $('hg-body').innerHTML = f.map(function (s) {{ var r = s.r;
      if (r.noHeat) return '<tr><th scope="row">' + s.name + '</th><td>' + s.elec.toFixed(2) + '</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td></tr>';
      return '<tr><th scope="row">' + s.name + '</th><td>' + s.elec.toFixed(2) + '</td><td>' + num(r.kwh) + '</td><td>' + money(r.hpCost) + '</td><td>' + money(r.hpCost / 12) + '</td><td>' + money(r.gasCost) + '</td><td>' + money(r.hpCost - r.gasCost) + '</td></tr>'; }}).join('');
  }}
  ['hg-size', 'hg-ins', 'hg-search', 'hg-sort'].forEach(function (id) {{ $(id).addEventListener('input', renderTable); }});
  $('hg-afue').addEventListener('input', function () {{ $('hg-afue-out').textContent = this.value + '%'; renderTable(); }});
  document.querySelectorAll('#hg-qual .hg-chip').forEach(function (b) {{ b.addEventListener('click', function () {{ st.quality = b.dataset.quality; document.querySelectorAll('#hg-qual .hg-chip').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  document.querySelectorAll('.hg-tab').forEach(function (b) {{ b.addEventListener('click', function () {{ st.country = b.dataset.country; document.querySelectorAll('.hg-tab').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  function place() {{ return D.places[+$('hg-place').value]; }}
  function fill() {{ var p = place(); $('hg-elec').value = p.elec.toFixed(2); $('hg-gas').value = p.gas.toFixed(2); }}
  $('hg-place').addEventListener('change', fill); fill();
  $('hg-form').addEventListener('submit', function (ev) {{
    ev.preventDefault();
    var p = place(), h = home(), t = +$('hg-therms').value; if (t > 0) h.gasTherms = t;
    var elec = +$('hg-elec').value, gas = +$('hg-gas').value, kwhNow = +$('hg-kwh').value || 0;
    var r = E.run(M, D.CL[p.key], Object.assign({{}}, h, {{ elec: elec, gas: gas }}));
    if (r.noHeat) {{ $('hg-out').innerHTML = '<div class="hg-verdict"><h2>Very little heating here</h2><p>This place needs so little heat that a heat pump adds almost nothing to your bill.</p></div>'; $('hg-out').hidden = false; return; }}
    var addM = r.kwh / 12, newM = kwhNow + addM, billNow = kwhNow * elec / 100, billNew = newM * elec / 100;
    var pct = kwhNow > 0 ? Math.round(addM / kwhNow * 100) : null;
    var out = '<div class="hg-verdict"><h2>About ' + money(r.hpCost / 12) + ' more a month on average</h2><p>The heat pump should add about ' + num(r.kwh) + ' kWh a year' + (pct !== null ? ', which is ' + pct + '% more than the ' + num(kwhNow) + ' kWh a month you use now' : '') + '. You would stop buying about ' + num(r.therms) + ' therms of gas, worth about ' + money(r.gasCost) + ' a year at your gas price.</p></div>';
    out += '<div class="hg-cards"><div class="hg-card"><span>Electric bill now, per month</span><strong>' + money(billNow) + '</strong></div><div class="hg-card"><span>Electric bill with heat pump, average month</span><strong>' + money(billNew) + '</strong></div><div class="hg-card"><span>Extra kWh a year</span><strong>' + num(r.kwh) + '</strong></div><div class="hg-card"><span>Net change a year</span><strong>' + money(r.hpCost - r.gasCost) + '</strong></div></div>';
    out += '<p style="font-size:14px;color:var(--muted)">An estimate from the weather for ' + p.name + ' and the prices you entered. It is an average month: the heating happens in the cold months, so your winter bills rise by more and your summer bills do not change. It does not include cooling or the gas connection charge. A negative net change means you pay less in total.</p>';
    $('hg-out').innerHTML = out; $('hg-out').hidden = false; $('hg-out').scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    if (window.gtag) gtag('event', 'hpbill_calc', {{ page_path: location.pathname, place: p.name }});
  }});
  renderTable();
}})();
</script>"""


def main():
    trail = [("Home", "/"), ("How much a heat pump raises your electric bill", PATH)]
    lds = kit.ld_scripts([kit.article_ld(TITLE, DESC, READ, PATH, published=READ), kit.breadcrumb_ld(trail, home_slash=True), kit.faq_ld({"faq": FAQ})])
    hero = {"badge": "50 states + 5 provinces", "h1": "How Much Will a Heat Pump Raise Your Electric Bill?",
            "lead": "The extra kWh and dollars a heat pump adds, by state and province, and the gas bill it takes away."}
    kit.write_page(PATH, TITLE, DESC, lds, navfooter.render_nav("", ""), kit.breadcrumb(trail), kit.hero(hero), None, DOC, navfooter.render_footer("", "", "", PATH), extra_css=CSS)
    print("built", PATH, len(places), "places; US avg", round(us_avg_m), "$/month,", round(us_avg_kwh), "kWh/yr; lo", lo["name"], "hi", hi["name"])


if __name__ == "__main__":
    main()
