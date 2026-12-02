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
    n_email += 1
    a = max(x["awards"], key=lambda a: a["reviews"])
    obs = f"{a['reviews']:,} Google reviews at {a['rating']:.1f} stars"
    if a["median"] and a["reviews"] > a["median"]:
        obs += f", well above the {a['city']} median of {int(a['median'])}"
    cats = sorted({SING[v["sv"]] for v in x["awards"]})
    where = a["city"] if len({v["city"] for v in x["awards"]}) == 1 else f"{a['city']} and {len({v['city'] for v in x['awards']}) - 1} more"
    tag = " [ALREADY CONTACTED BY OUTREACH]" if x["email"].lower() in sent else ""
    already += bool(tag)
    out.append(f"---\nTo: {x['email']}{tag}\nSubject: Congratulations, {name}: you're a 2026 Best Installer in {a['city']}\n\n"
               f"Hi {name} team,\n\nGood news, and we mean it: the people of {a['city']} have spoken and you're on the podium.\n\n"
               f"We ranked every {a['city']} {cats[0]} company by Google rating and number of reviews, and {name} landed in the top 3 with {obs}. That's a 2026 Best Installer award for {', '.join(cats)} ({where}). No fee, no application, nobody pays: your customers did this.\n\n"
               f"The list went live on {LAUNCH}: https://homepowerrebate.com/installers/awards/2026/\nYour own page, with your badge: https://homepowerrebate.com{x['profile']}\n\n"
               f"If you'd like to wear it, there's a copy-and-paste badge snippet on your page, under \"Add this badge to your website\". It links straight back to your page on our site, so customers who click it see your reviews and rating. Once it's up, reply and tell us where so we can say thanks.\n\n"
               f"If anything on your listing looks off, tell us and we fix it. If you'd rather not be listed, say so and you're off the same day.\n\nCongratulations, and thank you for the great work,\nSam Menard, HomePowerRebate\n")
(ROOT / "data/awards/notices/2026-notices.md").write_text("\n".join(out))
with (ROOT / "data/awards/notices/2026-no-email.csv").open("w", newline="") as f:
    w = csv.writer(f); w.writerow(["company", "region", "awards", "website"]); w.writerows(no_email)
print(len(comp), "companies;", n_email, "drafts;", already, "already in outreach/sent.csv;", len(no_email), "without email")
