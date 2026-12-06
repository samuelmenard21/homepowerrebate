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
                x["awards"].append({"sv": sv, "city": c["city"], "slug": c["slug"], "rating": w["rating"], "reviews": w["reviews"], "median": med, "n": c["companies"]})


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def build(name, x):
    a = max(x["awards"], key=lambda a: a["reviews"])
    sv, city = a["sv"], a["city"]
    trade = SING[sv]
    TRADE = trade.title()
    win_url = f"{SITE}/installers/awards/2026/{sv}/#{a['slug']}"
    prof = SITE + x["profile"] + "#badge"
    more = len(x["awards"]) - 1
    also = f" (and {more} more win{'s' if more > 1 else ''}, see below)" if more > 0 else ""
    caption = (f"We won a 2026 HomePowerRebate Award! 🏆 One of the Top 3 {TRADE} Installers in {city}, picked from Google reviews. "
               f"Thank you to every customer who left us a {a['rating']:.1f}-star review! {win_url}")
    subject = f"🏆 You won! {name} is a Top 3 {TRADE} Installer in {city}"
    med = f"The typical {city} company has about {int(a['median'])}. " if a["median"] else ""
    web_person = ("mailto:?subject=" + re.sub(r"\s", "%20", f"Please add our 2026 award badge to the website") + "&body="
                  + re.sub(r"\s", "%20", f"Hi, we won a 2026 HomePowerRebate Award. Could you add our badge to the website (home page or footer)? Open {prof} then press Copy badge and paste it in. Thanks!"))
    rest = ""
    if more > 0:
        extra = [f"{SING[v['sv']].title()} in {v['city']}" for v in x["awards"] if v is not a]
        rest = f'<p style="margin:0 0 18px;font-size:16px;line-height:1.5;color:#0a2a2e"><b>You also won:</b> {e(", ".join(extra))}. Each one has its own badge on your winner page.</p>'

    def step(icon, title, body, button=None):
        btn = (f'<p style="margin:12px 0 0"><a href="{button[1]}" style="display:inline-block;background:#d4751c;color:#ffffff;text-decoration:none;font-weight:700;'
               f'font-size:16px;padding:12px 22px;border-radius:999px">{button[0]}</a></p>') if button else ""
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 14px;background:#ffffff;border:1px solid #e3dacb;border-radius:14px"><tr>'
                f'<td width="64" valign="top" style="padding:18px 0 18px 18px;font-size:34px;line-height:1">{icon}</td>'
                f'<td valign="top" style="padding:16px 18px 18px 10px;color:#0a2a2e;font-size:16px;line-height:1.5"><b style="font-family:Georgia,serif;font-size:20px;color:#08363f">{title}</b><br>{body}{btn}</td></tr></table>')

    cap_box = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:6px 0 18px"><tr><td style="background:#fff3e2;border:2px dashed #e88a2e;'
               f'border-radius:12px;padding:14px 16px;font-size:15px;line-height:1.5;color:#0a2a2e"><b style="color:#a4540a">Your ready-made caption (copy it, post it):</b><br>{e(caption)}</td></tr></table>')

    body = f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(subject)}</title></head>
