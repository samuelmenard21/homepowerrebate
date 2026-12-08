#!/usr/bin/env python3
"""/heat-pump-vs-electric-baseboard-cost/: yearly cost of a heat pump vs electric baseboard (resistance) heat, 50 states + DC and five provinces (added 2026-12-08).

Same inputs, engine, weather and COP model as the other heat pump cost pages (build_hp_bill supplies the places and the shared data). Baseboard heat turns
one kWh into 3,412 Btu of heat, so its yearly kWh is the home's heating load / 3,412; no new data is needed. Usage: python3 scripts/build_hp_baseboard.py, then restamp and post_steps for this page."""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_canonical_nav_footer as navfooter  # noqa: E402
import page_kit as kit  # noqa: E402
import build_hp_bill as B  # noqa: E402  (places, results, shared data; does not write its page)

e = html.escape
PATH = "/heat-pump-vs-electric-baseboard-cost/"
TITLE = "Heat Pump vs Electric Baseboard Heat: Yearly Cost"
DESC = "How much less a heat pump uses than electric baseboard heat, in every state and five provinces: yearly kWh, dollars and the percent saved."
M, CL, ENGINE, DEFAULT, READ, CSS = B.M, B.CL, B.ENGINE, B.DEFAULT, B.READ, B.CSS
BTU_KWH = M["btu_per_kwh"]
places = B.places
for s in places:
    r = s["r"]
    s["bb_kwh"] = r["heatMMBtu"] * 1e6 / BTU_KWH
    s["bb_cost"] = s["bb_kwh"] * s["elec"] / 100
heated = [s for s in places if not s["r"]["noHeat"]]


def money(v):
    return ("-" if v < 0 else "") + "${:,.0f}".format(abs(v))


def num(v):
    return "{:,.0f}".format(v)


def save_pct(s):
    return 100 * (1 - s["r"]["kwh"] / s["bb_kwh"])


def row(s):
    if s["r"]["noHeat"]:
        return f'<tr data-country="{s["country"]}"><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td>' + "<td>&ndash;</td>" * 5 + "</tr>"
    r = s["r"]
    return (f'<tr data-country="{s["country"]}"><th scope="row">{e(s["name"])}</th><td>{s["elec"]:.2f}</td><td>{num(s["bb_kwh"])}</td><td>{money(s["bb_cost"])}</td>'
            f'<td>{num(r["kwh"])}</td><td>{money(r["hpCost"])}</td><td>{money(s["bb_cost"] - r["hpCost"])}</td></tr>')


us_h = [s for s in heated if s["country"] == "United States"]
avg_pct = sum(save_pct(s) for s in us_h) / len(us_h)
best = max(heated, key=lambda s: s["bb_cost"] - s["r"]["hpCost"])
least = min(heated, key=lambda s: s["bb_cost"] - s["r"]["hpCost"])
hi_pct, lo_pct = max(heated, key=save_pct), min(heated, key=save_pct)
ex = next(s for s in places if s["name"] == "Massachusetts")
ex_mn = next(s for s in places if s["name"] == "Minnesota")
ex_tx = next(s for s in places if s["name"] == "Texas")

page_data = {"M": M, "places": [{k: s[k] for k in ("name", "country", "ab", "elec", "key")} for s in places],
             "CL": {s["key"]: CL[s["key"]] for s in places}, "default": DEFAULT}
data_js = json.dumps(page_data, separators=(",", ":")).replace("</", "<\\/")
size_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["size"] else ""}>{v}</option>' for k, v in M["sizes"].items())
ins_label = {"leaky": "Drafty or poorly insulated", "average": "About average", "tight": "Well insulated and sealed"}
ins_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["insulation"] else ""}>{ins_label[k]}</option>' for k in M["insulation"])
qual_chips = "".join(f'<button type="button" class="hg-chip{" active" if k == M["default"]["quality"] else ""}" data-quality="{k}">{e(v["label"])}</button>' for k, v in M["quality"].items())
place_opts = ('<optgroup label="United States">' + "".join(f'<option value="{i}">{e(s["name"])}</option>' for i, s in enumerate(places) if s["country"] == "United States") + "</optgroup>"
              + '<optgroup label="Canada">' + "".join(f'<option value="{i}">{e(s["name"])}</option>' for i, s in enumerate(places) if s["country"] == "Canada") + "</optgroup>")
tabs = "".join(f'<button type="button" class="hg-tab{" active" if t == "All" else ""}" data-country="{t}">{t}</button>' for t in ("All", "United States", "Canada"))
table_rows = "".join(row(s) for s in sorted(places, key=lambda s: s["name"]))

