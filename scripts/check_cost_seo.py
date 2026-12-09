#!/usr/bin/env python3
"""Checks the SEO layer from add_cost_seo.py: 16 hub boxes, Dataset JSON-LD and the tools strip on the six tool pages, and the tools listed in llms.txt."""
import json
import re
import sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
TOOLS = ["heat-pump-vs-gas-cost-by-state", "ca/heat-pump-vs-gas-cost-by-province", "heat-pump-electric-bill-increase", "heat-pump-cold-weather-ranking", "heat-pump-vs-oil-propane-cost", "heat-pump-vs-electric-baseboard-cost"]
bad = []
hubs = [f"us/{c}" for c in "ca co il ma mi mn nj ny pa vt wa".split()] + [f"ca/{c}" for c in "bc sk mb on qc".split()]
for h in hubs:
    s = (R / h / "index.html").read_text()
    if s.count("<!-- REGION-COST-BOX-START -->") != 1:
        bad.append(f"{h}: region cost box missing or duplicated")
for t in TOOLS:
    s = (R / t / "index.html").read_text()
    m = re.search(r'<!-- COST-DATASET-START --><script type="application/ld\+json">(.*?)</script>', s, re.S)
    try:
        d = json.loads(m.group(1)); assert d["@type"] == "Dataset" and d["name"] and d["description"] and d["isBasedOn"]
    except Exception as ex:
        bad.append(f"{t}: Dataset markup bad ({ex!r})")
    if s.count("<!-- COST-TOOLS-LINK-START -->") != 1:
        bad.append(f"{t}: tools strip missing")
    if "/" + t + "/" not in (R / "llms.txt").read_text():
        bad.append(f"{t}: not in llms.txt")
sys.path.insert(0, str(R / "scripts"))
import add_cost_blog_links as BL  # noqa: E402
for slug, links in BL.POSTS.items():
    s = (R / "blog" / slug / "index.html").read_text()
    if s.count("<!-- COST-BLOG-LINK-START -->") != 1:
        bad.append(f"blog/{slug}: cost tool links missing")
    for p, _ in links:
        if f'href="{p}"' not in s:
            bad.append(f"blog/{slug}: no link to {p}")
print("cost seo check:", "FAIL" if bad else "ok")
for b in bad: print(" -", b)
sys.exit(1 if bad else 0)
