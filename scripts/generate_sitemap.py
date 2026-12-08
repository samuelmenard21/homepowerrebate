#!/usr/bin/env python3
"""
Regenerate sitemap.xml from the actual pages on disk — found 2026-09-01 that
the existing sitemap.xml is a static, one-time snapshot from 2026-08-23 that
was never regenerated as the site grew: it had 1,332 URLs while the site
actually has 2,207+ pages (only 322 of 896 installer profiles, 744 of 968
rebate pages, and 82 of 127 blog posts were listed — zero of today's new
content was included at all). A sitemap this incomplete meaningfully slows
discovery/indexing for whatever's missing from it.

Walks the real file tree instead of hand-maintaining a URL list, so it can
be safely re-run after any batch of new pages (a new region, a new blog
post, a new installer scrape) without drifting out of date again.

Priority/changefreq tiers (kept consistent with the existing sitemap's own
scheme, extended to cover categories it was missing):
  1.0  homepage
  0.8  province/state hubs, powerscore hub
  0.7  city hub pages (ca/*/​<city>/index.html, us/*/​<city>/index.html)
  0.65 city/category rebate pages (heat-pump, solar, water-heater, etc.)
  0.6  blog posts, stacking-calculator pages
  0.55 installer profiles
  0.5  powerscore compare pages, questions pages
  0.4  static pages (about, privacy, terms, contact, etc.)

Run from the Powerrebate root:
  python3 scripts/generate_sitemap.py --dry-run   # report counts only
  python3 scripts/generate_sitemap.py             # write sitemap.xml
"""
import argparse
import datetime
import glob
import hashlib
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_URL = "https://homepowerrebate.com"
TODAY = datetime.date.today().isoformat()

EXCLUDE_DIRS = {".git", "node_modules", "scripts", "dist", "reports", "data", ".claude", "installers/photos", "_partials"}

# Dev/template/utility files that live at the repo root or scattered around it
# and are real .html files but were never meant to be crawled — found 2026-09-01
# when an SEO audit's crawl picked these up as if they were live pages and they
# were sitting in a prior sitemap.xml regen. Match by exact filename, not path,
# since these can appear in a few different spots.
EXCLUDE_FILENAMES = {
    "404.html",
    "og-image.html",
    "CITY_PAGE_TEMPLATE_OPTIMIZED.html",
    "ONTARIO_CITY_PAGE_TEMPLATE.html",
    "nav-footer.html",
    # Legacy root-level files kept on disk only so their _redirects rule
    # (each 301s to a different, unrelated slug) still has something to match —
    # the extensionless form of the filename is not their real canonical URL.
    "blog-bc-hydro-vs-fortisbc-rebates.html",
    "blog-furnace-vs-heat-pump-which-qualifies-rebate.html",
    "blog-heat-pump-vs-ac-cost-rebates.html",
    "blog-island-vs-mainland-bc-heat-pump.html",
    "blog-kelowna-vs-kamloops-solar.html",
    # Internal component/dev-preview pages — real files kept for reference but
    # never meant to be public or crawled, found 2026-09-06 by a Search
    # Console audit that was picking them up as if they were live content.
    "city-page-template-with-carousel.html",
    "installer-carousel-component.html",
    "installer-carousel.html",
    "solar-carousel.html",
    "unified-carousel.html",
    "pinterest-pin-templates.html",
    "preview.html",
}


def url_for(path):
    rel = os.path.relpath(path, ROOT)
    if rel == "index.html":
        return "/"
    if rel.endswith("index.html"):
        rel = rel[: -len("index.html")]
    elif rel.endswith(".html"):
        # Cloudflare Pages serves these at the extensionless path and
        # redirects the .html request there — list the canonical URL
        # so the sitemap doesn't send Google to a page that just redirects.
        rel = rel[: -len(".html")]
    if not rel.startswith("/"):
        rel = "/" + rel
    return rel


