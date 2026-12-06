#!/usr/bin/env python3
"""Put the "2026 Award Winner" badge on each winner's profile page (2026-11-04). A post-step; idempotent.

Reads data/awards/2026.json (scripts/build_awards_2026.py). The block sits between AWARD-WINNER-START/END, before the profile photo, and shows
one shield per category the company won in that city, with a line saying how it was chosen and a link to the winners page.
It does NOTHING until the awards JSON has "live": true (set LIVE = True in build_awards_2026.py at launch), so winners are not announced early.
--preview applies it anyway (for a look, then git checkout the pages); --only <text> limits it to profile URLs containing the text; --remove strips every block.
Usage: python3 scripts/add_award_badges.py [--preview] [--only on/hamilton] [--remove]"""
import argparse
from urllib.parse import quote
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S, E_ = "<!-- AWARD-WINNER-START -->", "<!-- AWARD-WINNER-END -->"
LABEL = {"heat-pump": "heat pump", "battery": "home battery", "solar": "solar"}
BLOCK_RE = re.compile(re.escape(S) + r".*?" + re.escape(E_) + r"\n?", re.S)
ANCHORS = [r"<!-- PROFILE-PHOTO-START -->", r'<aside class="ip-programs"', r'<section class="ip-kind">']


def phrase(i, cap=True):
    """'One of the top 3 heat pump installers in X' when the city has three winners, else 'A top-rated heat pump installer in X'."""
    lab, city = LABEL[i["sv"]], i["city"]
    s = f"one of the top 3 {lab} installers in {city}" if i.get("n", 3) >= 3 else f"a top-rated {lab} installer in {city}"
    return s[0].upper() + s[1:] if cap else s


