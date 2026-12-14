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
FU = {}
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
    # 2026-12-08 (Sam): plain subject, no emoji or "You won!" (prize-spam wording); company and city stay so it reads as real
    subject = f"{name} made our 2026 {'Top 3' if top3 else 'Top-Rated list'} in {city}"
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
    extra_names = [f"{SING[v['sv']]} in {v['city']}" for v in x["awards"] if v is not a]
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

    # 2026-12-08 (Sam): short email, one ask (the website badge). Facebook, Google profile and code block moved to the badge page.
    also_line = f" You also won: {', '.join(extra_names)}." if more > 0 else ""
    reviews_line = f"You have {a['reviews']:,} Google reviews at {a['rating']:.1f} stars. {med}".strip()
    body = f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark"><style>:root{{color-scheme:light dark;supported-color-schemes:light dark}}@media (prefers-color-scheme:dark){{.pg{{background:#0e1c1f!important}}.tx{{color:#efe9de!important}}.mu{{color:#a9bdbb!important}}.lk{{color:#7fd0dc!important}}}}</style><title>{e(subject)}</title></head>
<body class="pg" bgcolor="#faf7f2" style="margin:0;padding:0;background:#faf7f2;font-family:Arial,Helvetica,sans-serif">
<div style="display:none;max-height:0;overflow:hidden;color:#faf7f2">Ranked on Google reviews. Nobody paid and nobody applied. Your badge is ready.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="pg" bgcolor="#faf7f2" style="background:#faf7f2"><tr><td align="center" style="padding:18px 10px">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" class="pg" bgcolor="#faf7f2" style="width:100%;max-width:560px;background:#faf7f2"><tr>
<td class="pg tx" bgcolor="#faf7f2" style="background:#faf7f2;padding:8px 6px;color:#0a2a2e;font-size:17px;line-height:1.55">
<p style="margin:0 0 14px">Hi {e(name)} team,</p>
<p style="margin:0 0 14px">{e(name)} is a <b>2026 HomePowerRebate Award Winner</b>: {e((ONE[0].lower() + ONE[1:]).rstrip(','))}. You are featured on <a href="{SITE}" class="lk" style="color:#0d4f5c">HomePowerRebate.com</a> as a winner, and <a href="{win_url}" class="lk" style="color:#0d4f5c">your winner page is live here</a>. We ranked every installer by Google reviews. Nobody paid and nobody applied. {e(reviews_line)}{e(also_line)}</p>
<p style="margin:0 0 6px"><img src="cid:att0" width="120" alt="2026 Award Winner badge: {e(HEAD)}" style="display:block;border:0"></p>
<p style="margin:14px 0 8px"><b>Please put your badge on your website.</b> Paste this code into your home page or footer. It links to your winner page on HomePowerRebate.com, so visitors see you were picked on Google reviews and nobody paid for it.</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 10px"><tr><td class="code" bgcolor="#f1ece2" style="background:#f1ece2;border-radius:10px;padding:12px 14px;font-family:Consolas,Menlo,monospace;font-size:12px;line-height:1.45;color:#0a2a2e;word-break:break-all">{e(code)}</td></tr></table>
<p style="margin:0 0 14px"><a href="{prof}" style="display:inline-block;background:#d4751c;color:#ffffff;text-decoration:none;font-weight:700;font-size:16px;padding:12px 22px;border-radius:999px">Get my badge (tap to copy)</a></p>
<p style="margin:0 0 14px;font-size:15px"><a href="{web_person}" class="lk" style="color:#0d4f5c;font-weight:700">Someone else runs your website? Email them the code in one click.</a> You can also <a href="{fb}" class="lk" style="color:#0d4f5c;font-weight:700">share your win on Facebook</a>.</p>
<p style="margin:0 0 14px">If anything on <a href="{win_url}" class="lk" style="color:#0d4f5c">your profile page</a> needs fixing, just reply and I will sort it out today.</p>
<p style="margin:0 0 14px">Sam Menard<br>President, HomePowerRebate</p>
<p class="mu" style="margin:22px 0 8px;font-size:13px;line-height:1.5;color:#4a5f62">Winners list: <a href="{SITE}/installers/awards/2026/" class="lk" style="color:#0d4f5c">{wins} wins in {n_cities} cities</a>. Not interested? Reply "remove" and I will not email you again.</p>
</td></tr></table></td></tr></table></body></html>'''

    plain = (f"Hi {name} team,\n\n{name} is a 2026 HomePowerRebate Award Winner: {(ONE[0].lower() + ONE[1:]).rstrip(',')}. You are featured on {SITE} as a winner, and your winner page is live here:\n{win_url}\n\nWe ranked every installer by Google reviews. Nobody paid and nobody applied. {reviews_line}{also_line}\n\n"
             f"Please put your badge on your website. Paste this code into your home page or footer. It links to your winner page on HomePowerRebate.com, so visitors see you were picked on Google reviews and nobody paid for it:\n{code}\n\nOr open this page and tap Copy badge:\n{prof}\n\nShare your win on Facebook: {fb}\n\n"
             f"If anything on your profile page ({win_url}) needs fixing, just reply and I will sort it out today.\n\nSam Menard\nPresident, HomePowerRebate\n\n"
             f"Winners list: {SITE}/installers/awards/2026/\nNot interested? Reply \"remove\" and I will not email you again.\n")
    # follow-up (sent a week after the first email, 2026-12-09 rewrite): reads cold, in the order a stranger needs it
    fu_subject = f"{name}: 2026 {'Top 3' if top3 else 'Top-Rated'} {TRADE} Installer in {city}"
    won = (ONE[0].lower() + ONE[1:]).rstrip(",")
    a1 = f"{name} is {won}, with {a['reviews']:,} Google reviews at {a['rating']:.1f} stars."
    pre = body[:body.index('<p style="margin:0 0 14px">Hi ')]
    post = body[body.index('<p style="margin:0 0 14px">Sam Menard'):]
    P = 'style="margin:0 0 14px"'
    L = 'class="lk" style="color:#0d4f5c"'
    fu_html = (pre + f'''<p {P}>Hi {e(name)} team,</p>
