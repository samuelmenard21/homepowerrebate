#!/usr/bin/env python3
"""Find more companies for award city lists that have fewer than three verified winners (added 2026-12-06).

For each (category, city) from data/awards/2026-cities.json whose current winners number under 3, run ONE Google Places text search
("heat pump installer in Calgary, Alberta"), keep operating companies in that city with a website, read each website once with the
same service check the awards use, and save everything to data/awards/discovered-candidates.json. build_awards_2026.py then adds these
companies to the city's ranking pool, where the usual tests apply (50+ reviews, 4.5+ rating, website shows the service).

Cost: one Text Search (Enterprise fields: rating, review count, website) per list, 41 on 2026-12-06. Google's free allowance for that
tier is about 1,000 calls a month; set a daily quota on the Places API in Google Cloud first (about 250 a day) because budget alerts do not stop spending.
The key is typed at a hidden prompt, never saved, never printed.

  python3 scripts/discover_award_candidates.py --dry-run          # list the searches, call nothing
  python3 scripts/discover_award_candidates.py --empty-first      # empty lists first (default order), stop at --max-calls (default 60)
  python3 scripts/discover_award_candidates.py --only battery     # one category
Then: python3 scripts/build_awards_2026.py and the steps in docs/seo/awards-2026-plan.md (badges, links, home, restamp)."""
import argparse
import getpass
import json
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_awards_2026 as aw  # noqa: E402
import regions as regions_mod  # noqa: E402

URL = "https://places.googleapis.com/v1/places:searchText"
MASK = ("places.id,places.displayName,places.rating,places.userRatingCount,places.websiteUri,places.nationalPhoneNumber,"
        "places.formattedAddress,places.googleMapsUri,places.businessStatus")
TERM = {"heat-pump": "heat pump installer", "battery": "home battery storage installer", "solar": "solar panel installer"}
OUT = ROOT / "data" / "awards" / "discovered-candidates.json"


def gaps():
    d = json.loads((ROOT / "data/awards/2026.json").read_text(encoding="utf-8"))
    cities = json.loads((ROOT / "data/awards/2026-cities.json").read_text(encoding="utf-8"))["cities"]
    names = {r["code"]: r["name"] for r in regions_mod.REGIONS}
    out = []
    for sv, keys in cities.items():
        have = {f"{c['region']}|{c['city']}": len(c["winners"]) for c in d["winners"][sv]}
        for k in keys:
            n = have.get(k, 0)
            if n < 3:
                rg, city = k.split("|", 1)
                out.append({"sv": sv, "region": rg, "city": city, "have": n, "q": f"{TERM[sv]} in {city}, {names.get(rg, rg)}"})
    return sorted(out, key=lambda g: (g["have"], g["sv"], g["region"], g["city"]))


def search(key, q):
    body = json.dumps({"textQuery": q, "pageSize": 20}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": MASK})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode()).get("places", [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--max-calls", type=int, default=60)
    a = ap.parse_args()
    todo = [g for g in gaps() if not a.only or g["sv"] == a.only][: a.max_calls]
    print(f"{len(todo)} searches ({Counter(g['sv'] for g in todo)}), {sum(1 for g in todo if g['have'] == 0)} for lists with no winner yet")
    if a.dry_run:
        for g in todo:
            print(f"  [{g['have']} winners] {g['q']}")
        return
    key = getpass.getpass("Google Places API key (hidden, not saved): ").strip()
    found = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    seen = {(r["service"], r["region"], r["city"], r["place_id"]) for r in found}
    new = []
    for g in todo:
        try:
            places = search(key, g["q"])
        except Exception as ex:  # a bad key or a quota stop should end the run, not loop
            print("stopped:", getattr(ex, "code", ""), str(ex)[:120])
            break
        keep = 0
        for p in places:
            addr = p.get("formattedAddress", "")
            if p.get("businessStatus", "OPERATIONAL") != "OPERATIONAL" or not p.get("websiteUri") or g["city"].lower() not in addr.lower():
                continue
            k = (g["sv"], g["region"], g["city"], p["id"])
            if k in seen:
                continue
            seen.add(k)
            row = {"service": g["sv"], "region": g["region"], "city": g["city"], "name": p["displayName"]["text"], "phone": p.get("nationalPhoneNumber", ""),
                   "website": p["websiteUri"], "email": "", "gmaps": p.get("googleMapsUri", ""), "rating": p.get("rating", 0), "reviews": p.get("userRatingCount", 0),
                   "address": addr, "updated": date.today().isoformat(), "place_id": p["id"]}
            new.append(row)
            keep += 1
        print(f"  {g['q']}: {len(places)} results, {keep} kept")
        time.sleep(0.2)
    found += new
    OUT.write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")
    # read each new website once, with the same service check the awards use
    import award_service_scan as scan
    ev_path = ROOT / "data" / "awards" / "service-evidence.json"
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    sites = sorted({aw._domain(r["website"]) for r in new if r["reviews"] >= aw.MIN_REVIEWS and r["rating"] >= aw.MIN_RATING} - set(ev))
    print(f"reading {len(sites)} websites")
    with ThreadPoolExecutor(max_workers=10) as ex:
        for site, rec in ex.map(scan.scan, sites):
            ev[site] = {k: rec.get(k) for k in ("loaded", "js_shell", "checked", "counts", "looks")}
    ev_path.write_text(json.dumps(ev, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"saved {len(new)} candidates to {OUT.relative_to(ROOT)}; now run: python3 scripts/build_awards_2026.py")


if __name__ == "__main__":
    main()
