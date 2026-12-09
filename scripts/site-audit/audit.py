#!/usr/bin/env python3
"""
Installer site audit tool.

Takes an installer record (name, website, rating, reviews, phone, location)
and produces a scored audit report (JSON + a one-page HTML report).

Usage:
    .venv/bin/python audit.py --json ../../installers/json/maple-ridge.json --out reports
    .venv/bin/python audit.py --json ../../installers/json/maple-ridge.json --limit 5 --out reports
"""
import argparse
import json
import re
import ssl
import socket
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

TIMEOUT = 12
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SiteAuditBot/1.0)"}


def safe_get(url, timeout=TIMEOUT):
    try:
        start = time.time()
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        elapsed = time.time() - start
        return resp, elapsed, None
    except Exception as e:
        return None, None, str(e)


def check_ssl(url):
    parsed = urlparse(url)
    if parsed.scheme != "https":
        # try https version
        try:
            host = parsed.netloc or parsed.path
            ctx = ssl.create_default_context()
            with socket.create_connection((host, 443), timeout=5) as sock:
                with ctx.wrap_socket(sock, server_hostname=host):
                    return True
        except Exception:
            return False
    return True


PLATFORM_SIGNS = [
    ("WordPress", ["wp-content", "wp-includes"]),
    ("Wix", ["wixstatic.com", "wix.com", "_wixcss"]),
    ("Squarespace", ["squarespace.com", "static1.squarespace"]),
    ("GoDaddy Builder", ["wsimg.com", "godaddy.com/websites"]),
    ("Weebly", ["weebly.com", "editmysite.com"]),
    ("Shopify", ["cdn.shopify.com"]),
    ("Webflow", ["webflow.com", "w-webflow"]),
    ("Duda", ["dudaone.com", "multiscreensite.com"]),
    ("HighLevel/ClickFunnels", ["leadconnectorhq.com", "clickfunnels"]),
]
DIY_PLATFORMS = {"Wix", "Squarespace", "GoDaddy Builder", "Weebly", "Duda"}


def detect_platform(html):
    low = html.lower()
    for name, sigs in PLATFORM_SIGNS:
        if any(sig in low for sig in sigs):
            return name
    return "Custom/unknown"


def find_copyright_year(text):
    years = [int(y) for y in re.findall(r"(?:©|&copy;|copyright)[^0-9]{0,15}(?:\d{4}\s*[-–]\s*)?(20\d{2}|199\d)", text, flags=re.I)]
    return max(years) if years else None


def crawl_sitemap(base_url, max_urls=2000):
    """Return (urls, newest_lastmod). Follows robots.txt Sitemap: line and one level of sitemap index."""
    parsed = urlparse(base_url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    candidates = []
    robots, _, _ = safe_get(root + "/robots.txt", timeout=6)
    if robots is not None and robots.status_code == 200:
        candidates += re.findall(r"(?im)^sitemap:\s*(\S+)", robots.text)
    candidates += [root + "/sitemap.xml", root + "/sitemap_index.xml", root + "/wp-sitemap.xml"]
    seen, urls, lastmods, queue = set(), [], [], list(dict.fromkeys(candidates))
    fetched = 0
    while queue and fetched < 12 and len(urls) < max_urls:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        resp, _, _ = safe_get(sm, timeout=8)
        if resp is None or resp.status_code != 200 or "<" not in resp.text[:200]:
            continue
        fetched += 1
        body = resp.text
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body)
        if "<sitemapindex" in body:
            queue += locs
        else:
            urls += locs
            lastmods += re.findall(r"<lastmod>\s*(\d{4}-\d{2}-\d{2})", body)
    return list(dict.fromkeys(urls))[:max_urls], (max(lastmods) if lastmods else None)


FREE_MAIL = {"gmail.com", "yahoo.com", "yahoo.ca", "hotmail.com", "outlook.com", "shaw.ca",
             "telus.net", "icloud.com", "live.com", "msn.com", "aol.com", "me.com", "bell.net", "sympatico.ca"}