FAQ = [
    ("How much less electricity does a heat pump use than baseboard heat?",
     f"For the same home, a typical cold-climate heat pump uses about {avg_pct:.0f}% less electricity than electric baseboard heat in the average U.S. state in our model. The range is from about {save_pct(lo_pct):.0f}% in {lo_pct['name']} to about {save_pct(hi_pct):.0f}% in {hi_pct['name']}. The saving is bigger where winters are mild, because the heat pump's COP is higher when it is not very cold."),
    ("Why does baseboard heat cost more?",
     f"Baseboard heat turns each kWh into one kWh of heat, which is {BTU_KWH:,} Btu. A heat pump moves heat from outside and delivers two to four times as much heat per kWh when it is not extremely cold. Over a winter that is the difference between paying for every kWh of heat and paying for a fraction of it."),
    ("How much could I save a year?",
     f"At the default home (2,000 square feet, average insulation) the saving runs from about {money(least['bb_cost'] - least['r']['hpCost'])} a year in {least['name']} to about {money(best['bb_cost'] - best['r']['hpCost'])} a year in {best['name']}, at each place's electricity price. In {ex['name']} it is about {money(ex['bb_cost'] - ex['r']['hpCost'])}. In {ex_mn['name']} it is about {money(ex_mn['bb_cost'] - ex_mn['r']['hpCost'])}. In {ex_tx['name']} it is about {money(ex_tx['bb_cost'] - ex_tx['r']['hpCost'])}. Your own number depends on your home and your rate."),
    ("Does a heat pump work when it is very cold?",
     f"Yes, cold-climate models keep heating at low temperatures, but they deliver less heat per kWh as it gets colder. Our model uses a COP that falls from {M['cop_curve_f'][-1][1]:.1f} at 60°F to {M['cop_curve_f'][0][1]:.1f} at -15°F, and below that it switches to electric backup heat, which has a COP of 1. That is our modelling assumption, not one maker's data sheet. See the <a href=\"/heat-pump-cold-weather-ranking/\">cold-weather ranking</a>."),
    ("Does this work for a mini split in a home with baseboards?",
     "A ductless mini split is a heat pump, so the same math applies to the rooms it heats. A single unit often heats only part of a home, so your saving depends on how much of the home it covers and on how much you still run the baseboards. We do not model partial coverage."),
    ("Do rebates change the running cost?",
     "No. Rebates lower the price of the heat pump, not what it costs to run. Electric homes often qualify for the biggest rebates, so check the <a href=\"/calculator/\">rebate calculator for your region</a>."),
]
FAQ = [(q, a) for q, a in FAQ]

