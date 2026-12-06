#!/usr/bin/env python3
"""Awards 2026 winner emails, v2 (2026-12-06): a fun HTML email per winning company. SENDS NOTHING.

Reads data/awards/2026.json (winners) and the ranking rows (city median reviews). Writes, under data/awards/emails/:
  <n>-<slug>.htm    the HTML email (.htm on purpose: the nav/footer restamp rewrites every .html file under the repo) (inline CSS, tables; the shield is an inline attachment, cid:att0)
  <n>-<slug>.txt    the plain-text alternative
  index.tsv         to, subject, html, txt, shield png, share png, already-contacted flag, awards
  preview.htm       the first email, ready to open in a browser (images point at the local assets)
  skipped.tsv       companies not emailed and why (junk address, suppressed, blocked, no profile page)
Gmail drafts remove remote images, so each draft attaches the shield inline (cid:att0) and the square social image as a normal
attachment (att1): save it, post it on Facebook or Instagram. No price or 'free' wording (house rule for installer emails).
Usage: python3 scripts/build_awards_emails.py"""
import csv
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_installer_rankings as br  # noqa: E402

MAIN = Path("/Users/sammenard/Downloads/Powerrebate")
SING = {"heat-pump": "heat pump", "battery": "home battery", "solar": "solar"}
SITE = "https://homepowerrebate.com"
OUT = ROOT / "data" / "awards" / "emails"
JUNK = re.compile(r"(wixpress|sentry|noreply|no-reply|donotreply|@example\.|^example@|godaddy|domain\.com|\.png$|\.jpg$|u003e)", re.I)
e = html.escape

d = json.loads((ROOT / "data/awards/2026.json").read_text(encoding="utf-8"))
wins = sum(len(c["winners"]) for v in d["winners"].values() for c in v)
n_cities = len({(c["region"], c["slug"]) for v in d["winners"].values() for c in v})
n_loc = int(re.search(r'data-city-count="(\d+)"', (ROOT / 'index.html').read_text(encoding='utf-8')).group(1))  # the count the homepage shows

suppress = set()
for f in (MAIN / "outreach" / "suppress.txt", ROOT / "outreach" / "suppress.txt"):
    if f.exists():
        suppress |= {x.strip().lower() for x in f.read_text().splitlines() if x.strip()}
blocked = set()
bf = ROOT / "data" / "installer-blocklist.json"
if bf.exists():
    blocked = {(b.get("email") or "").lower() for b in json.loads(bf.read_text()) if b.get("email")}
    blocked |= {(b.get("name") or "").lower() for b in json.loads(bf.read_text())}
sent = set()
sf = MAIN / "outreach" / "sent.csv"
if sf.exists():
    sent = {r["email"].lower() for r in csv.DictReader(sf.open())}

rows = br.load_rows()
by_city = defaultdict(list)
for r in rows:
    by_city[(r["service"], r["region"], br.display_name(r["city"]))].append(r)

