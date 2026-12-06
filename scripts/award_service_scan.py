#!/usr/bin/env python3
# COPY of scripts/audit_installer_services.py (branch audit-installer-services, not merged to main), used by discover_award_candidates.py only for scan().
"""Audit installer rankings: does each company's own website show the service it is ranked for? (added 2026-10-20)

Rankings come from Google Maps ratings by city, which cannot show that a company does a service
(S2S Electric was ranked for batteries with no battery work; Thrive Energy is an energy advisor, not a solar installer).
This reads each website once, counts mentions of every service, caches the result, and lists every ranked company
whose site gives no evidence for the category, plus companies that look like advisors, inspectors, realtors or
unrelated trades. It changes nothing on the site and emails no one. Flags are leads, not verdicts: check each one by
hand on its website (sites are down, blocked or JS-rendered more often than they are wrong) and then remove only the
clear mismatches with the CSV row + data/installer-cleanup-log.csv.

  python3 scripts/audit_installer_services.py              # scan new sites, write the report
  python3 scripts/audit_installer_services.py --refresh    # re-read every site
  python3 scripts/audit_installer_services.py --recheck-flagged   # re-read only sites behind current flags (monthly)
  python3 scripts/audit_installer_services.py --categories solar,battery   # limit categories (default: all)
  python3 scripts/audit_installer_services.py --no-fetch   # report from the cache only

Cache: data/installer-service-evidence.json (keyed by website domain). Report: data/reports/installer-services/<date>.csv
Each row: verdict (no-evidence, looks-like-<kind>, unverifiable, ok), region, city, category, rank, name, website, evidence.
Hand-checked results go in data/installer-service-reviews.json: {"<domain>|<category>": {"verdict": "mismatch|ok|unclear", "note": "...", "date": "..."}}
and override the automatic verdict in the report.
"""
import argparse
import csv
import gzip
import zlib
import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
CACHE = ROOT / "data" / "installer-service-evidence.json"
REVIEWS = ROOT / "data" / "installer-service-reviews.json"
REPORTS = ROOT / "data" / "reports" / "installer-services"
CTX = ssl.create_default_context()
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36 HomePowerRebate-directory-audit"

# category -> regex proving the company does that work
SERVICE = {
    "solar": r"solar|photovoltaic|\bpv\b",
    "battery": r"batter(?:y|ies)|powerwall|energy storage|storage system|backup power|enphase|\bess\b|sonnen|pwrcell|franklin ?wh|whole[- ]home backup",
    "heat-pump": r"heat ?pumps?|mini-?splits?|ductless|\bhvac\b|air[- ]source|geothermal|ground[- ]source|furnace|air conditioning",
    "insulation": r"insulat|spray ?foam|attic|blown[- ]in|cellulose|weatherization|weatherisation|air ?seal",
}
# stricter proof used by the awards (added 2026-12-06): bare "battery" is a car battery and "hvac" or "furnace" is not a heat pump
STRICT = {
    "battery-strict": r"powerwall|home batter|solar batter|battery (?:storage|backup|system|bank)|backup batter|energy storage|storage batter|enphase|sonnen|pwrcell|franklin ?wh|whole[- ]home backup",
    "heat-pump-strict": r"heat ?pumps?|mini-?splits?|ductless|air[- ]source|geothermal|ground[- ]source",
}
# what a non-installer looks like; counted in the title, meta description, headings and company name
LOOKS = {
    "advisor": r"energy advisor|energy auditor|energy audit|energuide|home energy (?:assessment|rating|evaluation)|energy consultant|hers rater|home energy score",
    "inspector": r"home inspect|property inspect|building inspect",
    "realtor": r"real estate|realtor|realty|mortgage|property management",
    "consultant": r"consulting|consultants|\bconsultancy\b",
    "unrelated": r"\blaw (?:firm|office)|lawyer|accountant|accounting|dental|dentist|restaurant|salon|photograph|landscap|cleaning service|moving company|web design|marketing agency|insurance",
}
FETCH_LINKS = re.compile(r'href=["\']([^"\'#]*(?:solar|batter|storage|powerwall|heat-?pump|hvac|insulat|service|product|what-we-do|residential|about)[^"\'#]*)["\']', re.I)
SKIP_EXT = re.compile(r"\.(?:pdf|jpg|jpeg|png|gif|webp|svg|zip|mp4|docx?)(?:\?|$)", re.I)