DOC = f"""<p>If your home has electric baseboards, electric furnace or other resistance heat, a heat pump is the biggest cut you can make to the bill, because it makes each kWh do more work. In the average U.S. state our model says a heat pump uses about <strong>{avg_pct:.0f}% less electricity</strong> than baseboard heat for the same home. At each place's electricity price that is between <strong>{money(least['bb_cost'] - least['r']['hpCost'])}</strong> and <strong>{money(best['bb_cost'] - best['r']['hpCost'])}</strong> a year at the default home.</p>
<div class="hg-kpis" aria-label="Key findings">
<div class="hg-kpi"><span>Average U.S. state, kWh saved</span><strong>{avg_pct:.0f}%</strong><small>2,000 sq ft, average insulation, typical cold-climate unit</small></div>
<div class="hg-kpi"><span>Biggest saving a year</span><strong>{e(best["name"])}</strong><small>{money(best["bb_cost"] - best["r"]["hpCost"])} a year at the default home</small></div>
<div class="hg-kpi"><span>Smallest saving a year</span><strong>{e(least["name"])}</strong><small>{money(least["bb_cost"] - least["r"]["hpCost"])} a year, with cheap electricity or mild weather</small></div>
<div class="hg-kpi"><span>Baseboard heat gives</span><strong>1 kWh = 1 kWh</strong><small>{BTU_KWH:,} Btu of heat for each kWh</small></div>
</div>
<h2 id="explorer">Baseboard vs heat pump, by state and province</h2>
<p>Change the home or the heat pump and every row updates. The last column is how much more baseboard heat costs you each year.</p>
<div class="hg-box"><div class="hg-grid">
<div><label for="hg-size">Home size</label><select id="hg-size">{size_opts}</select></div>
<div><label for="hg-ins">Insulation</label><select id="hg-ins">{ins_opts}</select></div>
<div class="hg-wide"><span class="hg-label">Heat pump</span><div class="hg-chips" id="hg-qual" role="group" aria-label="Heat pump efficiency">{qual_chips}</div></div>
</div></div>
<div class="hg-toolbar"><div class="hg-tabs" role="group" aria-label="Filter by country">{tabs}</div>
<div><input id="hg-search" type="search" placeholder="Search a state or province" aria-label="Search a state or province"> <select id="hg-sort" aria-label="Sort"><option value="name">Sort: name</option><option value="save" selected>Sort: yearly saving</option><option value="pct">Sort: percent saved</option></select></div></div>
<div class="hg-wrap" tabindex="0" role="region" aria-label="Baseboard vs heat pump yearly cost by state and province"><table class="hg-table"><thead><tr><th scope="col">Place</th><th scope="col">Electricity &cent;/kWh</th><th scope="col">Baseboard kWh a year</th><th scope="col">Baseboard cost a year</th><th scope="col">Heat pump kWh a year</th><th scope="col">Heat pump cost a year</th><th scope="col">Baseboard costs more by</th></tr></thead><tbody id="hg-body">{table_rows}</tbody></table></div>
<p style="font-size:14px;color:var(--muted)">U.S. rates: U.S. Energy Information Administration residential electricity ({e(B.US.R["electricity"]["period"])}), read {READ}. Canadian rates are the utility prices on <a href="/ca/heat-pump-vs-gas-cost-by-province/">our province tool</a>, in Canadian dollars. A place with very little heating shows dashes.</p>
<h2 id="your-case">Estimate your own saving</h2>
<p>Pick where you live. If you know how much electricity your baseboards use in a year, type it in and we scale the home to match.</p>
<form class="hg-box" id="hg-form"><div class="hg-grid">
<div class="hg-wide" style="grid-column:1/-1"><label for="hg-place">Where is the home?</label><select id="hg-place">{place_opts}</select></div>
<div><label for="hg-kwh">Heating electricity you use now, kWh a year (optional)</label><input id="hg-kwh" type="number" min="0" step="100" placeholder="Leave blank to estimate"><small>Winter use minus summer use, times the cold months. Leave blank if unsure.</small></div>
<div><label for="hg-elec">Electricity price, &cent;/kWh</label><input id="hg-elec" type="number" min="1" max="100" step="0.01"><small>Your bill's total charge divided by kWh used.</small></div>
</div><button class="hg-btn" type="submit">Show my saving</button></form>
<div class="hg-out" id="hg-out" hidden aria-live="polite"></div>
<h2 id="method">How we worked it out</h2>
<p>This page uses the same model as our <a href="/heat-pump-electric-bill-increase/">electric bill increase</a> and <a href="/heat-pump-vs-gas-cost-by-state/">heat pump vs gas</a> pages. For each place we count the hours at every outdoor temperature in a typical year (hourly weather for a representative city, 2020 to 2024) and work out the heat the home needs. Baseboard heat needs that heat divided by {BTU_KWH:,} Btu per kWh. The heat pump needs the same heat divided by a COP that falls as it gets colder, with electric backup in the coldest hours. These are estimates for a default home, not a quote.</p>
<h2 id="faq">Common questions</h2>
{kit.faq({"faq": FAQ})}
<p style="font-size:14px;">By <a href="/author/sam-menard/">Sam Menard</a>. See also: <a href="/heat-pump-electric-bill-increase/">how much a heat pump raises your electric bill</a>, <a href="/heat-pump-vs-oil-propane-cost/">heat pump vs oil and propane</a> and <a href="/calculator/">all our calculators</a>.</p>
<script>{ENGINE}</script>
<script type="application/json" id="hg-data">{data_js}</script>
<script>
(function () {{
  var D = JSON.parse(document.getElementById('hg-data').textContent), M = D.M, E = window.HPGAS;
  var $ = function (id) {{ return document.getElementById(id); }};
  var money = function (v) {{ return (v < 0 ? '-' : '') + '$' + Math.round(Math.abs(v)).toLocaleString('en-US'); }};
  var num = function (v) {{ return Math.round(v).toLocaleString('en-US'); }};
  var st = {{ quality: M.default.quality, country: 'All' }};
  function home() {{ return {{ sqft: +$('hg-size').value, insulation: $('hg-ins').value, quality: st.quality, afue: 100, gasFixed: 0, dropFixed: false }}; }}
  function calc(s, h, elec) {{ var r = E.run(M, D.CL[s.key], Object.assign({{}}, h, {{ elec: elec, gas: 0.0001 }})); r.bbKwh = r.heatMMBtu * 1e6 / M.btu_per_kwh; r.bbCost = r.bbKwh * elec / 100; return r; }}
  function renderTable() {{
    var h = home(), q = $('hg-search').value.toLowerCase(), sort = $('hg-sort').value;
    var f = D.places.filter(function (s) {{ return (st.country === 'All' || s.country === st.country) && (!q || s.name.toLowerCase().indexOf(q) > -1); }}).map(function (s) {{ return {{ s: s, r: calc(s, h, s.elec) }}; }});
    f.sort(function (a, b) {{ return sort === 'name' ? a.s.name.localeCompare(b.s.name) : sort === 'pct' ? (1 - b.r.kwh / b.r.bbKwh) - (1 - a.r.kwh / a.r.bbKwh) : (b.r.bbCost - b.r.hpCost) - (a.r.bbCost - a.r.hpCost); }});
    $('hg-body').innerHTML = f.map(function (x) {{ var s = x.s, r = x.r;
      if (r.noHeat) return '<tr><th scope="row">' + s.name + '</th><td>' + s.elec.toFixed(2) + '</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td><td>&ndash;</td></tr>';
      return '<tr><th scope="row">' + s.name + '</th><td>' + s.elec.toFixed(2) + '</td><td>' + num(r.bbKwh) + '</td><td>' + money(r.bbCost) + '</td><td>' + num(r.kwh) + '</td><td>' + money(r.hpCost) + '</td><td>' + money(r.bbCost - r.hpCost) + '</td></tr>'; }}).join('');
  }}
  ['hg-size', 'hg-ins', 'hg-search', 'hg-sort'].forEach(function (id) {{ $(id).addEventListener('input', renderTable); }});
  document.querySelectorAll('#hg-qual .hg-chip').forEach(function (b) {{ b.addEventListener('click', function () {{ st.quality = b.dataset.quality; document.querySelectorAll('#hg-qual .hg-chip').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  document.querySelectorAll('.hg-tab').forEach(function (b) {{ b.addEventListener('click', function () {{ st.country = b.dataset.country; document.querySelectorAll('.hg-tab').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); renderTable(); }}); }});
  function place() {{ return D.places[+$('hg-place').value]; }}
  function fill() {{ $('hg-elec').value = place().elec.toFixed(2); }}
  $('hg-place').addEventListener('change', fill); fill();
  $('hg-form').addEventListener('submit', function (ev) {{
    ev.preventDefault();
    var p = place(), h = home(), k = +$('hg-kwh').value, elec = +$('hg-elec').value;
    if (k > 0) h.gasTherms = k * M.btu_per_kwh / M.btu_per_therm;
    var r = calc(p, h, elec);
    if (r.noHeat) {{ $('hg-out').innerHTML = '<div class="hg-verdict"><h2>Very little heating here</h2><p>This place needs so little heat that the saving is small.</p></div>'; $('hg-out').hidden = false; return; }}
    var save = r.bbCost - r.hpCost, pct = Math.round(100 * (1 - r.kwh / r.bbKwh));
    var out = '<div class="hg-verdict"><h2>About ' + money(save) + ' a year less than baseboard heat</h2><p>Baseboard heat for this home uses about ' + num(r.bbKwh) + ' kWh a year (' + money(r.bbCost) + '). A heat pump should use about ' + num(r.kwh) + ' kWh (' + money(r.hpCost) + '), which is ' + pct + '% less electricity.</p></div>';
    out += '<p style="font-size:14px;color:var(--muted)">An estimate from the weather for ' + p.name + '. It does not include the cost of the heat pump or rebates, or cooling. If you ran only some rooms on baseboard, your saving will be smaller.</p>';
    $('hg-out').innerHTML = out; $('hg-out').hidden = false; $('hg-out').scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    if (window.gtag) gtag('event', 'hpbb_calc', {{ page_path: location.pathname, place: p.name }});
  }});
  renderTable();
}})();
</script>"""


def main():
    trail = [("Home", "/"), ("Heat pump vs electric baseboard cost", PATH)]
    lds = kit.ld_scripts([kit.article_ld(TITLE, DESC, READ, PATH, published=READ), kit.breadcrumb_ld(trail, home_slash=True), kit.faq_ld({"faq": FAQ})])
    hero = {"badge": "Electric heat homes", "h1": "Heat Pump vs Electric Baseboard Heat: Yearly Cost",
            "lead": "How much electricity and money a heat pump saves over baseboards or an electric furnace, by state and province."}
    kit.write_page(PATH, TITLE, DESC, lds, navfooter.render_nav("", ""), kit.breadcrumb(trail), kit.hero(hero), None, DOC, navfooter.render_footer("", "", "", PATH), extra_css=CSS)
    print("built", PATH, "avg US saving", round(avg_pct), "% best", best["name"], round(best["bb_cost"] - best["r"]["hpCost"]), "least", least["name"], round(least["bb_cost"] - least["r"]["hpCost"]))


if __name__ == "__main__":
    main()