comp = defaultdict(lambda: {"awards": [], "email": "", "profile": ""})
for sv, cs in d["winners"].items():
    for c in cs:
        pool = by_city.get((sv, c["region"], c["city"])) or []
        med = median(r["reviews"] for r in pool) if pool else None
        for w in c["winners"]:
            x = comp[(c["region"], w["name"])]
            x["email"] = x["email"] or (w.get("email") or "")
            x["profile"] = x["profile"] or w["profile"]
            key = (sv, c["city"])
            if not any((a["sv"], a["city"]) == key for a in x["awards"]):
                x["awards"].append({"sv": sv, "city": c["city"], "slug": c["slug"], "rating": w["rating"], "reviews": w["reviews"], "median": med, "n": c["companies"], "nw": len(c["winners"])})


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def build(name, x):
    a = max(x["awards"], key=lambda a: a["reviews"])
    sv, city = a["sv"], a["city"]
    trade = SING[sv]
    TRADE = trade.title()
    prof = SITE + x["profile"] + "#badge"
    win_url = SITE + x["profile"]  # badge code, Facebook link and caption point at the company's own profile page (2026-12-06, Sam)
    more = len(x["awards"]) - 1
    also = f" (and {more} more win{'s' if more > 1 else ''}, see below)" if more > 0 else ""
    top3 = a["nw"] >= 3
    HEAD = f"Top 3 {TRADE} Installer in {city}" if top3 else f"Top-Rated {TRADE} Installer in {city}"
    ONE = f"One of the Top 3 {TRADE} Installers in {city}," if top3 else f"A Top-Rated {TRADE} Installer in {city},"
    caption = (f"We won a 2026 HomePowerRebate Award! 🏆 {ONE} picked from Google reviews. "
               f"Thank you to every customer who left us a {a['rating']:.1f}-star review! {win_url}")
    subject = f"🏆 You won! {name} is a {HEAD}"
    # only brag about the median when the winner is above it (a winner with 55 reviews in a city that typically has 107 reads badly)
    med = f"The typical {city} company has about {int(a['median'])}. " if a["median"] and a["reviews"] >= a["median"] else ""
    from urllib.parse import quote
    alt = f"HomePowerRebate.com 2026 Award Winner: {HEAD.lower()}"
    code = (f'<a href="{win_url}" rel="noopener"><img src="{SITE}/assets/awards/shield-{sv}-2026.png" width="150" height="162" alt="{alt}" style="border:0"></a>')
    fb = "https://www.facebook.com/sharer/sharer.php?u=" + quote(win_url, safe="")
    gsearch = "https://www.google.com/search?q=" + quote(f"{name} {city}")
    web_person = ("mailto:?subject=" + quote("Please add our 2026 award badge to the website") + "&body="
                  + quote(f"Hi, we won a 2026 HomePowerRebate Award. Please add this badge to the home page or footer and link it. Paste this code into an HTML or custom code block:\n\n{code}\n\nThanks!"))
    rest_inline = ""
    if more > 0:
        extra = [f"{SING[v['sv']].title()} in {v['city']}" for v in x["awards"] if v is not a]
        rest_inline = f"<b>You also won:</b> {e(', '.join(extra))}. Each has its own badge on your badge page."

    def step(icon, title, body, button=None):
        btn = (f'<p style="margin:12px 0 0"><a href="{button[1]}" style="display:inline-block;background:#d4751c;color:#ffffff;text-decoration:none;font-weight:700;'
               f'font-size:16px;padding:12px 22px;border-radius:999px">{button[0]}</a></p>') if button else ""
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="card" bgcolor="#ffffff" style="margin:0 0 14px;background:#ffffff;border:1px solid #e3dacb;border-radius:14px"><tr>'
                f'<td width="64" valign="top" style="padding:18px 0 18px 18px;font-size:30px;line-height:1;color:#d4751c;font-family:Georgia,serif;font-weight:700">{icon}</td>'
                f'<td valign="top" class="tx" style="padding:16px 18px 18px 10px;color:#0a2a2e;font-size:16px;line-height:1.5"><b class="hd" style="font-family:Georgia,serif;font-size:20px;color:#08363f">{title}</b><br>{body}{btn}</td></tr></table>')

    cap_box = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:6px 0 18px"><tr><td class="cap" bgcolor="#fff3e2" style="background:#fff3e2;border:2px dashed #e88a2e;'
               f'border-radius:12px;padding:14px 16px;font-size:15px;line-height:1.5;color:#0a2a2e"><b style="color:#a4540a">Your ready-made caption (copy it, post it):</b><br>{e(caption)}</td></tr></table>')

    body = f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark"><style>:root{{color-scheme:light dark;supported-color-schemes:light dark}}@media (prefers-color-scheme:dark){{.pg{{background:#0e1c1f!important}}.card{{background:#17292c!important;border-color:#2c4448!important}}.tx{{color:#efe9de!important}}.mu{{color:#a9bdbb!important}}.hd{{color:#ffd9ae!important}}.cap{{background:#33220f!important;border-color:#e88a2e!important;color:#f6e7d2!important}}.cap b{{color:#ffc27a!important}}.code{{background:#0a1416!important;color:#cfe0dd!important}}.lk{{color:#7fd0dc!important}}.bd{{background:#17292c!important}}}}</style><title>{e(subject)}</title></head>
