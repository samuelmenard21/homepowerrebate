#!/usr/bin/env python3
"""Keep every installer profile's rank, total, rating and review count in step with its ranking page.

A profile says "Ranked #2 of 11 heat pump & hvac installers in Oakland" and "4.9★ from 272 reviews". Those numbers used
to come from old per-city files (installers/json), so they drifted from the ranking pages, which are built from the
current ranking CSVs (installers/<prefix>-<service>-installers-real.csv). This step reads the SAME rows and the SAME
ordering as build_installer_rankings.py (load_rows(), score(), a city group needs MIN_INSTALLERS, rank = place in the
list sorted by score) and rewrites only these numbers on existing pages: the rank line, the header rating, the intro,
the "Listed on Google Business Profile" line, the three meta descriptions, the FAQ answer (visible and JSON-LD) and
the ratings in "Other installers". Nothing else on a page is touched, so it is safe to run site-wide. Idempotent.

  python3 scripts/sync_profile_rankings.py            # fix pages
  python3 scripts/sync_profile_rankings.py --report   # list mismatches, change nothing
  python3 scripts/sync_profile_rankings.py --report --out report.csv

scripts/check_profile_rankings.py (in check_all.py) fails when --report finds anything. Ratings and review counts stay
plain page text: they never feed LocalBusiness, AggregateRating or Review markup (Google Places policy).
"""
import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_installer_rankings as br  # noqa: E402

PROF = ROOT / "installers" / "profiles"
TRADE = {"heat pump & hvac": "heat-pump", "solar": "solar", "home battery": "battery", "insulation": "insulation"}
STAR = r"(?:★|\\u2605)"
RANK = re.compile(r'(Ranked <strong>#)(\d+)( of )(\d+)(</strong> )(.+?)( installers? in )(.+?)( by Google rating)')
_NUM = r"[\d,]+"


def num(s):
    return int(s.replace(",", ""))


def fmt_reviews(n, comma):
    return f"{n:,}" if comma else str(n)


def name_slugs(name):
    """Every folder spelling a profile can have: "&" as "and" or dropped, apostrophe dropped (bruins) or a hyphen (bruin-s)."""
    low = name.lower().strip()
    return {x for x in (br.slugify(name),
                        re.sub(r"[^a-z0-9]+", "-", re.sub(r"[&'’]", "", low)).strip("-"),
                        re.sub(r"[^a-z0-9]+", "-", low).strip("-")) if x}


def index_rows():
    """(rows grouped like the ranking pages, profile lookup) from the current ranking CSVs."""
    rows = br.load_rows()
    hubs = br.city_hubs()
    groups = {}
    for r in rows:
        groups.setdefault((r["region"], r["service"], r["city"]), []).append(r)
    ranked = {}  # (region, service, city) -> rows in ranking order, only cities the ranking pages build
    for k, v in groups.items():
        if len(v) >= br.MIN_INSTALLERS:
            ranked[k] = sorted(v, key=br.score, reverse=True)
    loose = {}  # same key -> any CSV row, even where the city has too few companies for a ranking page
    for r in rows:
        for ns in name_slugs(r["name"]):
            loose.setdefault((r["region"], br.slugify(r["city"]), ns), []).append(r)
    lookup = {}  # (region, city_slug, name_slug) -> {service: (rank, total, row)}
    for (region, service, city), lst in ranked.items():
        hub = br.find_hub(hubs, region, city)
        city_slugs = {br.slugify(city)} | ({hub["slug"]} if hub else set())
        for i, r in enumerate(lst, 1):
            for cs in city_slugs:
                for ns in name_slugs(r["name"]):
                    lookup.setdefault((region, cs, ns), {})[service] = (i, len(lst), r)
    return lookup, loose


def profile_key(f):
    parts = f.relative_to(PROF).parts[:-1]
    return parts  # (region, city, name) or (city, name)