<p {P}>I'm Sam, and I run HomePowerRebate. I started it to help homeowners find the rebates they can claim in their city, and to connect them with great local installers, so they save money along the way. This is just a quick note to follow up on my email last week.</p>
<p {P}>We looked at every {e(trade)} installer in {e(city)} and ranked them by Google reviews. {e(a1)} Nobody paid and nobody applied. That comes from doing great work and taking care of your customers, so congratulations!</p>
<p {P}>We made you a page on our site, in case you want to take a look: <a href="{win_url}" {L}>{win_url}</a>. It shows your reviews and the rebates {e(city)} homeowners can claim.</p>
<p style="margin:0 0 6px"><img src="cid:att0" width="120" alt="2026 Award Winner badge: {e(HEAD)}" style="display:block;border:0"></p>
<p style="margin:14px 0 8px">If you'd like, you're welcome to add this badge to your own website. It links to your page above, which helps homeowners find you. Here's the code to paste into your home page or footer:</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 10px"><tr><td class="code" bgcolor="#f1ece2" style="background:#f1ece2;border-radius:10px;padding:12px 14px;font-family:Consolas,Menlo,monospace;font-size:12px;line-height:1.45;color:#0a2a2e;word-break:break-all">{e(code)}</td></tr></table>
<p style="margin:0 0 14px;font-size:15px"><a href="{prof}" {L}><b>Tap to copy the code</b></a>, or <a href="{web_person}" {L}><b>email it to whoever runs your website</b></a>. You can also <a href="{fb}" {L}>share your win on Facebook</a>.</p>
<p {P}>If anything on your page looks off, just reply and I'll fix it today. And if you have ideas for where I can help, whether for homeowners or for your business, please share them anytime. I'd love to hear them. Have a great holiday season!</p>
''' + post)
    fu_txt = (f"Hi {name} team,\n\nI'm Sam, and I run HomePowerRebate. I started it to help homeowners find the rebates they can claim in their city, and to connect them with great local installers, so they save money along the way. This is just a quick note to follow up on my email last week.\n\n"
              f"We looked at every {trade} installer in {city} and ranked them by Google reviews. {a1} Nobody paid and nobody applied. That comes from doing great work and taking care of your customers, so congratulations!\n\n"
              f"We made you a page on our site, in case you want to take a look: {win_url}\nIt shows your reviews and the rebates {city} homeowners can claim.\n\n"
              f"If you'd like, you're welcome to add this badge to your own website. It links to your page above, which helps homeowners find you. Here's the code to paste into your home page or footer:\n{code}\n\nOr open this page and tap Copy badge:\n{prof}\n\nShare your win on Facebook: {fb}\n\n"
              f"If anything on your page looks off, just reply and I'll fix it today. And if you have ideas for where I can help, whether for homeowners or for your business, please share them anytime. I'd love to hear them. Have a great holiday season!\n\nSam Menard\nPresident, HomePowerRebate\n\n"
              f"Winners list: {SITE}/installers/awards/2026/\nNot interested? Reply \"remove\" and I will not email you again.\n")
    pl_txt = (f"Hi {name} team,\n\nI'm Sam, and I run HomePowerRebate. I started it to help homeowners find the rebates they can claim in their city, and to connect them with great local installers, so they save money along the way. This is just a quick note to follow up on my email last week.\n\n"
              f"We looked at every {trade} installer in {city} and ranked them by Google reviews. {a1} Nobody paid and nobody applied. That comes from doing great work and taking care of your customers, so congratulations!\n\n"
              f"We made you a page on our site, in case you want to take a look:\n{win_url}\n\n"
              f"If you'd like a badge for your own website that links to that page, just reply \"badge\" and I'll send it over, ready to paste or ready to forward to whoever runs your site.\n\n"
              f"If anything on your page looks off, just reply and I'll fix it today. And if you have ideas for where I can help, whether for homeowners or for your business, please share them anytime. I'd love to hear them. Have a great holiday season!\n\nSam\nHomePowerRebate\n")
    FU[name] = (fu_subject, fu_html, fu_txt, pl_txt)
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
        (OUT / f"{stem}.fu.htm").write_text(FU[name][1], encoding="utf-8")
        (OUT / f"{stem}.fu.txt").write_text(FU[name][2], encoding="utf-8")
        (OUT / f"{stem}.pl.txt").write_text(FU[name][3], encoding="utf-8")
        (OUT / f"{stem}.fu.subject").write_text(FU[name][0], encoding="utf-8")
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
