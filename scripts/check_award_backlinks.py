#!/usr/bin/env python3
"""Which 2026 award winners link back to us? (2026-12-06). Read-only on the winners' own sites; writes data/awards/backlinks.csv.

  python3 scripts/check_award_backlinks.py          # check every winner not checked in the last 6 days
  python3 scripts/check_award_backlinks.py --all    # ignore that limit
Reads data/awards/2026.json (winner website + email), fetches each company's homepage (at most once per company per run) and looks for
homepowerrebate.com: the award badge (shield-*-2026 image or /installers/awards/) = badge, anything else = link. A found link keeps its
first_seen date. Prints NEW lines (first-time links) and the totals, which the weekly task turns into thank-you DRAFTS (never sent).
Only the homepage is read: a badge in a footer shows there; one on an inner page is missed (the number is a floor, not a count)."""
import argparse
import csv
import datetime
import json
import re
import ssl
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "awards" / "backlinks.csv"
FIELDS = ["email", "name", "region", "website", "awards", "status", "kind", "first_seen", "last_checked"]
UA = "Mozilla/5.0 (compatible; HomePowerRebate-linkcheck/1.0; +https://homepowerrebate.com/installers/how-we-rank/)"


def winners():
    d = json.loads((ROOT / "data/awards/2026.json").read_text(encoding="utf-8"))
    out = {}
    for sv, cs in d["winners"].items():
        for c in cs:
            for w in c["winners"]:
                key = (c["region"], w["name"])
                x = out.setdefault(key, {"email": (w.get("email") or "").strip().lower(), "name": w["name"], "region": c["region"], "website": (w.get("website") or "").strip(), "awards": []})
                x["awards"].append(f"{sv} {c['city']}")
    return list(out.values())


def check(url):
    if not url:
        return "no-site", ""
    if not url.startswith("http"):
        url = "https://" + url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as r:
            page = r.read(3_000_000).decode("utf-8", "ignore").lower()
    except Exception as e:
        return "error", type(e).__name__
    if "homepowerrebate.com" not in page:
        return "none", ""
    if re.search(r"homepowerrebate\.com/(installers/awards/|assets/awards/)", page):
        return "linked", "award-badge"
    return "linked", "link"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    o = ap.parse_args()
    today = datetime.date.today()
    prev = {}
    if OUT.exists():
        prev = {(r["region"], r["name"]): r for r in csv.DictReader(OUT.open(encoding="utf-8"))}
    ws = winners()
    todo = []
    for w in ws:
        p = prev.get((w["region"], w["name"]))
        if not o.all and p and p.get("last_checked") and (today - datetime.date.fromisoformat(p["last_checked"])).days < 6:
            continue
        todo.append(w)
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda w: check(w["website"]), todo))
    done = {(w["region"], w["name"]): (w, r) for w, r in zip(todo, results)}
    new, rows = [], []
    for w in ws:
        k = (w["region"], w["name"])
        p = prev.get(k, {})
        if k in done:
            status, kind = done[k][1]
            first = p.get("first_seen") or (today.isoformat() if status == "linked" else "")
            if status == "linked" and not p.get("first_seen"):
                new.append((w["name"], w["email"], kind, w["website"]))
            last = today.isoformat()
        else:
            status, kind, first, last = p.get("status", ""), p.get("kind", ""), p.get("first_seen", ""), p.get("last_checked", "")
        rows.append({"email": w["email"], "name": w["name"], "region": w["region"], "website": w["website"], "awards": "; ".join(w["awards"]),
                     "status": status, "kind": kind, "first_seen": first, "last_checked": last})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, FIELDS)
        wr.writeheader()
        wr.writerows(rows)
    linked = [r for r in rows if r["status"] == "linked"]
    badge = [r for r in linked if r["kind"] == "award-badge"]
    print(f"{len(linked)} of {len(rows)} winners link to us ({len(badge)} with the award badge); {len(new)} new this run; {len(todo)} sites checked")
    for n in new:
        print("NEW:", " | ".join(x or "(no email)" for x in n))


if __name__ == "__main__":
    main()