def classify(rel_path):
    """Return (priority, changefreq) for a given site-relative URL path."""
    p = rel_path

    if p == "/":
        return "1.0", "weekly"
    if p.startswith("/powerscore/compare/"):
        return "0.5", "monthly"
    if p == "/powerscore/" or p.startswith("/powerscore/") and p.count("/") <= 2:
        return "0.8", "weekly"
    if p.startswith("/questions/"):
        return "0.5", "monthly"
    if p.startswith("/blog/"):
        return "0.6", "monthly"
    if p.startswith("/installers/profiles/"):
        return "0.55", "monthly"
    if p.startswith("/installers/"):
        return "0.6", "weekly"
    if p.startswith("/stacking-calculator/"):
        return "0.6", "monthly"

    # ca/<region>/index.html or us/<state>/index.html = province/state hub
    parts = [x for x in p.split("/") if x]
    if parts and parts[0] in ("ca", "us"):
        if len(parts) == 1:
            return "0.8", "weekly"  # /ca/ or /us/ index
        if len(parts) == 2:
            return "0.8", "weekly"  # region hub, e.g. /ca/bc/
        if len(parts) == 3:
            return "0.7", "weekly"  # city hub, e.g. /ca/bc/vancouver/
            # NY has an extra utility segment: /us/ny/<utility>/<city>/
        if len(parts) == 4 and parts[0] == "us" and parts[1] == "ny":
            return "0.7", "weekly"
        return "0.65", "weekly"  # category page, e.g. /ca/bc/vancouver/heat-pump/

    return "0.4", "monthly"


NOINDEX_RE = re.compile(r'<meta\s+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', re.I)


def is_noindex(page_path):
    # A sitemap listing noindex URLs sends Google contradictory signals.
    with open(page_path, encoding="utf-8", errors="ignore") as f:
        return bool(NOINDEX_RE.search(f.read(8192)))


def find_pages():
    pages = []
    for root, dirs, files in os.walk(ROOT):
        rel_root = os.path.relpath(root, ROOT)
        top = rel_root.split(os.sep)[0]
        if top in EXCLUDE_DIRS or rel_root.startswith(".claude"):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
        if "index.html" in files:
            pages.append(os.path.join(root, "index.html"))
        for f in files:
            if f.endswith(".html") and f != "index.html" and f not in EXCLUDE_FILENAMES:
                pages.append(os.path.join(root, f))
    return sorted(set(pages))


def last_changed():
    """Path -> date of the last commit that touched it (git), so <lastmod> reflects real changes.
    Every URL carrying today's date teaches Google to ignore lastmod entirely."""
    import subprocess
    out = subprocess.run(["git", "-C", ROOT, "log", "--name-only", "--format=@%cs", "--no-renames"],
                         capture_output=True, text=True).stdout
    dates, cur = {}, None
    for line in out.splitlines():
        if line.startswith("@"):
            cur = line[1:]
        elif line and line not in dates:
            dates[line] = cur
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain"], capture_output=True, text=True).stdout
    for line in dirty.splitlines():
        dates[line[3:].strip()] = TODAY
    return dates


# Blocks other scripts inject into many pages (quizzes, alert boxes, link boxes, rails). Changing one of them
# on hundreds of pages is not a change to what the page says, so it must not move <lastmod>.
BOILERPLATE_MARKERS = {
    "LEARN", "LEARN-QUIZ", "NATIONAL-QUIZ", "FED-ALERT", "FED-HP", "PROG-ALERT", "YT-EMBED", "CORE-CALC",
    "PAGE-RAIL", "MOBILE-TOC", "HUB-SEARCH", "AEO-SPEAKABLE", "BLOG-PHOTO", "RANKINGS-LINK", "DISCOVERED-LINKS",
    "CITY-COST-BOX", "HPGAS-LINK", "HERO-PRELOAD", "FONT-PRELOAD", "CRITICAL-CSS", "OG-CARD", "PROFILE-QUOTE", "PROFILE-PHOTO", "PROFILE-BADGE",
}
_BLOCK = re.compile(r"<!--\s*([A-Z0-9][A-Z0-9 _-]*?)-START\s*-->.*?<!--\s*\1-END\s*-->", re.S)
ALGO = 2


def _drop_boilerplate(m):
    n = m.group(1).strip()
    return " " if (n in BOILERPLATE_MARKERS or n.endswith("-LINK") or n.endswith("-LINKS")) else m.group(0)


def visible_text(h, algo=ALGO):
    if algo >= 2:
        h = _BLOCK.sub(_drop_boilerplate, h)
    h = re.sub(r"<script.*?</script>|<style.*?</style>|<nav.*?</nav>|<footer.*?</footer>|<!--.*?-->", " ", h, flags=re.S)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", h).strip()


def visible_digest(h, algo=ALGO):
    return hashlib.sha1(visible_text(h, algo).encode("utf-8")).hexdigest()[:16]


