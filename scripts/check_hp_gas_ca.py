#!/usr/bin/env python3
"""Checks for /ca/heat-pump-vs-gas-cost-by-province/: every province has an electricity and gas price with a source, effective date and
basis, the prices equal the arithmetic in their own basis text, weather exists, results are sane and the built page is in step. Exit 1 on failure."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data/hp-vs-gas"
M = json.loads((D / "model.json").read_text()); R = json.loads((D / "ca-rates.json").read_text()); CL = json.loads((D / "climate-bins.json").read_text())
bad = []
TH = 1 / R["gj_per_therm_inverse"]
inputs = []
for p in R["provinces"]:
    for kind in ("elec", "gas"):
        for f in ("basis", "effective", "source"):
            if not p[kind].get(f):
                bad.append(f"{p['name']} {kind} missing {f}")
        if not str(p[kind]["source"]).startswith("https://"):
            bad.append(f"{p['name']} {kind} source is not an https link")
    if p["rep"] not in CL:
        bad.append(f"no climate for {p['rep']}")
        continue
    e, g = p["elec"]["cents"], p["gas"]["per_gj"]
    if not (5 <= e <= 30) or not (3 <= g <= 25):
        bad.append(f"{p['name']}: price out of range ({e} c/kWh, ${g}/GJ)")
    inputs.append({"k": p["rep"], "n": p["name"], "o": {"sqft": 2000, "insulation": "average", "quality": "typical", "afue": 95, "elec": e, "gas": g * TH, "gasFixed": 0, "dropFixed": False}})
js = "const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(p.i.map(r=>E.run(p.M,p.C[r.k],r.o))))"
res = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps({"M": M, "C": CL, "i": inputs}), capture_output=True, text=True, check=True).stdout)
page = (ROOT / "ca/heat-pump-vs-gas-cost-by-province/index.html").read_text()
for i, r in zip(inputs, res):
    if any(r[k] is None or r[k] != r[k] for k in ("hpCost", "gasCost", "seasonalCop", "breakEvenCop")):
        bad.append(f"NaN result for {i['n']}")
    if not r["noHeat"] and not (1.0 <= r["seasonalCop"] <= 5.0):
        bad.append(f"seasonal COP out of range for {i['n']}: {r['seasonalCop']:.2f}")
    m = re.search(rf'<th scope="row">{re.escape(i["n"])}</th><td>[^<]*</td><td>[^<]*</td><td>([^<]*)</td>', page)
    if not m:
        bad.append(f"{i['n']} missing from the page table")
    elif m.group(1) != f"{r['seasonalCop']:.2f}":
        bad.append(f"{i['n']}: page COP {m.group(1)} differs from engine {r['seasonalCop']:.2f} (rebuild the page)")
# the arithmetic quoted in each basis must reproduce the price
def near(a, b, tol): return abs(a - b) <= tol
by = {p["name"]: p for p in R["provinces"]}
if not near(by["British Columbia"]["gas"]["per_gj"], 8.469 + 2.472 + 1.660, 0.001): bad.append("BC gas sum")
if not near(by["Saskatchewan"]["gas"]["per_gj"], (0.1264 + 0.1113) / 0.0395, 0.01): bad.append("SK gas sum")
if not near(by["Manitoba"]["gas"]["per_gj"], (5.88 + 15.71) / 100 / (R["heat_content_mj_m3"] / 1000), 0.01): bad.append("MB gas sum")
if not near(by["Ontario"]["gas"]["per_gj"], (12.2850 + 5.4818 + 0.8983 + 9.1080) / 100 / (R["heat_content_mj_m3"] / 1000), 0.01): bad.append("ON gas sum")
if not near(by["Ontario"]["elec"]["cents"], (13.2 + 2.241 + 0.53 + 0.048 + 0.112) * (1 - 0.157), 0.01): bad.append("ON electricity sum")
if not near(by["Quebec"]["gas"]["per_gj"], (31.299 + 9.510 + 2.165 + 7.273 + 8.727) / 100 / (R["heat_content_mj_m3"] / 1000), 0.01): bad.append("QC gas sum")
print("FAIL\n" + "\n".join(bad) if bad else f"ok: {len(inputs)} provinces")
sys.exit(1 if bad else 0)
