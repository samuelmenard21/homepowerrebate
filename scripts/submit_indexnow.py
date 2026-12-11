#!/usr/bin/env python3
"""Tell IndexNow engines (Bing, Yandex, Seznam, Naver) which pages are new or changed.

Compares sitemap.xml with an older copy of itself and sends only URLs that are new or whose
<lastmod> moved. Stateless: the older copy comes from git (--since <ref>) or a file (--old).
Google does not use IndexNow.

  python3 scripts/submit_indexnow.py --since HEAD~1            # dry run (default)
  python3 scripts/submit_indexnow.py --since <sha> --send      # really send
  python3 scripts/submit_indexnow.py --all --send              # first-time full submit

Only URLs under https://homepowerrebate.com/ are sent. Max 10,000 per request (IndexNow limit).
"""
import argparse, json, re, subprocess, sys, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "homepowerrebate.com"
KEY = "128e460777465d0f18b1a1d82780a08b"
ENDPOINT = "https://api.indexnow.org/indexnow"
ENTRY = re.compile(r"<url>\s*<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", re.S)


def parse(xml):
    return {m.group(1).strip(): (m.group(2) or "").strip() for m in ENTRY.finditer(xml)}


def changed_urls(new, old):
    return sorted(u for u, lm in new.items() if u.startswith(f"https://{HOST}/") and old.get(u) != lm)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--since", help="git ref holding the previous sitemap.xml")
    g.add_argument("--old", help="path to a previous sitemap.xml")
    g.add_argument("--all", action="store_true", help="submit every sitemap URL")
    ap.add_argument("--send", action="store_true", help="actually POST (default is a dry run)")
    a = ap.parse_args()

    new = parse((ROOT / "sitemap.xml").read_text())
    if a.all:
        old = {}
    elif a.old:
        old = parse(Path(a.old).read_text())
    else:
        r = subprocess.run(["git", "show", f"{a.since}:sitemap.xml"], cwd=ROOT, capture_output=True, text=True)
        old = parse(r.stdout) if r.returncode == 0 else {}
        if r.returncode != 0:
            print(f"no sitemap.xml at {a.since}; treating every URL as new", file=sys.stderr)

    urls = changed_urls(new, old)
    print(f"{len(urls)} of {len(new)} sitemap URLs are new or changed")
    for u in urls[:10]:
        print("  ", u)
    if len(urls) > 10:
        print(f"   ... and {len(urls) - 10} more")
    if not urls:
        return 0
    if not a.send:
        print("dry run: nothing sent (add --send)")
        return 0

    bad = 0
    for i in range(0, len(urls), 10000):
        body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt",
                           "urlList": urls[i:i + 10000]}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                print(f"batch {i // 10000 + 1}: HTTP {resp.status}")
        except urllib.error.HTTPError as e:
            bad += 1
            print(f"batch {i // 10000 + 1}: HTTP {e.code} {e.read()[:200]!r}")
        except Exception as e:
            bad += 1
            print(f"batch {i // 10000 + 1}: {e}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