def help_needed_score(email, technical, has_ssl, has_sitemap, page_count, newest_lastmod, reviews):
    """Internal 0-100 lead-fit score: higher = more likely to need (and not be able to DIY) this service."""
    pts, why = 0, []
    domain = (email or "").split("@")[-1].lower()
    if domain in FREE_MAIL:
        pts += 20; why.append(f"free-mail address ({domain})")
    if page_count is not None:
        if page_count <= 5:
            pts += 15; why.append(f"only {page_count} pages in sitemap")
        elif page_count <= 15:
            pts += 8; why.append(f"small site ({page_count} pages)")
    elif technical.get("internal_link_count", 0) < 8:
        pts += 10; why.append("no sitemap and few internal pages")
    year = technical.get("copyright_year")
    this_year = datetime.utcnow().year
    if year and this_year - year >= 2:
        pts += 20; why.append(f"copyright {year}")
    elif year and this_year - year == 1:
        pts += 8; why.append(f"copyright {year}")
    if newest_lastmod and int(newest_lastmod[:4]) <= this_year - 2:
        pts += 10; why.append(f"sitemap last updated {newest_lastmod[:4]}")
    if technical.get("platform") in DIY_PLATFORMS:
        pts += 10; why.append(f"DIY platform ({technical['platform']})")
    if not technical.get("has_schema"):
        pts += 5; why.append("no schema")
    if not has_ssl or not technical.get("has_viewport"):
        pts += 10; why.append("no SSL or not mobile-ready")
    if (reviews or 0) < 30:
        pts += 10; why.append(f"{reviews or 0} Google reviews")
    return min(pts, 100), why


def analyze_html(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    findings = {}

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    findings["title"] = title
    findings["title_len"] = len(title)
    findings["has_title"] = bool(title)

    meta_desc = soup.find("meta", attrs={"name": "description"})
    findings["meta_description"] = meta_desc["content"].strip() if meta_desc and meta_desc.get("content") else ""
    findings["has_meta_description"] = bool(findings["meta_description"])

    viewport = soup.find("meta", attrs={"name": "viewport"})
    findings["has_viewport"] = bool(viewport)

    h1s = soup.find_all("h1")
    findings["h1_count"] = len(h1s)
    findings["has_single_h1"] = len(h1s) == 1

    scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
    schema_types = []
    for s in scripts:
        try:
            data = json.loads(s.string or "{}")
            items = data if isinstance(data, list) else [data]
            for item in items:
                t = item.get("@type")
                if t:
                    schema_types.append(t)
        except Exception:
            pass
    findings["schema_types"] = schema_types
    findings["has_schema"] = len(schema_types) > 0
    findings["has_local_business_schema"] = any(
        "LocalBusiness" in t or "HVACBusiness" in t or "Organization" in t for t in schema_types
    )

    text = soup.get_text(" ", strip=True)
    findings["word_count"] = len(text.split())

    body_lower = text.lower()
    findings["mentions_phone"] = bool(re.search(r"\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}", body_lower))

    # city-service page signal: look for internal links containing city/service-like slugs
    host = urlparse(base_url).netloc.lower().removeprefix("www.")
    internal = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].split("#")[0].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        if href.startswith("/") and not href.startswith("//"):
            internal.add(href.rstrip("/"))
        elif urlparse(href).netloc.lower().removeprefix("www.") == host:
            internal.add(urlparse(href).path.rstrip("/"))
    internal.discard("")
    findings["internal_link_count"] = len(internal)

    findings["copyright_year"] = find_copyright_year(text)
    findings["platform"] = detect_platform(html)

    return findings