def domain(url):
    u = str(url or "").strip().lower()
    if not u:
        return ""
    if "//" not in u:
        u = "https://" + u
    d = urllib.parse.urlparse(u).netloc
    return d[4:] if d.startswith("www.") else d


def fetch(url, limit=600_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8", "Accept-Language": "en-CA,en;q=0.8", "Accept-Encoding": "gzip, deflate"})
    try:
        with urllib.request.urlopen(req, timeout=14, context=CTX) as r:
            ctype = r.headers.get("Content-Type", "")
            if "html" not in ctype and "xml" not in ctype and "text" not in ctype:
                return 0, "", r.geturl()
            raw = r.read(limit)
            enc = r.headers.get("Content-Encoding", "")
            try:
                if "gzip" in enc:
                    raw = gzip.decompress(raw)
                elif "deflate" in enc:
                    raw = zlib.decompress(raw)
            except Exception:
                return r.status, "", r.geturl()
            return r.status, raw.decode("utf-8", "ignore"), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, "", url
    except Exception:
        return 0, "", url


def plain(page):
    page = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))


def head_text(page):
    """Title, meta description, headings: where a company states what it is."""
    bits = re.findall(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    bits += re.findall(r'<meta[^>]+(?:name|property)=["\'](?:description|og:title|og:description|og:site_name)["\'][^>]*content=["\']([^"\']*)', page, re.I)
    bits += re.findall(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:name|property)=["\'](?:description|og:title|og:description)["\']', page, re.I)
    for h in re.findall(r"<h[12][^>]*>(.*?)</h[12]>", page, re.S | re.I)[:8]:
        bits.append(plain(h))
    return re.sub(r"\s+", " ", " ".join(bits))


def count_groups(text, hrefs):
    """Mentions of each service/look group in visible text and in link paths."""
    out = {}
    for k, pat in SERVICE.items():
        out[k] = len(re.findall(pat, text, re.I)) + 3 * len(re.findall(pat, hrefs, re.I))
    for k, pat in STRICT.items():
        out[k] = len(re.findall(pat, text, re.I)) + 3 * len(re.findall(pat, hrefs, re.I))
    return out


def scan(site):
    """Read the homepage, up to 4 relevant inner pages and the sitemap once."""
    base = "https://" + site
    status, page, final = fetch(base)
    if not page and status in (0, 403, 404, 500, 502, 503):
        status2, page2, final2 = fetch("http://" + site)
        if page2:
            status, page, final = status2, page2, final2
    rec = {"checked": date.today().isoformat(), "loaded": bool(page), "status": status, "bytes": len(page)}
    if not page:
        return site, rec
    host = domain(final)
    texts, heads, hrefs_all = [plain(page)], [head_text(page)], []
    hrefs_all += re.findall(r'href=["\']([^"\']+)["\']', page)
    subs = []
    for h in list(dict.fromkeys(FETCH_LINKS.findall(page))):
        u = urllib.parse.urljoin(final, h)
        if u.startswith("http") and domain(u) == host and not SKIP_EXT.search(u) and u.rstrip("/") != final.rstrip("/"):
            subs.append(u)
    # prefer pages whose URL names a service
    subs.sort(key=lambda u: 0 if re.search(r"solar|batter|storage|heat-?pump|hvac|insulat", u, re.I) else 1)
    for u in subs[:4]:
        time.sleep(0.15)
        st, p, _ = fetch(u)
        if p:
            texts.append(plain(p))
            heads.append(head_text(p))
            hrefs_all += re.findall(r'href=["\']([^"\']+)["\']', p)
    time.sleep(0.15)
    st, sm, _ = fetch(urllib.parse.urljoin(final, "/sitemap.xml"), 300_000)
    sitemap_paths = " ".join(re.findall(r"<loc>([^<]+)</loc>", sm)) if sm and "<loc>" in sm else ""
    body = " ".join(texts)
    hrefs = " ".join(hrefs_all) + " " + sitemap_paths
    rec["pages"] = 1 + min(4, len(subs))
    rec["words"] = len(body.split())
    rec["counts"] = count_groups(body, hrefs)
    h = " ".join(heads)
    rec["head"] = h[:260]
    rec["looks"] = {k: len(re.findall(pat, h, re.I)) for k, pat in LOOKS.items()}
    rec["body_looks"] = {k: len(re.findall(pat, body, re.I)) for k, pat in LOOKS.items() if k in ("advisor", "inspector", "realtor")}
    # JS shell: almost no text -> cannot judge
    rec["js_shell"] = rec["words"] < 120
    return site, rec


def load_rows(categories):
    import build_installer_rankings as bir
    rows = bir.load_rows()  # already drops blocked companies
    groups = defaultdict(list)
    for r in rows:
        groups[(r["region"], r["service"], r["city"])].append(r)
    out = []
    for (region, service, city), g in groups.items():
        if categories and service not in categories:
            continue
        ranked = sorted(g, key=bir.score, reverse=True)
        for i, r in enumerate(ranked, 1):
            out.append({**r, "rank": i, "of": len(ranked)})
    return out


def verdict(row, rec):
    svc = row["service"]
    name = row["name"]
    looks_name = {k: bool(re.search(pat, name, re.I)) for k, pat in LOOKS.items()}
    if not row["website"]:
        return "unverifiable", "no website listed"
    if not rec or not rec.get("loaded"):
        return "unverifiable", f"website did not load (status {rec.get('status') if rec else 'n/a'})"
    c = rec.get("counts", {})
    lk = rec.get("looks", {})
    bl = rec.get("body_looks", {})
    kinds = [k for k in LOOKS if lk.get(k) or looks_name.get(k)]
    # an installer category: strong non-installer signal in the title/meta/headings/name and weak service evidence
    if svc in SERVICE:
        have = c.get(svc, 0)
        others = sum(v for k, v in c.items() if k != svc)
        if kinds and have < 3:
            return f"looks-like-{kinds[0]}", f"title/headings/name read as {kinds[0]}; '{svc}' mentions={have}; head: {rec.get('head','')[:140]}"
        if have == 0:
            if rec.get("js_shell"):
                return "unverifiable", f"site is a JS shell ({rec.get('words')} words); could not read services"
            return "no-evidence", f"0 mentions of {svc} on {rec.get('pages')} pages ({rec.get('words')} words); other services mentioned={others}; head: {rec.get('head','')[:140]}"
        if have <= 1 and kinds:
            return f"looks-like-{kinds[0]}", f"only {have} mention of {svc}; title/headings read as {kinds[0]}; head: {rec.get('head','')[:140]}"
        return "ok", f"{svc} mentions={have}"
    # advisor/auditor lists should look like advisors; flag the unrelated ones
    if kinds and kinds[0] in ("realtor", "unrelated"):
        return f"looks-like-{kinds[0]}", f"title/headings/name read as {kinds[0]}; head: {rec.get('head','')[:140]}"
    return "ok", ""


def apply_mismatches():
    """Drop CSV rows for hand-reviewed mismatches (category ranking only; the company is not blocked) and log them."""
    import io
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8")) if REVIEWS.exists() else {}
    bad = {k for k, v in reviews.items() if v.get("verdict") == "mismatch"}
    log = ROOT / "data" / "installer-cleanup-log.csv"
    logged = []
    for f in sorted((ROOT / "installers").glob("*-installers-real.csv")):
        m = re.match(r"(?:[a-z]{2}-)?(heat-pump|solar|insulation|battery|energy-advisor|energy-auditor)-installers-real\.csv$", f.name)
        if not m:
            continue
        cat = m.group(1)
        with f.open(encoding="utf-8", newline="") as fh:  # keep line endings as they are
            lines = fh.read().splitlines(keepends=True)
        keep = [lines[0]]
        for line in lines[1:]:
            r = next(csv.DictReader(io.StringIO(lines[0] + line)), None)
            key = f"{domain(r.get('Website'))}|{cat}" if r else ""
            if key in bad:
                logged.append([f.name, r["Business Name"], r["City"], "removed", f"{reviews[key].get('note', '')} (service audit, {reviews[key].get('date', date.today().isoformat())})"])
                continue
            keep.append(line)
        if len(keep) != len(lines):
            with f.open("w", encoding="utf-8", newline="") as fh:
                fh.write("".join(keep))
    # installers/json/<service>/<city>.json (and <region>/<service>/...) feed the profile generator; strip the same companies
    njson = 0
    for jf in sorted((ROOT / "installers" / "json").rglob("*.json")):
        if jf.parent.name not in SERVICE and jf.parent.name not in ("energy-advisor", "energy-auditor"):
            continue
        raw = jf.read_text(encoding="utf-8")
        try:
            items = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(items, list):
            continue
        keep_items = [it for it in items if not (isinstance(it, dict) and f"{domain(it.get('website'))}|{jf.parent.name}" in bad)]
        if len(keep_items) != len(items):
            njson += len(items) - len(keep_items)
            jf.write_text(json.dumps(keep_items, ensure_ascii=False, indent=2) + ("\n" if raw.endswith("\n") else ""), encoding="utf-8")
    print(f"Removed {njson} installers/json entries")
    if logged:
        with log.open("a", encoding="utf-8", newline="") as fh:
            csv.writer(fh, lineterminator="\n").writerows(logged)
    print(f"Removed {len(logged)} rows; logged in {log.relative_to(ROOT)}")
    for row in logged:
        print("  ", row[0], row[1], row[2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--recheck-flagged", action="store_true")
    ap.add_argument("--retry-unreadable", action="store_true", help="re-read sites that did not load or looked like a JS shell")
    ap.add_argument("--apply", action="store_true", help="remove every row whose hand review (data/installer-service-reviews.json) says mismatch: CSV row + data/installer-cleanup-log.csv; then rebuild rankings and run post_steps.py yourself")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--categories", default="")
    ap.add_argument("--workers", type=int, default=10)
    args = ap.parse_args()
    cats = {c for c in args.categories.split(",") if c}
    if args.apply:
        return apply_mismatches()
    rows = load_rows(cats)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8")) if REVIEWS.exists() else {}

    sites = sorted({domain(r["website"]) for r in rows if r["website"]} - {""})
    if args.recheck_flagged:
        flagged = {domain(r["website"]) for r in rows if r["website"] and verdict(r, cache.get(domain(r["website"])))[0] != "ok"}
        todo = sorted(flagged)
    elif args.retry_unreadable:
        todo = [s for s in sites if s in cache and (not cache[s].get("loaded") or cache[s].get("js_shell"))]
    elif args.refresh:
        todo = sites
    else:
        todo = [s for s in sites if s not in cache]
    if args.no_fetch:
        todo = []
    print(f"{len(rows)} ranked rows, {len(sites)} websites, reading {len(todo)}", file=sys.stderr)
    done = 0
    if todo:
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            for site, rec in ex.map(scan, todo):
                cache[site] = rec
                done += 1
                if done % 100 == 0:
                    print(f"  {done}/{len(todo)}", file=sys.stderr)
                    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")

    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{date.today().isoformat()}.csv"
    counts = defaultdict(int)
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["verdict", "reviewed", "region", "city", "category", "rank", "of", "name", "rating", "reviews", "website", "evidence"])
        for r in sorted(rows, key=lambda r: (r["region"], r["city"], r["service"], r["rank"])):
            d = domain(r["website"])
            v, ev = verdict(r, cache.get(d))
            rv = reviews.get(f"{d}|{r['service']}")
            if rv:
                v, ev = rv["verdict"], f"hand-checked {rv.get('date','')}: {rv.get('note','')}"
            counts[v] += 1
            if v != "ok":
                w.writerow([v, "yes" if rv else "", r["region"], r["city"], r["service"], r["rank"], r["of"], r["name"], r["rating"], r["reviews"], r["website"], ev])
    print(f"Report: {out.relative_to(ROOT)}")
    for k, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {k}: {n}")


if __name__ == "__main__":
    main()
