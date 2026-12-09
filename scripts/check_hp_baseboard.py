#!/usr/bin/env python3
"""Checks /heat-pump-vs-electric-baseboard-cost/: the heat pump never uses more kWh than baseboard heat, and the page shows the model's numbers for three places."""
import sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "scripts"))
import build_hp_baseboard as P  # noqa: E402
page = (R / "heat-pump-vs-electric-baseboard-cost/index.html").read_text()
bad = []
for s in P.heated:
    if s["r"]["kwh"] > s["bb_kwh"] * 1.0001:
        bad.append(f"{s['name']}: heat pump kWh {s['r']['kwh']:.0f} above baseboard {s['bb_kwh']:.0f}")
for st in ("Massachusetts", "Minnesota", "Texas", "Ontario"):
    s = next(x for x in P.places if x["name"] == st)
    for v in (P.num(s["bb_kwh"]), P.money(s["bb_cost"]), P.money(s["bb_cost"] - s["r"]["hpCost"])):
        if v not in page:
            bad.append(f"{st}: {v} not on page")
print("hp baseboard check:", "FAIL" if bad else "ok")
for b in bad: print(" -", b)
sys.exit(1 if bad else 0)
