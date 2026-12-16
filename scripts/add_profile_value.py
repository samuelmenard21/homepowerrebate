#!/usr/bin/env python3
"""Installer profiles: five blocks that help a homeowner decide (added 2026-12-09). A step of build_installer_profiles.py.

One PROFILE-VALUE block per profile, placed above "What We Checked", using only classes the profile stylesheet already has:
  1. Rebates for this city and service: the city's category page, the city hub, the region's utility/program pages
     (data/regions.json), and for Canadian heat pump profiles the National Heat Pump Rebate and its "Do I qualify?" tool.
  2. Run the numbers: the region calculator opened on this city and service, the printable city rebate sheet, the stacking calculator.
  3. What it will cost to run: heat pump vs gas (by state or province), the electric bill estimate; solar quote checker for solar.
  4. Questions to ask this installer before you sign (plain checklist, no unsourced rules), with the vetting checklist guides.
  5. Compare before you choose: the city ranking, how we rank, and the rebate finder.
A link is written only when the page exists. Amounts are copied from city-rebate-lookup.json (the same figure the old card used)
and only when it holds a dollar amount above $0. Markers make re-runs replace the block. Never hand-edit it.
Usage: python3 scripts/add_profile_value.py"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
e = html.escape
START, END = "<!-- PROFILE-VALUE-START -->", "<!-- PROFILE-VALUE-END -->"
BLOCK_RE = re.compile(r"\n?" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)
ANCHOR = '  <aside class="ip-vetting">'
LOOKUP = json.loads((ROOT / "city-rebate-lookup.json").read_text(encoding="utf-8"))
REGIONS = {r["code"]: r for r in json.loads((ROOT / "data/regions.json").read_text(encoding="utf-8"))["regions"]}
SERVICE = {  # service -> (words, page folder, calculator upgrade, lookup category)
    "heat-pump": ("heat pump", "heat-pump", "heat-pump", "heat_pump"),
    "solar": ("solar", "solar", "solar", "solar"),
    "battery": ("battery", "battery", "battery", "battery"),
    "insulation": ("insulation", "insulation", "insulation", "insulation"),
}
COST_STATE, COST_PROV, BILL = "/heat-pump-vs-gas-cost-by-state/", "/ca/heat-pump-vs-gas-cost-by-province/", "/heat-pump-electric-bill-increase/"
COST_PROV_CODES = {p["rep"].split("/")[0] for p in json.loads((ROOT / "data/hp-vs-gas/ca-rates.json").read_text())["provinces"]}


def exists(path):
    return (ROOT / path.strip("/") / "index.html").exists()


def calc_upgrades(code):
    f = ROOT / "calculator/data" / f"{code}.json"
    return {u["id"] for u in json.loads(f.read_text()).get("upgrades", [])} if f.exists() else None


def card(href, name, detail):
    return (f'<a href="{href}" class="ip-program"><div class="ip-program-name">{e(name)}</div>'
            f'<div class="ip-program-detail">{e(detail)}</div><span class="ip-program-arrow">&rarr;</span></a>')


def group(title, intro, cards):
    if not cards:
        return ""
    return (f'<section class="ip-kind"><div class="ip-kind-head"><h2>{e(title)}</h2>'
            f'<p class="ip-rank">{e(intro)}</p></div><div class="ip-programs">{"".join(cards)}</div></section>')


def facts(path):
    s = path.read_text(encoding="utf-8")
    m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    name = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""
    sv = re.search(r'(?:data-query="|/installers/badge/\?)r=[a-z]+&amp;c=[a-z0-9-]+&amp;s=([a-z-]+)"', s) or re.search(r'/installers/[a-z]+/[a-z0-9-]+/([a-z-]+)/', s)
    svc = sv.group(1) if sv else None
    if svc not in SERVICE:  # a company on a ranking with no badge: read the service from its own "<Service> Rebates This Installer..." heading
        h2 = re.search(r"<h2>([^<]*?) (?:Installation )?Rebates This Installer", s)
        w = (h2.group(1) if h2 else "").lower()
        svc = next((k for k, v in SERVICE.items() if v[0] in w), None)
    return s, name, svc


def build(f, region_dir, city_dir):
    s, name, svc = facts(f)
    reg = REGIONS.get(region_dir)
    if not reg or svc not in SERVICE or not name:
        return None
    words, folder, plan, lk_cat = SERVICE[svc]
    code, country = reg["code"], reg["country"]
    cityhref = next((h for h, _ in reg["cities"] if h.strip("/").endswith("/" + city_dir)), None)
    if cityhref:
        city = next(n for h, n in reg["cities"] if h == cityhref)
    else:  # metro regions (California) keep cities one folder down; a city with no page gets no city links
        hit = next(iter(sorted((ROOT / reg["path"]).glob(f"*/{city_dir}/index.html"))), None)
        cityhref = "/" + str(hit.parent.relative_to(ROOT)) + "/" if hit else None
        city = re.sub(r"\s+", " ", city_dir.replace("-", " ").title().replace("Mcmurray", "McMurray"))
        m = re.search(r'class="ip-rank">[^<]*?<strong>[^<]*</strong>[^<]*? installers in ([^<\n"]+?) by Google rating', s)  # anchored to the rank line: a loose match ran across the FAQ JSON-LD and put its text into the page (635 profiles, 2026-12-09)
        city = m.group(1).strip() if m else city
    lk = LOOKUP.get(f"{code}|{city_dir.replace('-', ' ')}") or {}
    amt = (lk.get("categories") or {}).get(lk_cat, "")
    has_amt = "$" in amt and not amt.strip().startswith("$0")

    # 1. programs
    c1 = []
    if cityhref and exists(f"{cityhref}{folder}/"):
        c1.append(card(f"{cityhref}{folder}/", f"{city} {words} rebates",
                       (amt.split(" (")[0] + ". " if has_amt else "") + "What is open, who qualifies and how to claim, with the official source."))
    if cityhref:
        c1.append(card(cityhref, f"All {city} rebates", "Every open program for your home, checked against the official pages."))
    pl = (reg.get("city_pages") or {}).get("program_links") or {}
    links = (pl.get("cities") or {}).get(city_dir) or pl.get("default") or []
    for href, title in links:
        if exists(href):
            c1.append(card(href, title, "The utility or provincial program page: amounts, dates and the official link."))
    if country == "ca" and svc == "heat-pump":
        if exists("/programs/national-heat-pump-rebate/"):
            c1.append(card("/programs/national-heat-pump-rebate/", "National Heat Pump Rebate",
                           "Ottawa's rebate for heat pumps. Rules and dates as published."))
        if exists("/programs/national-heat-pump-rebate/do-i-qualify/"):
            c1.append(card("/programs/national-heat-pump-rebate/do-i-qualify/", "Do I qualify for the federal rebate?",
                           "Four questions. We show what Ottawa has said and what to do next."))

    # 2. calculators
    c2, have = [], calc_upgrades(code)
    if have is not None:
        q = (f"city={city_dir}&amp;" if cityhref else "") + (f"plan={plan}&amp;" if plan in have else "")
        c2.append(card(f"/calculator/{code}/?{q}src=installer", f"Estimate my {words} rebate in {city}",
                       "Answer a few questions. See the rebates your home fits and the most you could get."))
    if exists(f"/rebate-sheet/{code}/{city_dir}/"):
        c2.append(card(f"/rebate-sheet/{code}/{city_dir}/", f"One-page {city} rebate sheet", "Print it and bring it to your quote visit."))
    if cityhref and exists(f"/stacking-calculator{cityhref}"):
        c2.append(card(f"/stacking-calculator{cityhref}", f"Which {city} rebates can I combine?", "See which programs stack and which overlap."))

    # 3. running cost
    c3 = []
    if svc == "heat-pump":
        if country == "us":
            c3.append(card(COST_STATE, "Heat pump or gas: yearly heating cost", f"Compare the cost to heat a home in your state, using local winter weather."))
        elif code in COST_PROV_CODES:
            c3.append(card(COST_PROV, "Heat pump or gas: yearly heating cost", "Compare the cost to heat a home in your province."))
        c3.append(card(BILL, "How much will it add to my electric bill?", "Estimate the extra electricity a heat pump uses."))
    elif svc == "solar" and exists("/solar-quote-checker/"):
        c3.append(card("/solar-quote-checker/", "Is this solar quote fair?", "Check a quote against typical prices before you sign."))

    # 4. questions to ask
    qs = [
        f"Can you give me a written quote that lists the exact model and size of each item?",
        "Is that equipment on the program's approved list? Show me where.",
        "Do I need approval from the program before work starts? Who files the paperwork, and who gets the money?",
        "Will you be on site, or will a subcontractor do the work? Who is licensed and insured?",
        "What does the warranty cover, who honours it, and what does the quote leave out (permits, electrical upgrades, removal)?",
    ]
    li = "".join(f"<li>{e(x)}</li>" for x in qs)
    guides = " ".join(f'<a href="{h}">{e(t)}</a>.' for h, t in [
        ("/guides/installer-vetting-checklist/", "Full vetting checklist"),
        ("/guides/which-rebate-first/", "Which rebate to claim first")] if exists(h))
    c4 = (f'<section class="ip-kind"><div class="ip-kind-head"><h2>Five questions to ask {e(name)} before you sign</h2>'
          f'<p class="ip-rank">Ask every company the same questions, then compare the answers side by side.</p></div>'
          f'<ol>{li}</ol><p class="ip-vet-note">{guides}</p></section>')

    # 5. compare
    c5 = []
    if exists(f"/installers/{code}/{city_dir}/{svc}/"):
        c5.append(card(f"/installers/{code}/{city_dir}/{svc}/", f"Top-rated {words} installers in {city}",
                       "See every company we rank here by Google rating, and get two or three quotes."))
    c5.append(card("/installers/how-we-rank/", "How we rank installers", "Google reviews decide the order. Money never does."))
    c5.append(card("/get-quotes/", "See my rebates and installers", "Tell us about your home. We show the rebates and the top-rated companies near you."))

    out = (group(f"Rebates for {city} {words} work", f"Programs to check before you accept a {words} quote in {city}.", c1)
           + group("Run the numbers", f"Work out what your {city} home could get, and bring the figures to the quote.", c2)
           + group("What it will cost to run", "A rebate cuts the price. These show what you pay each year after.", c3)
           + c4
           + group("Compare before you choose", "Get at least two quotes. Here is where to find them.", c5))
    return START + "\n" + out + "\n" + END + "\n"


def main():
    changed = added = 0
    base = ROOT / "installers/profiles"
    # older BC profiles sit one folder up (installers/profiles/<city>/<company>/); the region is bc
    legacy = sorted(f for f in base.glob("*/*/index.html") if f.parent.parent.name not in REGIONS and (base / "bc" / f.parent.parent.name).is_dir())
    for f in sorted(base.glob("*/*/*/index.html")) + legacy:
        s = f.read_text(encoding="utf-8")
        parts = f.relative_to(base).parts
        region_dir, city_dir = ("bc", parts[0]) if len(parts) == 3 else parts[:2]
        new = BLOCK_RE.sub("\n", s)
        blk = build(f, region_dir, city_dir) if ANCHOR in new else None
        if blk:
            new = new.replace(ANCHOR, blk + ANCHOR, 1)
            added += 1
        if new != s:
            f.write_text(new, encoding="utf-8")
            changed += 1
    print(f"{added} profiles with the value block, {changed} files changed")


if __name__ == "__main__":
    main()