def find_entry(lookup, parts):
    if len(parts) == 3:
        return lookup.get(tuple(parts))
    if len(parts) == 2:
        hits = [v for (reg, c, n), v in lookup.items() if (c, n) == tuple(parts)]
        if len(hits) > 1:
            pref = lookup.get(("bc",) + tuple(parts))
            return pref
        return hits[0] if hits else None
    return None


LABEL = {v: k for k, v in TRADE.items()}


def relabel_trades(t, ranks, entry):
    """Older generators labelled insulation and battery companies "solar". When the page's trade is not one the company is
    ranked for, and exactly one of its installer trades is left unused, name that trade (rank line and FAQ answer)."""
    used = {TRADE.get(m.group(6).lower()) for m in ranks} & set(entry)
    stale = [m for m in ranks if TRADE.get(m.group(6).lower()) not in entry]
    free = [sv for sv in entry if sv in LABEL and sv not in used]
    if not stale:
        return t, ranks, []
    if len(free) < len(stale):
        return t, ranks, [f"trade {stale[0].group(6)} not in ranking data ({sorted(entry)})"]
    pairs = []
    if len(stale) == 1 and len(free) == 1:
        pairs = [(stale[0], free[0])]
    else:  # several stale lines: pair each with the trade whose total matches the line's old total, only if that is unambiguous
        left = list(free)
        for m in stale:
            hit = [sv for sv in left if entry[sv][1] == int(m.group(4))]
            if len(hit) != 1:
                return t, ranks, [f"cannot tell which trade '{m.group(6)}' line means ({sorted(entry)})"]
            left.remove(hit[0])
            pairs.append((m, hit[0]))
    if len({m.group(6) for m, _ in pairs}) != len(pairs):  # same old label twice: replace line by line, in order
        out, pos = [], 0
        for m, sv in sorted(pairs, key=lambda x: x[0].start()):
            out.append(t[pos:m.start()] + m.group(0).replace(f"</strong> {m.group(6)} ", f"</strong> {LABEL[sv]} ", 1))
            pos = m.end()
        t = "".join(out) + t[pos:]
        return t, list(RANK.finditer(t)), []
    for m, sv in pairs:
        old, new = m.group(6), LABEL[sv]
        t = RANK.sub(lambda x: x.group(0).replace(f"</strong> {old} ", f"</strong> {new} ", 1) if x.group(6) == old else x.group(0), t)
        t = re.sub(r"(ranks #\d+ of \d+ )" + re.escape(old) + r"( installers? in )", lambda x: x.group(1) + new + x.group(2), t)
    return t, list(RANK.finditer(t)), []


def rating_text(t, rating, reviews):
    """Rating and review count everywhere a profile shows them (not the rank)."""
    new_r = f"{rating:.1f}"
    # single-trade FAQ answer ("is rated 4.9★ from 12 Google reviews in X")
    t = re.sub(r"(is rated )\d(?:\.\d)?(" + STAR + r" from )" + _NUM + r"( Google reviews in )",
               lambda m: f"{m.group(1)}{new_r}{m.group(2)}{reviews}{m.group(3)}", t)
    # meta descriptions: "— 4.9★ (272 reviews)."
    t = re.sub(r"(— )\d(?:\.\d)?(★ \()" + _NUM + r"( reviews\))", lambda m: f"{m.group(1)}{new_r}{m.group(2)}{reviews}{m.group(3)}", t)
    # header
    t = re.sub(r'(<div class="ip-rating-num">)\d(?:\.\d)?(★</div><div class="ip-rating-count">)' + _NUM + r"( Google reviews)",
               lambda m: f"{m.group(1)}{new_r}{m.group(2)}{reviews:,}{m.group(3)}", t)
    # intro
    t = re.sub(r"(Google Maps rating of )\d(?:\.\d)?(★ from )" + _NUM + r"( reviews)",
               lambda m: f"{m.group(1)}{new_r}{m.group(2)}{reviews}{m.group(3)}", t)
    # vet line
    t = re.sub(r'(<span class="ip-vet-detail">)\d(?:\.\d)?(★ from )' + _NUM + r"( reviews on Google Maps)",
               lambda m: f"{m.group(1)}{new_r}{m.group(2)}{reviews:,}{m.group(3)}", t)
    return t


