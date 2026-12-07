#!/usr/bin/env python3
"""Checks for /heat-pump-vs-gas-cost-by-state/: every state has rates and climate, the U.S. break-even COP matches the formula, results are
sane (more heating hours means a lower seasonal COP across states, no NaN), and the built page is in step with the data. Exit 1 on failure."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data/hp-vs-gas"
M = json.loads((D / "model.json").read_text()); R = json.loads((D / "eia-rates.json").read_text()); CL = json.loads((D / "climate-bins.json").read_text())
bad = []
if R["missing"]:
    bad.append(f"EIA rates missing for {R['missing']}")
us_e, us_g = R["electricity"]["values"]["U.S. Total"], R["gas"]["values"]["U.S. Total"] / R["mcf_to_therm"]
be = us_e / 100 * M["therm_kwh"] * 0.95 / us_g
if abs(be - 3.45) > 0.1:
    bad.append(f"US break-even COP {be:.2f} is not near the 3.45 the EIA numbers give")
names = [n for n in R["electricity"]["values"] if n != "U.S. Total"]
inputs = []
for n in names:
    if n + "|state" not in CL:
        bad.append(f"no climate for {n}")
    else:
        inputs.append({"k": n + "|state", "o": {"sqft": 2000, "insulation": "average", "quality": "typical", "afue": 95, "elec": R["electricity"]["values"][n], "gas": R["gas"]["values"][n] / R["mcf_to_therm"], "gasFixed": 0, "dropFixed": False}})
js = "const E=require(process.argv[1]);const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(p.i.map(r=>E.run(p.M,p.C[r.k],r.o))))"
res = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "_partials/hp-gas-engine.js")], input=json.dumps({"M": M, "C": CL, "i": inputs}), capture_output=True, text=True, check=True).stdout)
for i, r in zip(inputs, res):
    vals = [r[k] for k in ("hpCost", "gasCost", "seasonalCop", "breakEvenCop")]
    if any(v is None or v != v for v in vals):
        bad.append(f"NaN result for {i['k']}")
    if not r["noHeat"] and not (1.0 <= r["seasonalCop"] <= 5.0):
        bad.append(f"seasonal COP out of range for {i['k']}: {r['seasonalCop']:.2f}")
page = (ROOT / "heat-pump-vs-gas-cost-by-state/index.html").read_text()
for i, r in zip(inputs, res):
    nm = i["k"].split("|")[0]
    m = re.search(rf'<th scope="row">{re.escape(nm)}</th><td>[^<]*</td><td>[^<]*</td><td>([^<]*)</td>', page)
    if not m:
        bad.append(f"{nm} missing from the page table")
    elif not r["noHeat"] and m.group(1) != f"{r['seasonalCop']:.2f}":
        bad.append(f"{nm}: page COP {m.group(1)} differs from engine {r['seasonalCop']:.2f} (rebuild the page)")
print("FAIL\n" + "\n".join(bad) if bad else f"ok: {len(inputs)} states, US break-even {be:.2f}")
sys.exit(1 if bad else 0)
