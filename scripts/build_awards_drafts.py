#!/usr/bin/env python3
"""Awards 2026 drafts (2026-12-02): winners summary and one winner-notice draft per company with an email. SENDS NOTHING.
Reads data/awards/2026.json and the ranking rows. Output: data/awards/2026-winners.md, data/awards/notices/2026-notices.md
and data/awards/notices/2026-no-email.csv (companies to reach by contact form). Observations come only from our ranking data."""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_installer_rankings as br  # noqa: E402

LAUNCH = "Wednesday, December 3"
SING = {"heat-pump": "heat pump", "battery": "home battery", "solar": "solar"}
d = json.loads((ROOT / "data/awards/2026.json").read_text())
rows = br.load_rows()
by_city = defaultdict(list)
for r in rows:
    by_city[(r["service"], r["region"], br.display_name(r["city"]))].append(r)
sent = set()
sf = Path("/Users/sammenard/Downloads/Powerrebate/outreach/sent.csv")
if sf.exists():
    sent = {r["email"].lower() for r in csv.DictReader(sf.open())}

comp = defaultdict(lambda: {"awards": [], "email": "", "website": "", "profile": ""})
for sv, cs in d["winners"].items():
    for c in cs:
        pool = by_city.get((sv, c["region"], c["city"])) or [r for k, v in by_city.items() if k[0] == sv and k[1] == c["region"] for r in v if br.display_name(r["city"]) == c["city"]]
        med = median(r["reviews"] for r in pool) if pool else None
        for w in c["winners"]:
            x = comp[(c["region"], w["name"])]
            x["email"] = x["email"] or w["email"]; x["website"] = x["website"] or w["website"]; x["profile"] = x["profile"] or w["profile"]
            x["awards"].append({"sv": sv, "city": c["city"], "rating": w["rating"], "reviews": w["reviews"], "median": med, "n": c["companies"], "url": c["ranking_url"]})

# winners summary
md = ["# Awards 2026: winners (draft, ratings from %s)\n" % d["ratings_collected"], "Rules: top 3 per city and category, 8+ ranked companies, 50+ reviews, 4.5+ rating.\n"]
tot = 0
for sv, cs in d["winners"].items():
    md.append(f"\n## {SING[sv].title()}: {len(cs)} cities, {sum(len(c['winners']) for c in cs)} winners\n")
    for c in sorted(cs, key=lambda c: (c["region"], c["city"])):
        md.append(f"- **{c['city']}, {c['region'].upper()}** ({c['companies']} ranked): " + "; ".join(f"{w['name']} ({w['rating']:.1f}, {w['reviews']})" for w in c["winners"]) + (f" [replaced: {', '.join(r['name'] for r in c['replaced'])}]" if c["replaced"] else ""))
md.append("\n## No award\n")
md += [f"- {a['service']} {a['city']}: {a['reason']}" for a in d["no_award"]]
(ROOT / "data/awards/2026-winners.md").write_text("\n".join(md) + "\n")

(ROOT / "data/awards/notices").mkdir(exist_ok=True)
n_email, no_email, already = 0, [], 0
out = [f"# Awards 2026: winner notice drafts (NOT SENT). Send Friday, December 4 (page live {LAUNCH}). Run each through no-ai-slop and read by hand first.\n"]
for (region, name), x in sorted(comp.items(), key=lambda i: (i[0][0], i[0][1].lower())):
    if "@" not in x["email"]:
        no_email.append([name, region, "; ".join(f"{SING[a['sv']]} {a['city']}" for a in x["awards"]), x["website"]]); continue
    if not x["profile"]:
        no_email.append([name, region, "NO PROFILE PAGE YET; " + "; ".join(f"{SING[a['sv']]} {a['city']}" for a in x["awards"]), x["website"]]); continue
    n_email += 1
    a = max(x["awards"], key=lambda a: a["reviews"])
    obs = f"{a['reviews']:,} Google reviews at {a['rating']:.1f} stars"
    if a["median"] and a["reviews"] > a["median"]:
        obs += f", well above the {a['city']} median of {int(a['median'])}"
    cats = sorted({SING[v["sv"]] for v in x["awards"]})
    where = a["city"] if len({v["city"] for v in x["awards"]}) == 1 else f"{a['city']} and {len({v['city'] for v in x['awards']}) - 1} more"
    tag = " [ALREADY CONTACTED BY OUTREACH]" if x["email"].lower() in sent else ""
    already += bool(tag)
    prof = "https://homepowerrebate.com" + x["profile"]
    med_txt = f"The typical {a['city']} company has around {int(a['median'])} reviews. " if a["median"] else ""
    svs = sorted({v["sv"] for v in x["awards"]})
    first = svs[0]
    title = ", ".join(f"Top 3 {SING[v].title()} Installers in {c}" for v, c in sorted({(v["sv"], v["city"]) for v in x["awards"]})[:2])
    more = len({(v["sv"], v["city"]) for v in x["awards"]}) - 2
    if more > 0:
        title += f" (and {more} more)"
    snippet = (f'<a href="{prof}" rel="noopener"><img src="https://homepowerrebate.com/assets/awards/shield-{first}-2026.svg" width="140" '
               f'alt="HomePowerRebate 2026 Award Winner: {SING[first]} installers in {a["city"]}"></a>')
    pngs = "\n".join(f"   {SING[v].title()} badge (PNG): https://homepowerrebate.com/assets/awards/share-{v}-2026.png" for v in svs)
    caption = (f"We just won a 2026 HomePowerRebate Award as one of the Top 3 {SING[first].title()} Installers in {a['city']}! "
               f"Thank you to every customer who took the time to leave us a {a['rating']:.1f}-star review. {prof}")
    out.append(f"---\nTo: {x['email']}{tag}\nSubject: Congrats! {name} won a 2026 HomePowerRebate Award 🏆\n\n"
               f"Hi {name} team,\n\n"
               f"Great news: you just won a 2026 HomePowerRebate Award as one of the {title}.\n\n"
               f"To pick the winners, we looked at Google ratings and review volume for every local installer. {med_txt}"
               f"You have {a['reviews']:,} at {a['rating']:.1f} stars, which easily put you in the top three. Nobody pays or applies for this: your customers did it.\n\n"
               f"Your official winner page is live right now:\n{prof}\n\n"
               f"Want to show it off? Three quick ways, whichever you like:\n\n"
               f"1) On your website: paste this where you want the badge (your web person can do it in a minute). It links straight to your winner page:\n\n{snippet}\n\n"
               f"2) On social media (Facebook, Instagram, LinkedIn, Google Business Profile): save the badge image and post it with this caption.\n{pngs}\n   Caption: {caption}\n\n"
               f"3) In your email signature or on a truck, quote or invoice: the same badge image works anywhere.\n\n"
               f"If you do add it, reply and tell me where, so I can say thanks.\n\n"
               f"Take a quick look at your listing when you have a second. If anything needs a tweak, tell me and I'll fix it right away. If you'd rather not be listed, say the word and I'll remove you the same day.\n\n"
               f"Congrats again to the whole crew,\nSam Menard\nPresident, HomePowerRebate\n")
(ROOT / "data/awards/notices/2026-notices.md").write_text("\n".join(out))
with (ROOT / "data/awards/notices/2026-no-email.csv").open("w", newline="") as f:
    w = csv.writer(f); w.writerow(["company", "region", "awards", "website"]); w.writerows(no_email)
print(len(comp), "companies;", n_email, "drafts;", already, "already in outreach/sent.csv;", len(no_email), "without email")
