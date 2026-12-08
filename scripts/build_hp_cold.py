#!/usr/bin/env python3
"""/heat-pump-cold-weather-ranking/: will a heat pump work where you live? Our cities ranked by how cold the winter is for a heat pump (added 2026-12-08).

Same weather file, COP-by-temperature model and engine as /heat-pump-vs-gas-cost-by-state/ (data/hp-vs-gas/climate-bins.json, model.json, _partials/hp-gas-engine.js).
Per city: 99% design temperature, hours below 5 and -15 F, the seasonal COP, and the share of heating electricity that is backup heat. No prices, so no rate facts to verify.
Usage: python3 scripts/build_hp_cold.py, then the restamp and post_steps for this page."""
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
PATH = "/heat-pump-cold-weather-ranking/"
TITLE = "Will a Heat Pump Work Where You Live? Cities Ranked by Cold"
DESC = "How cold is winter for a heat pump? See our cities ranked by design temperature, hours below -15F and the seasonal efficiency our model gives."
M, CL, ENGINE, DEFAULT, READ, CSS = US.M, US.CL, US.ENGINE, US.DEFAULT, US.READ, US.CSS
RES_F = M["resistance_below_f"]

regs = json.loads((ROOT / "data/regions.json").read_text())["regions"]
places = []
for r in regs:
    for href, nm in r["cities"]:
        k = f"{r['code']}/{href.strip('/').split('/')[-1]}"
        if k in CL:
            places.append({"name": nm, "region": r["name"], "country": "Canada" if r["country"] == "ca" else "United States", "key": k, "href": href})
places.sort(key=lambda p: (p["country"], p["region"], p["name"]))


def hours_below(c, t):
    return sum(h for k, h in c["hours"].items() if int(k) + 5 <= t)


payload = {"M": M, "CL": CL, "rows": [{"key": p["key"], "o": dict(DEFAULT, elec=15, gas=1.5)} for p in places]}
js = "const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(p.rows.map(r=>E.run(p.M,p.CL[r.key],r.o))))"
res = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps(payload), capture_output=True, text=True, check=True).stdout)
for p, r in zip(places, res):
    c = CL[p["key"]]
    p.update(r=r, design=c["design_f"], h5=hours_below(c, 5), hres=hours_below(c, RES_F), n=c["n"])
    p["days_res"] = p["hres"] / 24
places = [p for p in places if not p["r"]["noHeat"]]
places.sort(key=lambda p: p["r"]["seasonalCop"])
for i, p in enumerate(places, 1):
    p["rank"] = i  # 1 = hardest on a heat pump


def tier(hres):
    if hres < 5:
        return "easy", "Almost never below the cold limit"
    if hres < 100:
        return "ok", "A few very cold nights"
    return "hard", "Plan a backup heat source"


def f0(v):
    return "{:,.0f}".format(v)


def row(p):
    r = p["r"]
    t = tier(p["hres"])
    return (f'<tr data-country="{p["country"]}" data-tier="{t[0]}"><td>{p["rank"]}</td><th scope="row"><a href="{p["href"]}">{e(p["name"])}</a>, <span>{e(p["region"])}</span></th>'
            f'<td>{p["design"]:.0f}&deg;F</td><td>{f0(p["h5"])}</td><td>{f0(p["hres"])}</td><td>{r["seasonalCop"]:.1f}</td><td><span class="hg-pill hg-{t[0]}">{t[1]}</span></td></tr>')