def block(items, year, prof):
    """The public panel is a clean banner: shield, headline, one line saying how it was chosen. The how-to-show-it tools (copy badge, email to
    a web person, social caption) are for the owner and live in a collapsed 'Own this company?' section; the winner email carries the same."""
    badges = "".join(f'<a href="/installers/awards/{year}/{i["sv"]}/#{i["slug"]}"><img src="/assets/awards/shield-{i["sv"]}-{year}.svg" width="140" height="145" alt="Award Winner {year}: {LABEL[i["sv"]]} installers in {i["city"]}"></a>' for i in items)
    lines = "".join(f'<p class="aw-band-p">{phrase(i)}, picked from {i["companies"]} companies ranked by Google reviews. '
                    f'<a href="/installers/awards/{year}/{i["sv"]}/#{i["slug"]}">See all the {i["city"]} winners</a>.</p>' for i in items)
    first = items[0]
    # Link-back target: the winners page (indexable), not the noindex profile. The pasted badge uses the PNG, which every site builder accepts (SVG is often refused).
    sv0, city0 = first["sv"], first["city"]
    target = f"https://homepowerrebate.com/installers/awards/{year}/{sv0}/#{first['slug']}"
    alt = f"HomePowerRebate.com {year} Award Winner: {phrase(first, False)}"
    badge = (f'<a href="{target}" rel="noopener"><img src="https://homepowerrebate.com/assets/awards/shield-{sv0}-{year}.png" width="150" height="162" alt="{alt}" style="border:0"></a>')
    esc = badge.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    mail_body = (f"Hi,\n\nWe were named {phrase(first, False)} in the {year} HomePowerRebate Best Installers awards. "
                 f"Could you add the badge below to our website (home page or footer is perfect)? It links to {target}\n\n"
                 f"Easiest way: open {{prof_url}}, open the Own this company section, press the Copy badge button, then paste it into the page editor where you want it.\n\n"
                 f"Or paste this code into an HTML block:\n{badge}\n")
    mailto = "mailto:?subject=" + quote(f"Please add our {year} award badge to the website") + "&body=" + quote(mail_body.replace("{prof_url}", "https://homepowerrebate.com" + prof))
    copy_js = ("var d=document.getElementById('award-badge-copy'),b=this,h=d.innerHTML;function done(ok){b.textContent=ok?'Copied! Now paste it into your website':'Press Ctrl+C (or Cmd+C) to copy';if(window.gtag&&ok)gtag('event','award_badge_copy',{page_path:location.pathname})}"
               "function sel(){var r=document.createRange();r.selectNodeContents(d);var s=getSelection();s.removeAllRanges();s.addRange(r);var ok=false;try{ok=document.execCommand('copy')}catch(e){}if(ok)s.removeAllRanges();done(ok)}"
               "if(navigator.clipboard&&window.ClipboardItem){navigator.clipboard.write([new ClipboardItem({'text/html':new Blob([h],{type:'text/html'}),'text/plain':new Blob([d.querySelector('a').href],{type:'text/plain'})})]).then(function(){done(true)},sel)}else{sel()}")
    btn = "display:inline-block;margin:8px 8px 0 0;padding:12px 18px;border:0;border-radius:999px;background:#0d4f5c;color:#fff;font:700 15px 'Inter Tight',sans-serif;cursor:pointer;text-decoration:none"
    snippet = (f'<b>Show it on your website. No coding.</b>'
               f'<p style="margin:6px 0">1. Press <b>Copy badge</b>. 2. Open your website editor (Wix, Squarespace, WordPress, GoDaddy and others). 3. Paste it where you want it, like your home page or footer. It also works pasted into an email signature.</p>'
               f'<div id="award-badge-copy" style="display:inline-block;padding:6px;background:#fff">{badge}</div><br>'
               f'<button type="button" style="{btn}" onclick="{copy_js}">Copy badge</button>'
               f'<a href="{mailto}" style="{btn.replace("#0d4f5c", "#d4751c")}">Email this to my web person</a>'
               f'<a href="/assets/awards/shield-{sv0}-{year}.png" download style="{btn.replace("#0d4f5c", "#6b8e7f")}">Download the image</a>'
               f'<details style="margin-top:10px"><summary style="cursor:pointer">For web developers: the HTML code</summary>'
               f'<textarea readonly rows="4" style="width:100%;font:12px monospace" onclick="this.select()">{esc}</textarea></details>')
    first_sv = items[0]["sv"]
    cap = (f'We just won a {year} HomePowerRebate Award as {phrase(items[0], False)}! '
           f'Thank you to every customer who took the time to leave us a {items[0]["rating"]:.1f}-star review. https://homepowerrebate.com{prof}').replace("&", "&amp;").replace('"', "&quot;")
    png = "".join(f'<a href="/assets/awards/share-{i["sv"]}-{year}.png" download style="margin-right:12px">Download the {LABEL[i["sv"]]} badge (PNG)</a>' for i in items)
    snippet += (f'<details style="margin-top:8px"><summary style="cursor:pointer;font-weight:600">Share it on Facebook, Instagram and your Google Maps profile</summary>'
                f'<p style="margin:6px 0">Save the square image, then post it with this caption on Facebook, Instagram or LinkedIn. For your Google Maps profile: search your company name on Google while signed in, tap Add update, add the image and paste the caption. The same image works in an email signature or on a quote.</p>'
                f'<p style="margin:6px 0">{png}</p><textarea readonly rows="4" style="width:100%;font:13px sans-serif" onclick="this.select()">{cap}</textarea></details>')
    return (f'{S}<section class="aw-panel" aria-label="Award winner {year}"><div class="aw-band-shields">{badges}</div>'
            f'<div><span class="aw-band-k">{year} Award Winner</span><b class="aw-band-t">Top-rated in {items[0]["city"]}</b>{lines}'
            f'<details class="aw-kit" id="badge"><summary>Own this company? Get your badge</summary><div class="aw-kit-in">{snippet}</div></details><script>if(location.hash==="#badge"){{var k=document.getElementById("badge");if(k){{k.open=true;k.scrollIntoView()}}}}</script></div></section>{E_}\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    d = json.loads((ROOT / "data" / "awards" / "2026.json").read_text(encoding="utf-8"))
    year = d["year"]
    if a.remove:
        n = 0
        for f in (ROOT / "installers" / "profiles").rglob("index.html"):
            s = f.read_text(encoding="utf-8")
            t = BLOCK_RE.sub("", s)
            if t != s:
                f.write_text(t, encoding="utf-8")
                n += 1
        print(n, "badge blocks removed")
        return
    if not d.get("live") and not a.preview:
        print("awards are not live: nothing to do (use --preview to look at it)")
        return
    by = defaultdict(list)
    for sv, cities in d["winners"].items():
        for c in cities:
            for w in c["winners"]:
                if w["profile"] and a.only in w["profile"]:
                    by[w["profile"]].append({"sv": sv, "city": c["city"], "slug": c["slug"], "companies": c["companies"], "rating": w["rating"], "n": len(c["winners"])})
    done = missing = 0
    for prof, items in by.items():
        f = ROOT / prof.strip("/") / "index.html"
        if not f.exists():
            missing += 1
            continue
        s = f.read_text(encoding="utf-8")
        blk = block(sorted(items, key=lambda i: i["sv"]), year, prof)
        if S in s:
            new = BLOCK_RE.sub(lambda m: blk, s, count=1)
        else:
            pos = next((m.start() for pat in ANCHORS for m in [re.search(pat, s)] if m), -1)
            if pos < 0:
                missing += 1
                continue
            new = s[:pos] + blk + s[pos:]
        if new != s:
            f.write_text(new, encoding="utf-8")
            done += 1
    print(f"{done} profile pages updated, {missing} without a page or anchor ({len(by)} winning companies)")


if __name__ == "__main__":
    main()