def fix_escapes(t):
    """Literal "\\u2019" text left by an older FAQ writer: visible text gets the character, JSON-LD gets a single escape (not a double one)."""
    parts = re.split(r"(<script\b.*?</script>)", t, flags=re.S)
    for i, part in enumerate(parts):
        if i % 2:
            parts[i] = re.sub(r"\\\\u([0-9a-fA-F]{4})", r"\\u\1", part)
        else:
            parts[i] = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), part)
    return "".join(parts)


def restore_rank(t, entry):
    """A profile that lost its rank line (no ranking page then) but has one now: put the line and the FAQ wording back."""
    if RANK.search(t):
        return t
    svcs = [sv for sv in entry if sv in LABEL]
    m = re.search(r"is rated (\d(?:\.\d)?" + STAR + r") from (" + _NUM + r") Google reviews in ([^<\"]*?)\.", t)
    h = re.search(r'(<div class="ip-kind-head">\n\s*<h2>[^<]*Rebates This Installer Puts You In Reach Of</h2>\n)(\s*)(</div>)', t)
    if not (svcs and m and h):
        return t
    k, total, _r = entry[svcs[0]]
    city = m.group(3)
    line = f'      <p class="ip-rank">Ranked <strong>#{k} of {total}</strong> {LABEL[svcs[0]]} installers in {city} by Google rating</p>\n'
    t = t[:h.end(1)] + line + t[h.end(1):]
    return re.sub(r"is rated (\d(?:\.\d)?" + STAR + r") from (" + _NUM + r") Google reviews in " + re.escape(city) + r"\.",
                  lambda x: f"ranks #{k} of {total} {LABEL[svcs[0]]} installers in {city} by Google rating, with a {x.group(1)} average from {x.group(2)} Google reviews.", t)


def unranked_text(t, row):
    """A profile whose company has no ranking page (its city has under 3 companies, or it is no longer in our data) must not claim a rank.
    Drop the rank line and say "is rated" in the FAQ; refresh rating and reviews when we still hold a row for the company."""
    t = re.sub(r'[ \t]*<p class="ip-rank">Ranked <strong>.*?</p>\n?', "", t)
    t = re.sub(r"ranks #\d+ of \d+ (?:heat pump (?:&|&amp;) hvac|solar|home battery|insulation) installers? in ([^<\"]*?) by Google rating, with a "
               r"(\d(?:\.\d)?" + STAR + r") average from (" + _NUM + r") Google reviews",
               lambda m: f"is rated {m.group(2)} from {m.group(3)} Google reviews in {m.group(1)}", t)
    if row:
        t = rating_text(t, row["rating"], row["reviews"])
    return t


def sync_text(t, entry):
    """Return (new_text, problems). problems lists what could not be matched; empty when the page is now exact."""
    probs = []
    ranks = list(RANK.finditer(t))
    if not ranks:
        return t, ["no rank line"]
    t, ranks, relabeled = relabel_trades(t, ranks, entry)
    probs.extend(relabeled)
    # the page's first rank line decides the row whose rating and reviews the page shows
    first_svc = TRADE.get(ranks[0].group(6).lower())
    if first_svc not in entry:
        return t, [f"service {ranks[0].group(6)} not in ranking data for this company"]
    _, _, row = entry[first_svc]
    rating, reviews = row["rating"], row["reviews"]
    new_r = f"{rating:.1f}"

    def rank_sub(m):
        svc = TRADE.get(m.group(6).lower())
        if svc not in entry:
            probs.append(f"service {m.group(6)} not in ranking data")
            return m.group(0)
        k, total, _r = entry[svc]
        return f"{m.group(1)}{k}{m.group(3)}{total}{m.group(5)}{m.group(6)}{m.group(7)}{m.group(8)}{m.group(9)}"

    # FAQ answers (visible and JSON-LD): rank, total, rating and review count per trade
    t = re.sub(r"(ranks )#\d+ of \d+ ((?:heat pump (?:&|&amp;) hvac|solar|home battery|insulation))( installers? in [^<\"]*? by Google rating, with a )"
               r"\d(?:\.\d)?(" + STAR + r" average from )(" + _NUM + r")( Google reviews)",
               lambda m: f"{m.group(1)}#{entry[TRADE[m.group(2).replace('&amp;', '&').lower()]][0]} of {entry[TRADE[m.group(2).replace('&amp;', '&').lower()]][1]} "
                         f"{m.group(2)}{m.group(3)}{new_r}{m.group(4)}{reviews}{m.group(6)}"
               if TRADE.get(m.group(2).replace("&amp;", "&").lower()) in entry else m.group(0), t)
    t = RANK.sub(rank_sub, t)
    t = rating_text(t, rating, reviews)
    return t, probs


