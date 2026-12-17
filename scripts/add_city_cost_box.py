#!/usr/bin/env python3
"""City running-cost box on every city heat pump page (added 2026-12-07). A post-step; marker CITY-COST-BOX-START/END.

For each /ca/<prov>/<city>/heat-pump/ and /us/<state>/<city>/heat-pump/ page whose city has winter weather data and whose state or province has
read 2026 rates, it puts a compact tool above the article: yearly heating cost with a heat pump and with a gas furnace for a default home (the
same engine, model and weather as /heat-pump-vs-gas-cost-by-state/, _partials/hp-gas-engine.js), then three things the other cost sites lack:
  1. a cold-night check from the city's own winter hours (design temperature, days below freezing, backup heat share),
  2. a payback test with the visitor's quote and rebate, plus "the rebate you need to pay back in 10 years",
  3. the open rebate programs for the region from our calculator (count, oldest check date) and a link that opens the calculator on this city.
No rebate amount is pre-filled: which program applies depends on how the home heats and on income, and the calculator works that out.
Run with the post-steps. Never hand-edit the block."""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402

MARK = "CITY-COST-BOX"
D = ROOT / "data/hp-vs-gas"
M = json.loads((D / "model.json").read_text())
CL = json.loads((D / "climate-bins.json").read_text())
EIA = json.loads((D / "eia-rates.json").read_text())
CAR = json.loads((D / "ca-rates.json").read_text())
ENGINE = (ROOT / "_partials/hp-gas-engine.js").read_text()
COLDR = json.loads((D / "cold-ranks.json").read_text()) if (D / "cold-ranks.json").exists() else {}
STATE_OF_CODE = {"ca": "California", "ma": "Massachusetts", "ny": "New York", "pa": "Pennsylvania", "co": "Colorado", "vt": "Vermont", "mi": "Michigan",
                 "nj": "New Jersey", "il": "Illinois", "wa": "Washington", "mn": "Minnesota"}
PROV = {p["rep"].split("/")[0]: p for p in CAR["provinces"]}
LEAVE_OUT = {"bc/kelowna", "bc/penticton"}
TH = 1 / CAR["gj_per_therm_inverse"]
DEFAULT = {"sqft": int(M["default"]["size"]), "insulation": M["default"]["insulation"], "quality": M["default"]["quality"],
           "afue": M["default"]["afue"], "gasFixed": 0, "dropFixed": False}
e = html.escape


def names():
    out = {}
    for r in json.loads((ROOT / "data/regions.json").read_text())["regions"]:
        for href, nm in r["cities"]:
            out[(r["code"], href.strip("/").split("/")[-1])] = nm
    return out


def jobs():
    """One job per city heat pump page with rates and weather."""
    nm = names()
    out = []
    for country, pat in (("ca", "ca/*/*/heat-pump/index.html"), ("us", "us/*/*/heat-pump/index.html")):
        for f in sorted(ROOT.glob(pat)):
            code, slug = f.parts[-4], f.parts[-3]
            key = f"{code}/{slug}"
            if key not in CL or key in LEAVE_OUT:
                continue
            if country == "ca":
                p = PROV.get(code)
                if not p:
                    continue
                rate = {"elec": p["elec"]["cents"], "gas": round(p["gas"]["per_gj"] * TH, 4), "where": p["name"],
                        "esrc": p["elec"]["source"], "gsrc": p["gas"]["source"], "elabel": "the provincial utility rates", "read": CAR["read_on"]}
            else:
                st = STATE_OF_CODE.get(code)
                if not st or st not in EIA["electricity"]["values"] or st not in EIA["gas"]["values"]:
                    continue
                rate = {"elec": EIA["electricity"]["values"][st], "gas": round(EIA["gas"]["values"][st] / EIA["mcf_to_therm"], 4), "where": st,
                        "esrc": EIA["electricity"]["source"], "gsrc": EIA["gas"]["source"], "elabel": "the state average rates", "read": EIA["read_on"]}
            out.append({"file": f, "country": country, "code": code, "slug": slug, "key": key, "name": nm.get((code, slug)) or slug.replace("-", " ").title(), **rate})
    return out


