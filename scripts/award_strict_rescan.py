#!/usr/bin/env python3
"""Re-read the websites of award candidates with the strict battery and heat pump terms (added 2026-12-06).
Only companies that already pass the basic tests (50+ reviews, 4.5+ rating, loose service check) are read, since the strict test can only remove people.
Updates data/awards/service-evidence.json. Usage: python3 scripts/award_strict_rescan.py [--workers 12]"""
import argparse, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_awards_2026 as aw, build_installer_rankings as br, award_service_scan as scan  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=24); ap.add_argument("--per-list", type=int, default=8); ap.add_argument("--minutes", type=int, default=15); a = ap.parse_args()
ev = json.loads(aw.EVIDENCE.read_text(encoding="utf-8"))
rows = [r for r in br.load_rows() if r["service"] in aw.CATS]
if aw.DISCOVERED.exists():
    rows += json.loads(aw.DISCOVERED.read_text(encoding="utf-8"))
keep = json.loads(aw.CITIES.read_text(encoding="utf-8"))["cities"]
todo, seen_lists = [], {}
ranked = sorted(rows, key=lambda r: -br.score(r))
for r in ranked:  # only the best candidates per city list matter (three winners at most); the rest are never reached
    d = aw._domain(r["website"])
    if not d or r["reviews"] < aw.MIN_REVIEWS or r["rating"] < aw.MIN_RATING:
        continue
    for sv in ("battery", "heat-pump"):
        if (r["service"] == sv or (sv == "battery" and r["service"] == "solar")) and f"{r['region']}|{r['city']}" in keep.get(sv, []):
            e = ev.get(d)
            if e and e.get("loaded") and "battery-strict" not in (e.get("counts") or {}) and (e["counts"] or {}).get(sv, 0) >= aw.MIN_SERVICE_MENTIONS and seen_lists.get((sv, r["region"], r["city"]), 0) < a.per_list:
                seen_lists[(sv, r["region"], r["city"])] = seen_lists.get((sv, r["region"], r["city"]), 0) + 1
                if d not in todo:
                    todo.append(d)
print(len(todo), "sites to re-read", file=sys.stderr)
import concurrent.futures as cf, os, time
ex = cf.ThreadPoolExecutor(max_workers=a.workers)
futs = [ex.submit(scan.scan, d) for d in todo]
t0, done = time.time(), 0
try:
    for f in cf.as_completed(futs, timeout=a.minutes * 60):
        site, rec = f.result()
        if rec.get("loaded"):
            ev[site] = {k: rec.get(k) for k in ("loaded", "js_shell", "checked", "counts", "looks")}
        done += 1
        if done % 50 == 0:
            print(f"  {done}/{len(todo)}", file=sys.stderr, flush=True)
            aw.EVIDENCE.write_text(json.dumps(ev, separators=(",", ":"), sort_keys=True), encoding="utf-8")
except cf.TimeoutError:
    print("time limit reached; saving what was read", file=sys.stderr)
aw.EVIDENCE.write_text(json.dumps(ev, separators=(",", ":"), sort_keys=True), encoding="utf-8")
print("done", done, "of", len(todo), flush=True)
os._exit(0)  # drop any site that is still hanging