<body class="pg" bgcolor="#faf7f2" style="margin:0;padding:0;background:#faf7f2;font-family:Arial,Helvetica,sans-serif">
<div style="display:none;max-height:0;overflow:hidden;color:#faf7f2">Three one-click steps: post it, put it on your website, add it to Google. 5 minutes.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="pg" bgcolor="#faf7f2" style="background:#faf7f2"><tr><td align="center" style="padding:18px 10px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" class="pg" bgcolor="#faf7f2" style="width:100%;max-width:600px;background:#faf7f2">
<tr><td bgcolor="#08363f" style="background:#08363f;border-radius:18px 18px 0 0;padding:22px 28px 0;color:#fff;font-size:15px;letter-spacing:.04em">
<b style="font-family:Georgia,serif;font-size:20px">Home<span style="color:#e88a2e">Power</span>Rebate</b> &nbsp;<span style="color:#cfe0dd">presents the 2026 Best Installers</span></td></tr>
<tr><td align="center" bgcolor="#08363f" style="background:#08363f;padding:10px 28px 6px"><img src="cid:att0" width="180" alt="2026 Award Winner badge: {e(HEAD)}" style="display:block;border:0"></td></tr>
<tr><td align="center" bgcolor="#08363f" style="background:#08363f;padding:6px 28px 30px;color:#ffffff">
<div style="font-family:Georgia,serif;font-size:46px;line-height:1.05;font-weight:700">You won! 🏆</div>
<div style="margin-top:10px;font-size:19px;line-height:1.35;color:#ffd9ae"><b>{e(name)}</b><br>{e(HEAD)}{e(also)}</div></td></tr>
<tr><td bgcolor="#e88a2e" style="background:#e88a2e;padding:0"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td align="center" style="padding:14px 6px;color:#0a2a2e;border-right:1px solid #f4b574"><b style="font-size:24px">{a['rating']:.1f}★</b><br><span style="font-size:13px">Google rating</span></td>
<td align="center" style="padding:14px 6px;color:#0a2a2e;border-right:1px solid #f4b574"><b style="font-size:24px">{a['reviews']:,}</b><br><span style="font-size:13px">Google reviews</span></td>
<td align="center" style="padding:14px 6px;color:#0a2a2e"><b style="font-size:24px">1 of {a['n']}</b><br><span style="font-size:13px">picked in {e(city)}</span></td></tr></table></td></tr>
<tr><td class="pg tx" bgcolor="#faf7f2" style="background:#faf7f2;padding:24px 28px 8px;color:#0a2a2e;font-size:17px;line-height:1.55">
<p style="margin:0 0 6px">Hi {e(name)} team,</p>
<p style="margin:0 0 6px">Customers pick winners here, not us: we ranked every installer on Google reviews. Nobody paid and nobody applied. {med}{('You have ' + format(a['reviews'], ',') + '. ') if med else ''}{rest_inline}</p>
<h2 class="hd" style="margin:20px 0 4px;font-family:Georgia,serif;font-size:26px;color:#08363f">Three things to do today (5 minutes)</h2>
<p class="mu" style="margin:0 0 14px;font-size:15px;color:#4a5f62">Homeowners check reviews and badges before they call.</p>
{step("1", "Post it on Facebook", "One click opens Facebook with your winner page ready to share. Paste the caption below and press Post. Your badge image is attached to this email if you also want it on Instagram.", ("Share on Facebook", fb))}
{cap_box}
{step("2", "Put the badge on your website", "Paste this code into an HTML or custom code block on your home page or footer. It links back to your winner page.", ("Open my badge page (one-tap Copy badge)", prof))}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:-4px 0 6px"><tr><td class="code" bgcolor="#f1ece2" style="background:#f1ece2;border-radius:10px;padding:12px 14px;font-family:Consolas,Menlo,monospace;font-size:12px;line-height:1.45;color:#0a2a2e;word-break:break-all">{e(code)}</td></tr></table>
<p style="margin:0 0 16px;font-size:15px"><a href="{web_person}" class="lk" style="color:#0d4f5c;font-weight:700">Someone else runs your website? Email them this code in one click.</a></p>
{step("3", "Add it to your Google profile", "Search your company name on Google while signed in to your business account. Tap <b>Add update</b>, add the badge image and paste the same caption. It shows on Google Maps, where customers compare you.", ("Search my company on Google", gsearch))}
<h2 class="hd" style="margin:22px 0 8px;font-family:Georgia,serif;font-size:22px;color:#08363f">Then reply "posted"</h2>
<p style="margin:0 0 14px">Reply with the link to your post or page so I can say thanks. It takes ten seconds.</p>
<p class="mu" style="margin:0 0 14px;font-size:15px;color:#4a5f62">Also works on a truck wrap, a quote, an invoice or your email signature. All {wins} wins in {n_cities} cities: <a href="{SITE}/installers/awards/2026/" class="lk" style="color:#0d4f5c">see the winners</a>. HomePowerRebate is the home energy rebate guide homeowners in {n_loc} cities across Canada and the US use to find rebates and local companies.</p>
<p style="margin:0 0 14px">Congrats to the whole crew,<br><b>Sam Menard</b><br>President, HomePowerRebate</p>
<p class="mu" style="margin:22px 0 28px;font-size:13px;line-height:1.5;color:#4a5f62">If anything on your listing needs a tweak, reply and I'll fix it right away. If you'd rather not be listed, say the word and I'll remove you the same day.</p>
</td></tr></table></td></tr></table></body></html>'''

    plain = (f"You won! {name} is a {HEAD}.{also}\n\n"
             f"Hi {name} team,\n\nCustomers pick winners here, not us: we ranked every installer on Google reviews. Nobody paid and nobody applied. {med}You have {a['reviews']:,} Google reviews at {a['rating']:.1f} stars.\n\n"
             f"THREE THINGS TO DO TODAY (5 minutes)\n\n"
             f"1) Post it on Facebook. One click opens Facebook with your winner page ready:\n   {fb}\n   Caption to paste:\n   {caption}\n   (Your badge image is attached if you also want Instagram.)\n\n"
             f"2) Put the badge on your website. Paste this into an HTML or custom code block on your home page or footer:\n   {code}\n   Or open {prof} and press Copy badge.\n\n"
             f"3) Add it to your Google profile. Search your company name on Google while signed in, tap Add update, add the badge image and paste the caption:\n   {gsearch}\n\n"
             f"Then reply \"posted\" with the link so I can say thanks.\n\nAll {wins} wins in {n_cities} cities: {SITE}/installers/awards/2026/\n\n"
             f"Congrats to the whole crew,\nSam Menard\nPresident, HomePowerRebate\n\n"
             f"If anything on your listing needs a tweak, reply and I'll fix it right away. If you'd rather not be listed, say the word and I'll remove you the same day.\n")
    return subject, body, plain, sv


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*"):
        f.unlink()
    idx, skipped = [], []
    n = 0
    for (region, name), x in sorted(comp.items(), key=lambda i: (i[0][0], i[0][1].lower())):
        em = x["email"].strip().lower()
        why = ("no email" if "@" not in em else "junk address" if JUNK.search(em) else "on suppression list" if em in suppress
               else "on blocklist" if em in blocked or name.lower() in blocked else "no profile page yet" if not x["profile"] else "")
        if why:
            skipped.append([name, region, em, why])
            continue
        n += 1
        subject, body, plain, sv = build(name, x)
        stem = f"{n:03d}-{slugify(name)}"
        (OUT / f"{stem}.htm").write_text(body, encoding="utf-8")
        (OUT / f"{stem}.txt").write_text(plain, encoding="utf-8")
        idx.append([em, subject, f"{stem}.htm", f"{stem}.txt", f"assets/awards/shield-{sv}-2026.png", f"assets/awards/share-{sv}-2026.png",
                    "already-contacted" if em in sent else "", "; ".join(f"{SING[a['sv']]} {a['city']}" for a in x["awards"])])
    with (OUT / "index.tsv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["to", "subject", "html", "txt", "shield_png", "share_png", "flag", "awards"])
        w.writerows(idx)
    with (OUT / "skipped.tsv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["company", "region", "email", "why"])
        w.writerows(skipped)
    if idx:
        first = (OUT / idx[0][2]).read_text(encoding="utf-8").replace("cid:att0", "../../../" + idx[0][4])
        (OUT / "preview.htm").write_text(first, encoding="utf-8")
    from collections import Counter
    print(len(idx), "emails;", sum(1 for r in idx if r[6]), "already contacted by outreach;", len(skipped), "skipped:", dict(Counter(s[3] for s in skipped)))


if __name__ == "__main__":
    main()