def nearby_fix(t, entry_by_path):
    """Ratings in "Other installers" follow the linked company's own row."""
    def sub(m):
        e = entry_by_path.get(m.group(2))
        if not e:
            return m.group(0)
        svc = next(iter(e))
        return f"{m.group(1)}{e[svc][2]['rating']:.1f}★"
    return re.sub(r'(<a href="(/installers/profiles/[^"]+/)" class="ip-nearby-item"><span>[^<]*</span><span class="ip-nearby-rating">)\d(?:\.\d)?★', sub, t)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", help="list mismatches and change nothing")
    ap.add_argument("--out", help="with --report: write a CSV")
    args = ap.parse_args(argv)
    lookup, loose = index_rows()
    pages = sorted(PROF.rglob("index.html"))
    entries = {}
    for f in pages:
        e = find_entry(lookup, profile_key(f))
        if e:
            entries["/" + str(f.parent.relative_to(ROOT)) + "/"] = e
    changed, bad, unmatched = [], [], []
    for f in pages:
        path = "/" + str(f.parent.relative_to(ROOT)) + "/"
        e = entries.get(path)
        t = f.read_text(encoding="utf-8")
        if not e:
            unmatched.append(path)
            k = profile_key(f)
            rows = loose.get(tuple(k) if len(k) == 3 else ("bc",) + tuple(k)) or []
            new = nearby_fix(fix_escapes(unranked_text(t, rows[0] if rows else None)), entries)
            if new != t:
                changed.append((path, t, new))
                if not args.report:
                    f.write_text(new, encoding="utf-8")
            continue
        new, probs = sync_text(fix_escapes(restore_rank(t, e)), e)
        new = nearby_fix(new, entries)
        if probs:
            bad.append((path, "; ".join(probs)))
        if new != t:
            changed.append((path, t, new))
            if not args.report:
                f.write_text(new, encoding="utf-8")
    verb = "differ from" if args.report else "fixed to match"
    print(f"{len(pages)} profiles; {len(changed)} {verb} the ranking pages; {len(unmatched)} have no ranking page (rank claim removed); {len(bad)} unresolved.")
    if args.report and args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["profile", "shown_rank", "shown_rating_reviews", "expected_rank", "expected_rating_reviews"])
            for path, old, new in changed:
                g = lambda s: ((lambda m: m and m.group(2) + " of " + m.group(4) or "none")(RANK.search(s)),
                               (re.search(r'ip-rating-num">([\d.]+)', s) or [0, ""])[1] + " / " + (re.search(r'ip-rating-count">([\d,]+)', s) or [0, ""])[1])
                a, b = g(old), g(new)
                w.writerow([path, a[0], a[1], b[0], b[1]])
    if args.report:
        for path, _o, _n in changed[:10]:
            print("  differs:", path)
    for p, why in bad[:10]:
        print("  unresolved:", p, why)
    return 1 if args.report and (changed) else 0


if __name__ == "__main__":
    sys.exit(main())
