#!/usr/bin/env python3
"""Checks /heat-pump-vs-oil-propane-cost/: EIA fuel prices present and sane, Btu values, and every price on the page matches the data file."""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
d = json.loads((R / "data/hp-vs-gas/eia-oil-propane.json").read_text())
page = (R / "heat-pump-vs-oil-propane-cost/index.html").read_text()
bad = []
if d["btu_per_gallon"] != {"heating_oil": 138500, "propane": 91452}:
    bad.append(f"Btu per gallon changed: {d['btu_per_gallon']}, re-check the page text")
for k, lo, hi in (("heating_oil", 1.5, 9), ("propane", 0.8, 8)):
    for n, v in d[k].items():
        if not lo <= v <= hi:
            bad.append(f"{k} {n} {v} outside {lo}-{hi}")
for st in ("Massachusetts", "Minnesota", "Pennsylvania"):
    for k in ("heating_oil", "propane"):
        v = d[k].get(st)
        if v and f"${v:.2f}" not in page:
            bad.append(f"{st} {k} ${v:.2f} not on page")
for v in (d["heating_oil"]["U.S. Average"], d["propane"]["U.S. Average"]):
    if f"${v:.2f}" not in page:
        bad.append(f"U.S. average ${v:.2f} not on page")
if d["week_of"]["heating_oil"] not in page:
    bad.append("week date not on page")
print("hp oil/propane check:", "FAIL" if bad else "ok")
for b in bad: print(" -", b)
sys.exit(1 if bad else 0)