n = len(places)
tiers = {k: sum(1 for p in places if tier(p["hres"])[0] == k) for k in ("easy", "ok", "hard")}
cold5, warm5 = places[:5], places[-5:][::-1]
coldest = min(places, key=lambda p: p["design"])
mx = max(places, key=lambda p: p["hres"])
ex_mid = next((p for p in places if p["name"] == "Minneapolis"), places[n // 3])


def li(p):
    return f'<li><a href="{p["href"]}">{e(p["name"])}</a>, {e(p["region"])}: seasonal COP {p["r"]["seasonalCop"]:.1f}, design temperature {p["design"]:.0f}&deg;F</li>'


page_data = {"M": M, "rows": [{k: p[k] for k in ("name", "region", "country", "key", "href", "design", "h5", "hres")} for p in places], "CL": {p["key"]: CL[p["key"]] for p in places}}
data_js = json.dumps(page_data, separators=(",", ":")).replace("</", "<\\/")
qual_chips = "".join(f'<button type="button" class="hg-chip{" active" if k == M["default"]["quality"] else ""}" data-quality="{k}">{e(v["label"])}</button>' for k, v in M["quality"].items())
tabs = "".join(f'<button type="button" class="hg-tab{" active" if t == "All" else ""}" data-country="{t}">{t}</button>' for t in ("All", "United States", "Canada"))
table_rows = "".join(row(p) for p in places)

FAQ = [
    ("Does a heat pump work in very cold weather?",
     f"Yes, a cold-climate heat pump keeps heating below freezing, but it delivers less heat and uses more electricity as it gets colder. In our model the heat pump works at every outdoor temperature down to {RES_F}&deg;F, with its COP (heat out per unit of electricity) falling from {M['cop_curve_f'][-1][1]:.1f} at 60&deg;F to {M['cop_curve_f'][1][1]:.1f} at {M['cop_curve_f'][1][0]}&deg;F, and below {RES_F}&deg;F it counts as electric backup heat. Real units differ, so ask an installer for the maker's rating at your design temperature."),
    ("What is a design temperature?",
     "It is the outdoor temperature that is only colder than that for about 1% of the hours in a typical winter (the 99% design temperature). Installers size heating equipment to it. We measured it from five years of hourly weather for each city."),
    ("What is seasonal COP?",
     "It is the heat the heat pump delivers over the whole winter divided by the electricity it uses. A seasonal COP of 3 means three units of heat for each unit of electricity. Colder places have lower numbers because more of the heating happens on cold nights."),
    ("Why does this page mention backup heat?",
     f"Below {RES_F}&deg;F our model assumes the home needs backup heat (electric resistance or a furnace) because we have not verified a general heat pump capacity at that cold. The hours-below column counts how many hours in a typical year a city spends that cold."),
    ("Is this list a promise that a heat pump will work in my home?",
     "No. It ranks places by how hard the weather is on a heat pump, using a typical home and a typical cold-climate unit. Your home's size, insulation, ducts and the exact unit change the result, so get a written load calculation from an installer."),
    ("Where does the weather come from?",
     f"Hourly outdoor temperatures for 2020 to 2024 for a point at the centre of each city, from the Open-Meteo historical weather archive, read {READ}. The COP and capacity curves are our modelling assumptions and are printed on our <a href=\"/heat-pump-vs-gas-cost-by-state/\">heat pump vs gas page</a>."),
]

DOC = f"""<p>Will a heat pump work where you live? Almost anywhere, but the winter is harder on it in some places. We ranked <strong>{n} cities</strong> by one thing: how much the cold lowers a heat pump's efficiency over a typical winter. Of them, {tiers['easy']} almost never drop below {RES_F}&deg;F (under 5 hours in a typical year), {tiers['ok']} see a few very cold nights (5 to 99 hours) and {tiers['hard']} spend 100 hours or more below it and should plan a backup heat source.</p>
<div class="hg-kpis" aria-label="Key findings">
<div class="hg-kpi"><span>Hardest on a heat pump</span><strong>{e(cold5[0]["name"])}</strong><small>seasonal COP {cold5[0]["r"]["seasonalCop"]:.1f}, design temperature {cold5[0]["design"]:.0f}&deg;F</small></div>
<div class="hg-kpi"><span>Coldest design temperature</span><strong>{coldest["design"]:.0f}&deg;F</strong><small>{e(coldest["name"])}, {e(coldest["region"])}</small></div>
<div class="hg-kpi"><span>Most hours below {RES_F}&deg;F</span><strong>{f0(mx["hres"])}</strong><small>{e(mx["name"])}, {e(mx["region"])}, in a typical year</small></div>
<div class="hg-kpi"><span>Easiest</span><strong>{e(warm5[0]["name"])}</strong><small>seasonal COP {warm5[0]["r"]["seasonalCop"]:.1f}</small></div>
</div>
<p>Cold alone does not say a heat pump is a bad idea. {e(ex_mid["name"])} has a design temperature of {ex_mid["design"]:.0f}&deg;F and a seasonal COP of {ex_mid["r"]["seasonalCop"]:.1f} in our model: the unit delivers about {ex_mid["r"]["seasonalCop"]:.1f} units of heat for every unit of electricity over the whole winter, which is why the running-cost comparison on our <a href="/heat-pump-vs-gas-cost-by-state/">state page</a> still favours it in many cold states.</p>
<h2 id="cold">The five hardest cities</h2>
<ul>{"".join(li(p) for p in cold5)}</ul>
<h2 id="easy">The five easiest cities</h2>
<ul>{"".join(li(p) for p in warm5)}</ul>
<h2 id="ranking">All {n} cities, ranked</h2>
<p>Rank 1 is the hardest on a heat pump. Choose a heat pump quality and the seasonal COP updates. The weather columns do not change.</p>
<div class="hg-box"><div class="hg-grid"><div class="hg-wide"><span class="hg-label">Heat pump</span><div class="hg-chips" id="hg-qual" role="group" aria-label="Heat pump efficiency">{qual_chips}</div></div></div></div>
<div class="hg-toolbar"><div class="hg-tabs" role="group" aria-label="Filter by country">{tabs}</div>
<div><input id="hg-search" type="search" placeholder="Search a city" aria-label="Search a city"> <select id="hg-sort" aria-label="Sort"><option value="rank" selected>Sort: hardest first</option><option value="easy">Sort: easiest first</option><option value="design">Sort: coldest design temperature</option><option value="name">Sort: name</option></select></div></div>
<div class="hg-wrap" tabindex="0" role="region" aria-label="Cities ranked by cold for a heat pump"><table class="hg-table"><thead><tr><th scope="col">Rank</th><th scope="col">City</th><th scope="col">Design temperature (99%)</th><th scope="col">Hours below 5&deg;F</th><th scope="col">Hours below {RES_F}&deg;F</th><th scope="col">Seasonal COP</th><th scope="col">What it means</th></tr></thead><tbody id="hg-body">{table_rows}</tbody></table></div>
<p style="font-size:14px;color:var(--muted)">Typical year from hourly weather, 2020 to 2024 (Open-Meteo), read {READ}. Default home: 2,000 square feet, average insulation. Tiers by hours below {RES_F}&deg;F: under 5, 5 to 99, and 100 or more. These are our modelling assumptions, not a maker's data sheet.</p>
<h2 id="next">What to do with this</h2>
<ul><li><strong>See what it costs to run.</strong> <a href="/heat-pump-vs-gas-cost-by-state/">Heat pump vs gas by state</a> and <a href="/ca/heat-pump-vs-gas-cost-by-province/">by province</a>.</li>
<li><strong>See what it adds to your bill.</strong> <a href="/heat-pump-electric-bill-increase/">Electric bill increase by state and province</a>.</li>
<li><strong>Claim rebates.</strong> Use the <a href="/calculator/">rebate calculator for your region</a>.</li></ul>
<h2 id="method">How we worked it out</h2>
<p>For each city we count the hours at every outdoor temperature in a typical year. The home needs heat in proportion to how far the temperature falls below {M['balance_f']}&deg;F. The heat pump delivers it at a COP and capacity that fall as it gets colder, and below {RES_F}&deg;F, or in hours the unit cannot cover the load, the model uses backup heat at a COP of 1. Seasonal COP is the heat delivered over the winter divided by the electricity used. It is the same model as our cost pages.</p>
<h2 id="faq">Common questions</h2>
{kit.faq({"faq": FAQ})}
<p style="font-size:14px;">By <a href="/author/sam-menard/">Sam Menard</a>. Weather: <a href="https://open-meteo.com/en/docs/historical-weather-api" rel="noopener" target="_blank">Open-Meteo historical weather</a>, read {READ}. See also: <a href="/heat-pump-electric-bill-increase/">heat pump electric bill increase</a> and <a href="/calculator/">all our calculators</a>.</p>
<script>{ENGINE}</script>
<script type="application/json" id="hg-data">{data_js}</script>
<script>
(function () {{
  var D = JSON.parse(document.getElementById('hg-data').textContent), M = D.M, E = window.HPGAS;
  var $ = function (id) {{ return document.getElementById(id); }};
  var st = {{ quality: M.default.quality, country: 'All' }};
  var tier = function (h) {{ return h < 5 ? ['easy', 'Almost never below the cold limit'] : h < 100 ? ['ok', 'A few very cold nights'] : ['hard', 'Plan a backup heat source']; }};
  function compute() {{
    var rows = D.rows.map(function (p) {{ var r = E.run(M, D.CL[p.key], {{ sqft: +M.default.size, insulation: M.default.insulation, quality: st.quality, afue: M.default.afue, elec: 15, gas: 1.5, gasFixed: 0, dropFixed: false }}); return Object.assign({{}}, p, {{ cop: r.seasonalCop }}); }});
    rows.sort(function (a, b) {{ return a.cop - b.cop; }}); rows.forEach(function (p, i) {{ p.rank = i + 1; }}); return rows;
  }}
  function render() {{
    var q = $('hg-search').value.toLowerCase(), sort = $('hg-sort').value;
    var f = compute().filter(function (p) {{ return (st.country === 'All' || p.country === st.country) && (!q || (p.name + ' ' + p.region).toLowerCase().indexOf(q) > -1); }});
    f.sort(function (a, b) {{ return sort === 'name' ? a.name.localeCompare(b.name) : sort === 'easy' ? b.cop - a.cop : sort === 'design' ? a.design - b.design : a.cop - b.cop; }});
    $('hg-body').innerHTML = f.map(function (p) {{ var t = tier(p.hres);
      return '<tr><td>' + p.rank + '</td><th scope="row"><a href="' + p.href + '">' + p.name + '</a>, <span>' + p.region + '</span></th><td>' + Math.round(p.design) + '&deg;F</td><td>' + Math.round(p.h5).toLocaleString('en-US') + '</td><td>' + Math.round(p.hres).toLocaleString('en-US') + '</td><td>' + p.cop.toFixed(1) + '</td><td><span class="hg-pill hg-' + t[0] + '">' + t[1] + '</span></td></tr>'; }}).join('');
  }}
  ['hg-search', 'hg-sort'].forEach(function (id) {{ $(id).addEventListener('input', render); }});
  document.querySelectorAll('#hg-qual .hg-chip').forEach(function (b) {{ b.addEventListener('click', function () {{ st.quality = b.dataset.quality; document.querySelectorAll('#hg-qual .hg-chip').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); render(); }}); }});
  document.querySelectorAll('.hg-tab').forEach(function (b) {{ b.addEventListener('click', function () {{ st.country = b.dataset.country; document.querySelectorAll('.hg-tab').forEach(function (x) {{ x.classList.toggle('active', x === b); }}); render(); }}); }});
  render();
}})();
</script>"""


def write_ranks():
    """data/hp-vs-gas/cold-ranks.json: per-city cold facts for the city-page boxes (add_city_cold_box.py, add_city_cost_box.py)."""
    out = {}
    for p in places:
        near = sorted((q for q in places if q["region"] != p["region"]), key=lambda q: (abs(q["r"]["seasonalCop"] - p["r"]["seasonalCop"]) + abs(q["design"] - p["design"]) / 40))[:3]
        out[p["key"]] = {"rank": p["rank"], "total": n, "design": p["design"], "h5": p["h5"], "hres": p["hres"], "cop": round(p["r"]["seasonalCop"], 2),
                         "hdh": p["r"]["hdh"], "tier": tier(p["hres"])[0], "similar": [{"key": q["key"], "name": q["name"], "region": q["region"], "href": q["href"]} for q in near]}
    (ROOT / "data/hp-vs-gas/cold-ranks.json").write_text(json.dumps(out, indent=1))


def main():
    write_ranks()
    trail = [("Home", "/"), ("Heat pumps in cold weather, ranked", PATH)]
    lds = kit.ld_scripts([kit.article_ld(TITLE, DESC, READ, PATH, published=READ), kit.breadcrumb_ld(trail, home_slash=True), kit.faq_ld({"faq": FAQ})])
    hero = {"badge": f"{n} cities ranked", "h1": "Will a Heat Pump Work Where You Live?",
            "lead": "Cities ranked by how hard winter is on a heat pump: design temperature, hours below -15°F and seasonal efficiency."}
    kit.write_page(PATH, TITLE, DESC, lds, navfooter.render_nav("", ""), kit.breadcrumb(trail), kit.hero(hero), None, DOC, navfooter.render_footer("", "", "", PATH), extra_css=CSS.replace("</style>", CSS_EXTRA + "</style>", 1))
    print("built", PATH, n, "cities;", tiers, "hardest", cold5[0]["name"], "easiest", warm5[0]["name"])


CSS_EXTRA = ".hg-pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600}.hg-easy{background:#e3f1e9;color:#1d4d37}.hg-ok{background:#fff1dc;color:#7a4a0a}.hg-hard{background:#fbe4e1;color:#8a2a1f}"

if __name__ == "__main__":
    main()