# A page's <lastmod> moves only when a lot of its text changed (added 2026-12-07, Sam's rule: do not re-date pages for
# small edits). The state keeps a 48-value MinHash of the page's 4-word phrases as they were when the date last moved;
# the date moves when the estimated share of shared phrases drops below SIMILARITY_FLOOR. Small edits leave the baseline
# alone, so slow drift still adds up and eventually crosses the line.
SIMILARITY_FLOOR = 0.80
_MH = 48


def minhash(text):
    w = text.lower().split()
    sh = {" ".join(w[i:i + 4]) for i in range(max(1, len(w) - 3))}
    sig = [min(int(hashlib.md5(f"{k}|{x}".encode()).hexdigest()[:12], 16) for x in sh) for k in range(_MH)]
    return sig


def similarity(a, b):
    return sum(x == y for x, y in zip(a, b)) / _MH


def content_dates(entries, git_dates):
    """lastmod from the page's visible text, not from commits. Site-wide restamps (menu, footer, link checks) touch thousands of files and would date them all today,
    which teaches Google to ignore lastmod. State is kept in data/sitemap-lastmod.json (git add -f); a page with no state yet starts from its git date.
    Blocks injected into many pages (BOILERPLATE_MARKERS, *-LINK) are ignored. When the recipe changes (ALGO), stored hashes are
    converted in place for pages unchanged since the last run, so a recipe change never re-dates the site."""
    import json
    sp = os.path.join(ROOT, "data", "sitemap-lastmod.json")
    try:
        state = json.load(open(sp))
    except Exception:
        state = {}
    migrate = state.pop("__algo", 1) < ALGO
    out, new_state = {}, {}
    for _, _, _, rel_file in entries:
        try:
            h = open(os.path.join(ROOT, rel_file), encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        text = visible_text(h)
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
        prev = state.get(rel_file)
        if prev and migrate and prev["h"] == visible_digest(h, 1):
            prev = {"h": digest, "d": prev["d"], "m": prev.get("m")}
        if prev and prev["h"] == digest:
            d, entry = prev["d"], dict(prev)
            entry.setdefault("m", minhash(text))
        elif prev and prev.get("m"):
            if similarity(prev["m"], minhash(text)) < SIMILARITY_FLOOR:
                d, entry = TODAY, {"h": digest, "d": TODAY, "m": minhash(text)}
            else:
                d, entry = prev["d"], prev  # small edit: keep the date and the old baseline
        elif prev:
            d, entry = prev["d"], {"h": digest, "d": prev["d"], "m": minhash(text)}  # no baseline yet: start one
        else:
            d = git_dates.get(rel_file, TODAY)
            entry = {"h": digest, "d": d, "m": minhash(text)}
        out[rel_file] = d
        new_state[rel_file] = entry
    new_state["__algo"] = ALGO
    json.dump(new_state, open(sp, "w"), indent=0, sort_keys=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    pages = find_pages()
    skipped_noindex = 0
    entries = []
    by_tier = {}
    for page_path in pages:
        rel_url = url_for(page_path)
        # skip legal/utility pages Google shouldn't waste crawl budget on
        if rel_url in ("/robots.txt",):
            continue
        if is_noindex(page_path):
            skipped_noindex += 1
            continue
        priority, changefreq = classify(rel_url)
        entries.append((rel_url, priority, changefreq, os.path.relpath(page_path, ROOT)))
        by_tier[priority] = by_tier.get(priority, 0) + 1

    entries.sort(key=lambda e: e[0])

    print(f"Found {len(entries)} pages to include (was 1,332 in the stale sitemap).")
    print(f"  skipped {skipped_noindex} noindex pages")
    for tier, count in sorted(by_tier.items(), key=lambda x: -float(x[0])):
        print(f"  priority {tier}: {count} pages")

    if args.dry_run:
        return

    changed = last_changed()
    changed = content_dates(entries, changed)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for rel_url, priority, changefreq, rel_file in entries:
        loc = BASE_URL + rel_url
        lines.append(
            f'  <url><loc>{loc}</loc><lastmod>{changed.get(rel_file, TODAY)}</lastmod>'
            f'<changefreq>{changefreq}</changefreq><priority>{priority}</priority></url>'
        )
    lines.append("</urlset>")

    out_path = os.path.join(ROOT, "sitemap.xml")
    open(out_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"\nWrote {out_path} with {len(entries)} URLs.")


if __name__ == "__main__":
    main()