def check_robots_sitemap(base_url):
    parsed = urlparse(base_url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    robots_resp, _, _ = safe_get(root + "/robots.txt", timeout=6)
    sitemap_resp, _, _ = safe_get(root + "/sitemap.xml", timeout=6)
    has_robots = bool(robots_resp and robots_resp.status_code == 200)
    has_sitemap = bool(sitemap_resp and sitemap_resp.status_code == 200)
    return has_robots, has_sitemap


def score_site(technical, gbp, load_time, has_ssl, has_robots, has_sitemap):
    """
    Weighted 0-100 score. GBP/local signals weighted highest since that's
    what drives calls for a local contractor.
    """
    score = 0
    breakdown = []

    # GBP / reputation (40 pts)
    rating = gbp.get("rating") or 0
    reviews = gbp.get("reviews") or 0
    gbp_pts = 0
    if rating >= 4.5:
        gbp_pts += 15
    elif rating >= 4.0:
        gbp_pts += 10
    elif rating > 0:
        gbp_pts += 5
    if reviews >= 100:
        gbp_pts += 15
    elif reviews >= 30:
        gbp_pts += 10
    elif reviews >= 5:
        gbp_pts += 5
    gbp_pts += 10 if gbp.get("recommended") else 0
    score += gbp_pts
    breakdown.append(("Google reputation (rating/reviews)", gbp_pts, 40))

    # Technical/on-site SEO (35 pts)
    tech_pts = 0
    tech_pts += 5 if has_ssl else 0
    tech_pts += 5 if technical.get("has_viewport") else 0
    tech_pts += 5 if technical.get("has_title") and 10 <= technical.get("title_len", 0) <= 65 else 0
    tech_pts += 5 if technical.get("has_meta_description") else 0
    tech_pts += 5 if technical.get("has_single_h1") else 0
    tech_pts += 5 if load_time is not None and load_time < 2.5 else (2 if load_time is not None and load_time < 5 else 0)
    tech_pts += 5 if technical.get("word_count", 0) >= 300 else 0
    score += tech_pts
    breakdown.append(("On-site technical SEO", tech_pts, 35))

    # Structured data / AEO readiness (15 pts)
    schema_pts = 0
    schema_pts += 8 if technical.get("has_schema") else 0
    schema_pts += 7 if technical.get("has_local_business_schema") else 0
    score += schema_pts
    breakdown.append(("Schema markup / AI-search readiness", schema_pts, 15))

    # Crawlability (10 pts)
    crawl_pts = (5 if has_robots else 0) + (5 if has_sitemap else 0)
    score += crawl_pts
    breakdown.append(("Crawlability (robots.txt / sitemap)", crawl_pts, 10))

    return score, breakdown


def grade_for(score):
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 65:
        return "C"
    if score >= 50:
        return "D"
    return "F"


def build_recommendations(technical, gbp, has_ssl, has_robots, has_sitemap, load_time):
    recs = []
    if not has_ssl:
        recs.append("Site isn't fully secured with SSL (https) — this can hurt rankings and scares off mobile visitors.")
    if not technical.get("has_viewport"):
        recs.append("No mobile viewport tag found — the site likely doesn't resize properly on phones, where most local searches happen.")
    if not technical.get("has_meta_description"):
        recs.append("Missing meta description — Google is writing your search snippet for you instead of you controlling the pitch.")
    if not technical.get("has_single_h1"):
        recs.append("Page headings aren't structured cleanly (missing or multiple H1 tags) — this confuses both Google and AI search tools.")
    if not technical.get("has_schema"):
        recs.append("No structured data (schema markup) — this is exactly what AI tools like ChatGPT and Google AI Overviews read to decide who to recommend. You're invisible to AI search right now.")
    elif not technical.get("has_local_business_schema"):
        recs.append("Has some schema markup but no LocalBusiness schema — missing an easy win for local + AI search.")
    if technical.get("word_count", 0) < 300:
        recs.append("Homepage is thin on content — not enough for Google to understand what you do and where you serve.")
    if load_time and load_time > 3:
        recs.append(f"Site took {load_time:.1f}s to load — slow sites lose mobile visitors before the page even finishes loading.")
    if not has_sitemap:
        recs.append("No sitemap.xml found — makes it harder for Google to fully index your service pages.")
    reviews = gbp.get("reviews") or 0
    if reviews < 30:
        recs.append("Under 30 Google reviews — most homeowners compare review counts before calling, this is limiting trust at a glance.")
    if technical.get("internal_link_count", 0) < 5:
        recs.append("Very few internal links/pages — likely a single-page site with no dedicated pages per service or city, which limits how many searches you can rank for.")
    if not technical.get("mentions_phone"):
        recs.append("Phone number isn't clearly visible on the page text — make sure it matches exactly what's on your Google Business Profile (mismatched name/address/phone across listings quietly hurts local ranking).")
    return recs[:6]  # cap at 6 for a clean one-pager


def audit_installer(installer):
    website = (installer.get("website") or "").strip()
    result = {
        "name": installer.get("name"),
        "location": installer.get("location"),
        "phone": installer.get("phone"),
        "website": website,
        "rating": installer.get("rating"),
        "reviews": installer.get("reviews"),
        "recommended": installer.get("recommended"),
        "specialty": installer.get("specialty"),
        "audited_at": datetime.utcnow().isoformat() + "Z",
    }

    if not website:
        result["error"] = "No website on file"
        result["score"] = None
        return result

    resp, load_time, err = safe_get(website)
    if err or resp is None:
        result["error"] = f"Site unreachable: {err}"
        result["score"] = 0
        result["grade"] = "F"
        result["recommendations"] = ["Website did not load during audit — verify it's still live. An unreachable site loses every visitor who clicks through from Google."]
        return result

    if resp.status_code in (401, 403, 429, 503) or "Checking search engine crawler" in resp.text[:500]:
        result["error"] = f"Blocked by site firewall (HTTP {resp.status_code}) — could not audit; verify manually"
        result["score"] = None
        result["blocked"] = True
        return result

    has_ssl = check_ssl(website)
    has_robots, has_sitemap = check_robots_sitemap(resp.url)
    technical = analyze_html(resp.text, resp.url)
    sitemap_urls, newest_lastmod = crawl_sitemap(resp.url)
    has_sitemap = has_sitemap or bool(sitemap_urls)

    score, breakdown = score_site(
        technical,
        {"rating": installer.get("rating"), "reviews": installer.get("reviews"), "recommended": installer.get("recommended")},
        load_time,
        has_ssl,
        has_robots,
        has_sitemap,
    )
    recs = build_recommendations(technical, installer, has_ssl, has_robots, has_sitemap, load_time)
    page_count = len(sitemap_urls) if sitemap_urls else None
    need_score, need_why = help_needed_score(
        installer.get("email"), technical, has_ssl, has_sitemap, page_count, newest_lastmod, installer.get("reviews"))

    result.update({
        "score": score,
        "grade": grade_for(score),
        "breakdown": breakdown,
        "load_time_sec": round(load_time, 2) if load_time else None,
        "has_ssl": has_ssl,
        "has_robots": has_robots,
        "has_sitemap": has_sitemap,
        "technical": technical,
        "recommendations": recs,
        "site_page_count": page_count,
        "sitemap_newest_lastmod": newest_lastmod,
        "old_urls": sitemap_urls,
        "help_needed_score": need_score,
        "help_needed_reasons": need_why,
        "email_domain": (installer.get("email") or "").split("@")[-1].lower(),
    })
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True, help="Path to region installer JSON file")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()

    installers = json.loads(Path(args.json).read_text())[: args.limit]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for installer in installers:
        print(f"Auditing: {installer.get('name')} ({installer.get('website')})")
        res = audit_installer(installer)
        results.append(res)
        print(f"  -> score={res.get('score')} grade={res.get('grade')}")

    out_file = out_dir / "audit_results.json"
    out_file.write_text(json.dumps(results, indent=2, default=str))
    print(f"\nSaved {len(results)} results to {out_file}")


if __name__ == "__main__":
    main()