<body style="margin:0;padding:0;background:#faf7f2;font-family:Arial,Helvetica,sans-serif">
<div style="display:none;max-height:0;overflow:hidden;color:#faf7f2">Your customers picked you. Your badge is attached and ready to post.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#faf7f2"><tr><td align="center" style="padding:18px 10px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;background:#faf7f2">
<tr><td style="background:#08363f;border-radius:18px 18px 0 0;padding:22px 28px 0;color:#fff;font-size:15px;letter-spacing:.04em">
<b style="font-family:Georgia,serif;font-size:20px">Home<span style="color:#e88a2e">Power</span>Rebate</b> &nbsp;<span style="color:#cfe0dd">presents the 2026 Best Installers</span></td></tr>
<tr><td align="center" style="background:#08363f;padding:10px 28px 6px"><img src="cid:att0" width="180" alt="2026 Award Winner badge: Top 3 {e(trade)} installers in {e(city)}" style="display:block;border:0"></td></tr>
<tr><td align="center" style="background:#08363f;padding:6px 28px 30px;color:#fff">
<div style="font-family:Georgia,serif;font-size:46px;line-height:1.05;font-weight:700">You won! 🏆</div>
<div style="margin-top:10px;font-size:19px;line-height:1.35;color:#ffd9ae"><b>{e(name)}</b><br>Top 3 {e(TRADE)} Installer in {e(city)}{e(also)}</div></td></tr>
<tr><td style="background:#e88a2e;padding:0"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td align="center" style="padding:14px 6px;color:#0a2a2e;border-right:1px solid #f4b574"><b style="font-size:24px">{a['rating']:.1f}★</b><br><span style="font-size:13px">Google rating</span></td>
<td align="center" style="padding:14px 6px;color:#0a2a2e;border-right:1px solid #f4b574"><b style="font-size:24px">{a['reviews']:,}</b><br><span style="font-size:13px">Google reviews</span></td>
<td align="center" style="padding:14px 6px;color:#0a2a2e"><b style="font-size:24px">1 of {a['n']}</b><br><span style="font-size:13px">picked in {e(city)}</span></td></tr></table></td></tr>
<tr><td style="background:#faf7f2;padding:26px 28px 8px;color:#0a2a2e;font-size:17px;line-height:1.55">
<p style="margin:0 0 14px">Hi {e(name)} team,</p>
<p style="margin:0 0 14px">I'm Sam from HomePowerRebate, North America's home energy rebate guide. Every month, homeowners in {n_loc} cities across Canada and the US use us to find out which heat pump, solar and battery rebates they can claim, and which local companies to call.</p>
<p style="margin:0 0 14px">This year we ranked every installer by Google reviews. Nobody paid and nobody applied. {med}You have {a['reviews']:,}, and that put you in the top three. <b>Your customers did the voting.</b></p>
{rest}
<h2 style="margin:22px 0 12px;font-family:Georgia,serif;font-size:26px;color:#08363f">Show it off. Each one takes about a minute.</h2>
{step("🌐", "Your website", "Open your winner page, press <b>Copy badge</b>, then paste it into Wix, Squarespace, WordPress or GoDaddy. No code. Home page or footer works great.", ("Get my website badge", prof))}
<p style="margin:-4px 0 16px;font-size:14px"><a href="{web_person}" style="color:#0d4f5c">Someone else runs your site? Forward this to them in one click.</a></p>
{step("📘", "Facebook and 📸 Instagram", "Your square badge image is <b>attached to this email</b>. Save it, post it, paste the caption below. That's it.")}
{cap_box}
{step("📍", "Your Google Maps profile", "On Google, search your company name while signed in, then tap <b>Add update</b>, add the badge image and paste the caption. It shows right on your Maps listing, where customers are looking.", ("Open my Google profile", "https://business.google.com/"))}
<p style="margin:18px 0 14px">Also works on a truck wrap, a quote, an invoice, or your email signature.</p>
<p style="margin:0 0 14px">If you post it, <b>reply and tell me where</b>. I'd love to say thanks.</p>
<p style="margin:0 0 14px">Curious who else won? All {wins} wins in {n_cities} cities are here: <a href="{SITE}/installers/awards/2026/" style="color:#0d4f5c">{SITE}/installers/awards/2026/</a></p>
<p style="margin:0 0 14px">Congrats again to the whole crew,<br><b>Sam Menard</b><br>President, HomePowerRebate</p>
<p style="margin:22px 0 28px;font-size:13px;line-height:1.5;color:#4a5f62">If anything on your listing needs a tweak, reply and I'll fix it right away. If you'd rather not be listed, say the word and I'll remove you the same day.</p>
</td></tr></table></td></tr></table></body></html>'''

    plain = (f"You won! {name} is a Top 3 {TRADE} Installer in {city}.{also}\n\n"
             f"Hi {name} team,\n\nI'm Sam from HomePowerRebate, North America's home energy rebate guide. Every month, homeowners in {n_loc} cities across Canada and the US use us "
             f"to find out which heat pump, solar and battery rebates they can claim, and which local companies to call.\n\n"
             f"This year we ranked every installer by Google reviews. Nobody paid and nobody applied. {med}You have {a['reviews']:,} at {a['rating']:.1f} stars, and that put you in the top three. Your customers did the voting.\n\n"
             f"SHOW IT OFF (each takes about a minute)\n\n"
             f"1) Your website: open your winner page, press Copy badge, paste it into Wix, Squarespace, WordPress or GoDaddy. No code.\n   {prof}\n\n"
             f"2) Facebook and Instagram: the square badge image is attached. Save it, post it, paste this caption:\n   {caption}\n\n"
             f"3) Your Google Maps profile: on Google, search your company name while signed in, tap Add update, add the badge image and paste the caption.\n   https://business.google.com/\n\n"
             f"If you post it, reply and tell me where. I'd love to say thanks.\n\nAll {wins} wins in {n_cities} cities: {SITE}/installers/awards/2026/\n\n"
             f"Congrats again to the whole crew,\nSam Menard\nPresident, HomePowerRebate\n\n"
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
