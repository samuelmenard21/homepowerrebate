#!/usr/bin/env python3
"""Awards 2026 drafts (nothing is sent): data/awards/2026-winners.md, one winner notice per company with an email
(written to the main checkout's outreach/awards-2026-notices/, which is gitignored), and docs/seo/awards-2026-press.md.
Each notice carries one real observation taken from the ranking data (reviews against the city median, or the gap to the next company)."""
import json, sys
from collections import defaultdict
from pathlib import Path
from statistics import median
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_installer_rankings as br  # noqa
NOTICES = Path("/Users/sammenard/Downloads/Powerrebate/outreach/awards-2026-notices")
NAME = {"heat-pump": "heat pump", "battery": "home battery", "solar": "solar"}
d = json.load(open(ROOT / "data/awards/2026.json"))
rows = br.load_rows()
revs = defaultdict(list)
for r in rows:
    revs[(r["service"], r["region"], br.slugify(r["city"]))].append(r["reviews"])

# winners.md
md = [f"# Awards 2026 winners (draft)\n\nRatings collected {d['ratings_collected']}. Three equal winners per city and category.\n"]
for sv, cs in d["winners"].items():
    md.append(f"\n## {NAME[sv].title()} ({len(cs)} cities)\n")
    for c in sorted(cs, key=lambda c: (c["region"], c["city"])):
        ws = "; ".join(f"{w['name']} ({w['rating']:.1f}, {w['reviews']})" for w in c["winners"])
        rep = " [replaced: " + ", ".join(f"{x['name']}: {x['reason']}" for x in c["replaced"]) + "]" if c["replaced"] else ""
        md.append(f"- **{c['city']}, {c['region'].upper()}**: {ws}{rep}")
md.append("\n## No award\n")
md += [f"- {a['city']}, {a['region'].upper()} {a['service']}: {a['reason']}" for a in d["no_award"]]
(ROOT / "data/awards/2026-winners.md").write_text("\n".join(md) + "\n")

# notices
by = defaultdict(list)
for sv, cs in d["winners"].items():
    for c in cs:
        for w in c["winners"]:
            if "@" in w["email"]:
                by[w["email"].lower()].append((sv, c, w))
NOTICES.mkdir(parents=True, exist_ok=True)
for old in NOTICES.glob("*.txt"):
    old.unlink()
idx = []
for i, (em, items) in enumerate(sorted(by.items()), 1):
    sv, c, w = items[0]
    med = median((revs[(sv, c["region"], c["slug"])] or revs[(sv, c["region"], br.slugify(c["city"]))] or [w["reviews"]]))
    top = max(items, key=lambda t: t[2]["reviews"])
    sv, c, w = top
    med = median((revs[(sv, c["region"], c["slug"])] or revs[(sv, c["region"], br.slugify(c["city"]))] or [w["reviews"]]))
    if w["reviews"] >= 2 * med:
        obs = f"{w['reviews']:,} Google reviews is about {w['reviews'] / med:.0f} times the {c['city']} median for {NAME[sv]} companies ({med:.0f})."
    elif c["third_vs_fourth_gap"] is not None and c["third_vs_fourth_gap"] < 0.05:
        obs = f"Only {c['third_vs_fourth_gap']:.3f} of score separated your spot from the company just below, so it was a close call."
    else:
        obs = f"A {w['rating']:.1f} rating across {w['reviews']:,} reviews put you ahead of {c['companies'] - 3} other {c['city']} companies."
    lines = "\n".join(f"- {NAME[s]} in {ct['city']}" for s, ct, _ in items)
    body = f"""To: {em}
Subject: {w['name']} is a top {NAME[sv]} installer in {c['city']} for 2026
Embargo: public on December 8, 2026. Send December 3 to 5, after Sam approves.

Hi {w['name']} team,

I'm Sam, I run HomePowerRebate. We rank installers in every city by their Google rating and how many reviews they have. For 2026 the top three in each city and trade get an award, and you made it:

{lines}

{obs}

Nobody pays or applies for this. Winners are listed alphabetically on the day, December 8. Until then please keep it to yourselves.

Your page: https://homepowerrebate.com{w['profile']}

If anything on it looks wrong, reply and I'll fix it the same day.

Congratulations,
Sam
HomePowerRebate
"""
    import re
    fn = f"{i:03d}-{re.sub(r'[^a-z0-9._-]', '_', em)}.txt"
    (NOTICES / fn).write_text(body)
    idx.append(f"{fn}\t{w['name']}\t{len(items)} awards")
(NOTICES / "index.tsv").write_text("\n".join(idx) + "\n")

# press
cities = defaultdict(lambda: {"reviews": 0, "n": 0, "label": "", "region": ""})
for sv, cs in d["winners"].items():
    for c in cs:
        k = (c["region"], c["slug"]); x = cities[k]
        x["reviews"] += sum(w["reviews"] for w in c["winners"]); x["label"] = c["city"]; x["region"] = c["region"]
        x["n"] += 1; x.setdefault("sv", []).append(sv)
top10 = sorted(cities.values(), key=lambda x: -x["reviews"])[:10]
nw = sum(len(c["winners"]) for cs in d["winners"].values() for c in cs)
p = [f"# Awards 2026: press release and pitches (drafts, nothing sent)\n\nEmbargo: December 8, 2026. Approve before any send. Ratings collected {d['ratings_collected']}; refresh first.\n",
     "## Press release\n",
     f"**HomePowerRebate names the top-rated heat pump, home battery and solar installers in {len(cities)} cities**\n",
     f"Homeowners can now see which local companies their neighbours rate highest. HomePowerRebate.com's 2026 Best Installers list names the top three in each city and trade, {nw} awards in all, using Google ratings weighted by review count. Nobody paid or applied.",
     "\nA city needs at least eight ranked companies to be included. Winners need 50 or more Google reviews and a 4.5 rating or better, and are listed alphabetically because scores at the top are often very close. Full rules and data date: /installers/awards/2026/.",
     "\nContact: hello@homepowerrebate.com. City data and the list for any province or state is available on request.\n",
     "## Ten local-news pitches (one per city, biggest review counts)\n"]
for n, x in enumerate(top10, 1):
    t = ", ".join(NAME[s] for s in x["sv"])
    p.append(f"### {n}. {x['label']} ({x['region'].upper()})\nSubject: Who are {x['label']}'s top-rated {t} installers? 2026 list\n\n{x['label']} homeowners can now see the three top-rated {t} installers in town, ranked by Google reviews, at https://homepowerrebate.com/installers/awards/2026/. Every {x['label']} company is ranked the same way and money never affects the order. Happy to share the {x['label']} data or your region's.\n")
(ROOT / "docs/seo/awards-2026-press.md").write_text("\n".join(p))
print(len(by), "notices;", nw, "awards;", [x["label"] for x in top10])