def engine_results(js):
    payload = {"M": M, "CL": CL, "rows": [{"key": j["key"], "o": dict(DEFAULT, elec=j["elec"], gas=j["gas"])} for j in js]}
    code = ("const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            "console.log(JSON.stringify(p.rows.map(r=>{const C=p.CL[r.key],x=E.run(p.M,C,r.o),rows=E.tenYear(p.M,x,r.o);return Object.assign({},x,{ten:rows[9]});})))")
    return json.loads(subprocess.run(["node", "-e", code, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps(payload), capture_output=True, text=True, check=True).stdout)


def rebate_facts(code):
    """(open heat pump programs with an amount, oldest verified_on) from the region calculator data."""
    f = ROOT / "calculator/data" / f"{code}.json"
    if not f.exists():
        return 0, None
    ps = [p for p in json.loads(f.read_text())["programs"] if p.get("upgrade") == "heat-pump" and p.get("status") == "active"]
    ps = [p for p in ps if not p.get("requires") and (p["amount"].get("max") or p["amount"].get("by") or p["amount"].get("per"))]
    dates = [p["verified_on"] for p in ps if p.get("verified_on")]
    return len(ps), (min(dates) if dates else None)


def money(v):
    return ("-" if v < 0 else "") + "${:,.0f}".format(abs(v))


def date_words(iso):
    import datetime
    d = datetime.date.fromisoformat(iso)
    return d.strftime("%B ") + str(d.day) + d.strftime(", %Y")


def cold(j, C):
    """(design temperature text, days a year below freezing)."""
    f = float(C["design_f"])
    deg = f"{round((f - 32) * 5 / 9)}°C" if j["country"] == "ca" else f"{round(f)}°F"
    hrs = sum(h for k, h in C["hours"].items() if int(k) + 5 <= 32)
    return deg, int(round(hrs / 24 / 5) * 5)


def block(j, r, rank, total):
    C = CL[j["key"]]
    name, cur = j["name"], ("Canadian dollars" if j["country"] == "ca" else "U.S. dollars")
    deg, frozen = cold(j, C)
    n_prog, checked = rebate_facts(j["code"])
    sav = r["savings"]
    if r["noHeat"]:
        return None
    head = (f"A heat pump should cost about {money(sav)} a year less to run than gas" if sav > 50 else
            (f"Gas should cost about {money(-sav)} a year less to run than a heat pump" if sav < -50 else "A heat pump and gas should cost about the same to run"))
    backup = round(r["backupShare"] * 100)
    cold_line = (f"On the coldest nights ({deg} or lower, about 1 hour in 100 of winter) the heat pump slows down and its backup heat helps. "
                 f"Over the whole year that backup makes up about {backup}% of its electricity. The city is below freezing about {frozen} days a year.")
    cr = COLDR.get(j["key"])
    if cr:
        cold_line += (f' Our model gives a typical heat pump a seasonal COP of {cr["cop"]:.1f} here, and {name} ranks <b>#{cr["rank"]} of {cr["total"]}</b> for how hard winter is on a heat pump '
                      f'(1 is the hardest; {cr["hres"]:,} hours a year are below -15°F). <a href="/heat-pump-cold-weather-ranking/">See the cold-weather ranking</a>.')
    where = "Canadian" if j["country"] == "ca" else "U.S."
    rank_line = (f"Of the {total} {where} cities with a heat pump page on this site, {name} ranks <b>#{rank}</b> for yearly running-cost saving "
                 f"(1 is the biggest saving).")
    calc = f"/calculator/{j['code']}/?city={j['slug']}&amp;plan=heat-pump&amp;src=costbox" if (ROOT / "calculator" / j["code"] / "index.html").exists() else None
    if calc and n_prog:
        reb = (f"<b>{n_prog} heat pump rebate programs</b> are open in {e(j['where'])} in our calculator"
               f"{', last checked ' + date_words(checked) if checked else ''}. Which one you get depends on how you heat now and on income. "
               f'<a href="{calc}" data-cb="calc">Find my rebate for {e(name)}</a>.')
    elif calc:
        reb = f'See what you could get back with our <a href="{calc}" data-cb="calc">rebate calculator for {e(name)}</a>.'
    else:
        reb = "Add up the rebates from your utility and your state energy office before you compare quotes."
    data = {"M": M, "C": C, "elec": j["elec"], "gas": j["gas"], "dflt": DEFAULT}
    dj = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    size_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["size"] else ""}>{v}</option>' for k, v in M["sizes"].items())
    ins_opts = "".join(f'<option value="{k}"{" selected" if k == M["default"]["insulation"] else ""}>{k.capitalize()}</option>' for k in M["insulation"])
    return f"""<!-- {MARK}-START --><section class="cb" id="cost-box" aria-labelledby="cb-h"><div class="cb-top"><span class="cb-tag">Running cost</span><h2 id="cb-h">Heat pump or gas in {e(name)}?</h2></div>
<p class="cb-verdict" id="cb-verdict" aria-live="polite">{head}.</p>
<div class="cb-tiles"><div><span>Heat pump, a year</span><strong id="cb-hp">{money(r['hpCost'])}</strong></div><div><span>Gas furnace, a year</span><strong id="cb-gas">{money(r['gasCost'])}</strong></div><div class="cb-save{' cb-neg' if sav < 0 else ''}" id="cb-savebox"><span id="cb-save-l">{'You save' if sav >= 0 else 'You pay more'}</span><strong id="cb-save">{money(abs(sav))}</strong></div></div>
<p class="cb-note">A 2,000 sq ft home with average insulation, {cur}. Uses {e(j['where'])} rates ({j['elec']:.2f} cents per kWh, ${j['gas']:.2f} per therm) and {e(name)}'s own winter weather. Change the home below.</p>
<div class="cb-facts"><p class="cb-cold"><b>Cold-night check.</b> {cold_line}</p><p class="cb-rank">{rank_line}</p></div>
<details class="cb-more"><summary>Test your home and your quote</summary>
<form id="cb-form" class="cb-form"><div class="cb-grid"><div><label for="cb-size">Home size</label><select id="cb-size">{size_opts}</select></div><div><label for="cb-ins">Insulation</label><select id="cb-ins">{ins_opts}</select></div>
<div><label for="cb-qhp">Heat pump quote, $</label><input id="cb-qhp" type="number" min="0" step="100" inputmode="numeric" placeholder="Before rebates"></div><div><label for="cb-qgas">Gas furnace quote, $</label><input id="cb-qgas" type="number" min="0" step="100" inputmode="numeric" placeholder="Furnace, or furnace plus air conditioner"></div>
<div class="cb-wide"><label for="cb-reb">Rebates you will get, $ (optional)</label><input id="cb-reb" type="number" min="0" step="100" inputmode="numeric" value="0"></div></div></form>
<div class="cb-out" id="cb-out" aria-live="polite" hidden></div></details>
<p class="cb-reb">{reb}</p>
<p class="cb-src">An estimate, not a quote. It does not include cooling or a gas connection charge. Rates read {date_words(j['read'])}: <a href="{j['esrc']}" rel="noopener" target="_blank">electricity</a>, <a href="{j['gsrc']}" rel="noopener" target="_blank">gas</a>. <a href="{'/ca/heat-pump-vs-gas-cost-by-province/' if j['country'] == 'ca' else '/heat-pump-vs-gas-cost-by-state/'}" data-cb="full">See every {'province' if j['country'] == 'ca' else 'state'} and how we worked it out</a>. <a href="/heat-pump-electric-bill-increase/">How much will it add to your electric bill?</a> <a href="/heat-pump-vs-electric-baseboard-cost/">Heating with baseboards? See what a heat pump saves.</a>{'' if j['country'] == 'ca' else ' <a href="/heat-pump-vs-oil-propane-cost/">Heating with oil or propane? Compare the cost.</a>'}</p>
<script>{ENGINE}</script><script type="application/json" id="cb-data">{dj}</script>
<script>(function(){{var D=JSON.parse(document.getElementById('cb-data').textContent),E=window.HPGAS,$=function(i){{return document.getElementById(i)}};
var m=function(v){{return(v<0?'-':'')+'$'+Math.round(Math.abs(v)).toLocaleString('en-US')}};
function calc(){{var o=Object.assign({{}},D.dflt,{{sqft:+$('cb-size').value,insulation:$('cb-ins').value,elec:D.elec,gas:D.gas}});var r=E.run(D.M,D.C,o),s=r.savings;
$('cb-hp').textContent=m(r.hpCost);$('cb-gas').textContent=m(r.gasCost);$('cb-save').textContent=m(Math.abs(s));$('cb-save-l').textContent=s>=0?'You save':'You pay more';$('cb-savebox').classList.toggle('cb-neg',s<0);
$('cb-verdict').textContent=(s>50?'A heat pump should cost about '+m(s)+' a year less to run than gas':(s<-50?'Gas should cost about '+m(-s)+' a year less to run than a heat pump':'A heat pump and gas should cost about the same to run'))+'.';
var qh=+$('cb-qhp').value,qg=+$('cb-qgas').value,rb=+$('cb-reb').value||0,out=$('cb-out');
if(!(qh>0&&qg>0)){{out.hidden=true;return}}
var rows=E.tenYear(D.M,r,o),ex0=qh-qg,ex1=qh-rb-qg,p0=E.payback(rows,ex0),p1=E.payback(rows,ex1),yrs=function(p){{return p===null?'more than 15 years':(p<=0?'right away':(Math.round(p*10)/10)+' years')}};
var need=Math.max(0,qh-qg-rows[9]),h='<h3>Payback</h3><p>Before rebates the heat pump costs '+m(ex0)+' '+(ex0>=0?'more':'less')+' up front and pays that back in <b>'+yrs(p0)+'</b>.</p>';
if(rb>0)h+='<p>After your '+m(rb)+' rebate it pays back in <b>'+yrs(p1)+'</b>.</p>';
h+='<p>'+(need>0?'To pay back within 10 years at these prices you would need about <b>'+m(need)+'</b> in rebates.':'At these prices it pays back within 10 years even without a rebate.')+'</p>';
out.innerHTML=h;out.hidden=false;if(window.gtag)gtag('event','costbox_quote',{{page_path:location.pathname,payback:p1===null?'none':'ok'}})}}
['cb-size','cb-ins','cb-qhp','cb-qgas','cb-reb'].forEach(function(i){{$(i).addEventListener('input',calc)}});
var dt=document.querySelector('.cb-more');if(dt)dt.addEventListener('toggle',function(){{if(dt.open&&window.gtag)gtag('event','costbox_open',{{page_path:location.pathname}})}});
document.querySelectorAll('#cost-box a[data-cb]').forEach(function(a){{a.addEventListener('click',function(){{if(window.gtag)gtag('event','costbox_click',{{page_path:location.pathname,target:a.dataset.cb}})}})}})}})();</script>
</section><!-- {MARK}-END -->"""


def main():
    js = jobs()
    res = engine_results(js)
    by = {"ca": [], "us": []}
    for j, r in zip(js, res):
        if not r["noHeat"]:
            by[j["country"]].append((r["savings"], j["key"]))
    rank = {}
    for c, lst in by.items():
        for i, (_, k) in enumerate(sorted(lst, reverse=True), 1):
            rank[k] = (i, len(lst))
    a, b = f"<!-- {MARK}-START -->", f"<!-- {MARK}-END -->"
    changed = 0
    for j, r in zip(js, res):
        blk = block(j, r, *rank.get(j["key"], (0, 0))) if j["key"] in rank else None
        s = j["file"].read_text(encoding="utf-8")
        if blk is None:
            continue
        base = s[:s.index(a)] + s[s.index(b) + len(b):] if a in s else s
        m = re.search(r"<!-- LEARN-QUIZ-START -->", base) or re.search(r"<article\b", base)
        i = m.start() if m else content_insert_point(base)
        # whitespace before the box is normalised, so the learn-row step and this one stop adding a blank line each run
        new = base[:i].rstrip("\n") + "\n\n" + blk + base[i:]
        if new != s:
            j["file"].write_text(new, encoding="utf-8")
            changed += 1
    print(f"{changed} of {len(js)} city heat pump pages updated")


if __name__ == "__main__":
    main()
