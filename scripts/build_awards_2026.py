#!/usr/bin/env python3
"""HomePowerRebate Top-Rated Installer Awards 2026: pick the winners and build the pages (2026-11-04).

Rules (docs/seo/awards-2026-plan.md): three equal winners per city and category, the three highest scores on the city ranking (the same published
score: Google rating weighted by review count) among companies that are eligible. Any city we rank can have winners (Sam, 2026-12-09: no minimum number of companies, as long as the best win); a winner
needs MIN_REVIEWS reviews, a MIN_RATING rating, a working phone or website, and must not be blocked or suppressed. If a company fails a test the next
one up takes its place. Winners are listed alphabetically, never as 1st, 2nd, 3rd.
Output: data/awards/2026.json (winners, scores, who was skipped and why, contact flags for the notices),
        /installers/awards/2026/ and one page per category (heat-pump, battery, solar).
LIVE stays False until launch: pages are noindex and out of the sitemap, with a visible draft notice. Ratings in the CSVs are from
September 2026; refresh them (Places lookup) before announcing and rerun this script.
Usage: python3 scripts/build_awards_2026.py, then python3 scripts/post_steps.py"""
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_canonical_nav_footer as navfooter  # noqa: E402
import build_installer_rankings as br  # noqa: E402
import page_kit as kit  # noqa: E402
import regions as regions_mod  # noqa: E402

LIVE = True
YEAR = "2026"
MIN_COMPANIES, MIN_REVIEWS, MIN_RATING, WINNERS = 1, 50, 4.5, 3  # MIN_COMPANIES 8 -> 1 on 2026-12-09
CATS = {"heat-pump": ("Heat pumps", "heat pump installers"), "battery": ("Home batteries", "home battery installers"), "solar": ("Solar", "solar installers")}
SINGULAR = {"heat-pump": "Heat pump", "battery": "Home battery", "solar": "Solar"}
MIN_SERVICE_MENTIONS = 5  # the company's own site must mention the service this often (Oct 2026 scan), unless a hand review says ok
MIN_STRICT_MENTIONS = 4  # strict battery or heat pump terms on the company's own site (see award_service_scan.STRICT)
EVIDENCE = Path(__file__).resolve().parent.parent / "data" / "awards" / "service-evidence.json"
REVIEWS = Path(__file__).resolve().parent.parent / "data" / "awards" / "service-reviews.json"
DISCOVERED = Path(__file__).resolve().parent.parent / "data" / "awards" / "discovered-candidates.json"
CITIES = Path(__file__).resolve().parent.parent / "data" / "awards" / "2026-cities.json"
MAIN_OUTREACH = Path("/Users/sammenard/Downloads/Powerrebate/outreach")
e = html.escape
BASE = "/installers/awards/2026/"


def suppressed_emails():
    f = MAIN_OUTREACH / "suppress.txt"
    return {l.strip().lower() for l in f.read_text().splitlines() if l.strip()} if f.exists() else set()


def site_ok():
    ok = {}
    f = MAIN_OUTREACH / "website-audits.jsonl"
    if f.exists():
        for line in f.read_text().splitlines():
            d = json.loads(line)
            ok[(d["name"], d["city"])] = d.get("status") == "ok"
    return ok


def rank_url(region, slug, sv, hub):
    """The city's ranking page, or its rebate hub when we publish no ranking there (a city with one or two companies: Montpelier)."""
    u = f"/installers/{region}/{slug}/{sv}/"
    if (ROOT / u.strip("/") / "index.html").exists():
        return u
    return hub["url"] if hub else "/installers/"


def site_loaded(r, evidence):
    """The service scan opened the company's website (data/awards/service-evidence.json, in the repo). The website audit file lives
    only on Sam's computer, so without this a rebuild anywhere else treated every company with no phone as unreachable (2026-12-09:
    it dropped Babylon's winner, GallettAir, whose site the scan opened on 2026-12-06)."""
    ev = evidence.get(_domain(r.get("website") or ""))
    return bool(ev and ev.get("loaded"))


def _domain(u):
    from urllib.parse import urlparse
    h = urlparse(u if "//" in (u or "") else "//" + (u or "")).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def _norm(name):
    import re
    n = re.sub(r"[^a-z0-9 ]", "", name.lower().replace("&", " and "))
    return " ".join(re.sub(r"\b(inc|ltd|llc|corp|co|limited|incorporated)\b", "", n).split())


def service_ok(r, sv, evidence, reviews):
    """Why this company may not win the category, or '' if its own website shows the service. A hand review (ok / mismatch) wins."""
    dom = _domain(r["website"])
    rev = reviews.get(f"{dom}|{sv}")
    if rev and rev.get("verdict") == "ok":
        return ""
    if rev and rev.get("verdict") == "mismatch":
        return "hand review: does not offer this service"
    ev = evidence.get(dom)
    if not dom or not ev or not ev.get("loaded"):
        return "website not checked, no evidence it offers this service"
    counts = ev.get("counts") or {}
    if sv in ("battery", "heat-pump"):  # bare "battery" is a car battery; "hvac" or "furnace" is not a heat pump: use the strict count
        n = counts.get(sv + "-strict")
        if n is None:
            return "website not checked with the strict service test"
        return "" if n >= MIN_STRICT_MENTIONS else f"website mentions {sv.replace('-', ' ')} work {n} time{'s' if n != 1 else ''}"
    n = counts.get(sv, 0)
    return "" if n >= MIN_SERVICE_MENTIONS else f"website mentions {sv.replace('-', ' ')} {n} time{'s' if n != 1 else ''}"


def pick():
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8")) if EVIDENCE.exists() else {}
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8")) if REVIEWS.exists() else {}
    rows = [r for r in br.load_rows() if r["service"] in CATS]
    if DISCOVERED.exists():  # extra companies found by scripts/discover_award_candidates.py for lists with fewer than three winners
        known = {(r["service"], r["region"], r["city"], r["name"]) for r in rows}
        rows += [r for r in json.loads(DISCOVERED.read_text(encoding="utf-8")) if (r["service"], r["region"], r["city"], r["name"]) not in known]
    # Some ranking rows are a same-named city in another country or state (Kingston, Jamaica; Cambridge, UK; Niagara Falls, NY): the address must name the region
    rows = [r for r in rows if not r.get("address") or re.search(r",\s*" + r["region"].upper() + r"\b", r["address"])]
    sup, sites, hubs = suppressed_emails(), site_ok(), br.city_hubs()
    groups = defaultdict(list)
    for r in rows:
        groups[(r["service"], r["region"], r["city"])].append(r)
    # Solar and battery work often go together, so a company ranked in either list can win either category if its website shows that work
    # (evidence is checked per category in service_ok). Only the city lists from the first selection are kept, so the number of winners stays the same.
    keep = json.loads(CITIES.read_text(encoding="utf-8"))["cities"]
    for sv, other in (("solar", "battery"), ("battery", "solar")):
        for key in {(rg, ct) for (s_, rg, ct) in list(groups) if s_ in (sv, other)}:
            have = {r["name"] for r in groups.get((sv, *key), [])}
            extra = [dict(r, service=sv) for r in groups.get((other, *key), []) if r["name"] not in have]
            if extra:
                groups[(sv, *key)] = groups.get((sv, *key), []) + extra
    groups = {k: v for k, v in groups.items() if k[0] == "heat-pump" or f"{k[1]}|{br.display_name(k[2])}" in keep[k[0]] or f"{k[1]}|{k[2]}" in keep[k[0]]}
    out = {sv: [] for sv in CATS}
    audit = []
    counted = {}
    data_date = max((r["updated"] for r in rows if r["updated"]), default="")
    for (sv, region, city), inst in sorted(groups.items()):
        if len(inst) < MIN_COMPANIES:
            continue
        hub = br.find_hub(hubs, region, city)
        slug = hub["slug"] if hub else br.slugify(city)
        label = hub["label"] if hub else city
        ranked = sorted(inst, key=lambda r: (-br.score(r), -r["reviews"]))
        elig, skipped = [], []
        for r in ranked:
            why = ("fewer than %d reviews" % MIN_REVIEWS if r["reviews"] < MIN_REVIEWS else "rating under %.1f" % MIN_RATING if r["rating"] < MIN_RATING
                   else "on the suppression list" if (r["email"] or "").strip().lower() in sup
                   else "no working phone or website" if not (r["phone"] or (sites[(r["name"], r["city"])] if (r["name"], r["city"]) in sites else site_loaded(r, evidence)))
                   else service_ok(r, sv, evidence, reviews))
            if not why and any(_norm(r["name"]) == _norm(x["name"]) or (_domain(r["website"]) and _domain(r["website"]) == _domain(x["website"])) for x, _ in elig):
                why = "same company listed twice"
            (skipped if why else elig).append((r, why))
        if len(elig) < 1:  # a city with one or two verified companies gets one or two winners (rule changed 2026-12-06)
            audit.append({"service": sv, "region": region, "city": label, "result": "no award", "reason": f"only {len(elig)} eligible companies",
                          "skipped": [{"name": r["name"], "reason": w} for r, w in skipped[:5]]})
            continue
        top = [r for r, _ in elig[:WINNERS]]
        for r in inst:
            counted[(r["region"], r["city"], r["name"])] = r["reviews"]
        raw_top = ranked[:WINNERS]
        replaced = [{"name": r["name"], "reason": w} for r, w in skipped if any(r is x for x in raw_top)]
        nxt = elig[WINNERS][0] if len(elig) > WINNERS else None
        gap = round(br.score(top[-1]) - br.score(nxt), 3) if nxt else None
        out[sv].append({
            "region": region, "city": label, "slug": slug, "ranking_url": rank_url(region, slug, sv, hub), "companies": len(inst), "eligible": len(elig),
            "third_vs_fourth_gap": gap, "replaced": replaced,
            "winners": sorted(({"name": br.display_name(r["name"]), "rating": r["rating"], "reviews": r["reviews"], "score": round(br.score(r), 3),
                                "profile": br.profile_url(region, r["city"], r["name"]) or "", "has_email": "@" in (r["email"] or ""), "email": (r["email"] or "").strip(),
                                "website": r["website"]} for r in top), key=lambda w: w["name"].lower())})
    special = {}
    for sv in CATS:
        best = {}
        for r in rows:
            if r["service"] != sv or r["rating"] < MIN_RATING:
                continue
            if r["region"] not in best or r["reviews"] > best[r["region"]]["reviews"]:
                best[r["region"]] = r
        special[sv] = {rg: {"name": br.display_name(r["name"]), "city": r["city"], "reviews": r["reviews"], "rating": r["rating"]} for rg, r in best.items()}
    return out, special, audit, data_date, sum(counted.values()), len(counted)


def region_groups(cities):
    names = {r["code"]: r for r in regions_mod.REGIONS}
    by = defaultdict(list)
    for c in cities:
        by[c["region"]].append(c)
    order = sorted(by, key=lambda k: (names[k]["country"] != "ca", names[k]["name"]))
    return [(names[k], sorted(by[k], key=lambda c: c["city"])) for k in order]


def winner_li(w):
    name = f'<a href="{w["profile"]}">{e(w["name"])}</a>' if w["profile"] else f'<b>{e(w["name"])}</b>'
    return f'<li>{name}<span><b>{w["rating"]:.1f}★</b> {w["reviews"]:,} reviews</span></li>'


def write(path, title, desc, h1, badge, lead, crumbs, body, faqs, hero_html=None):
    trail = [("Home", "/")] + [(n, u or path) for n, u in crumbs]
    ld = [kit.breadcrumb_ld(trail), {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}]
    faq = '<h2 class="aw-sec">Questions about the awards</h2>' + "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in faqs)
    hero = hero_html or (f'<section class="hero aw-hero"><div class="wrap"><span class="aw-eyebrow">{e(badge)}</span>'
                         f'<h1 class="aw-h1">{e(h1)}</h1><p class="aw-lead">{lead}</p></div></section>')
    kit.write_page(path, title, desc, kit.ld_scripts(ld), navfooter.render_nav("ca", ""), kit.breadcrumb(trail), hero, None, body + faq,
                   navfooter.render_footer("ca", "", "", path))
    if not LIVE:
        f = ROOT / path.strip("/") / "index.html"
        s = f.read_text(encoding="utf-8")
        s = s.replace('content="index, follow, max-snippet:-1, max-image-preview:large"', 'content="noindex, nofollow"', 1)
        f.write_text(s, encoding="utf-8")


def main():
    out, special, audit, data_date, n_reviews, n_companies = pick()
    total_w = sum(len(c["winners"]) for v in out.values() for c in v)
    (ROOT / "data" / "awards").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "awards" / "2026.json").write_text(json.dumps({
        "year": YEAR, "live": LIVE, "ratings_collected": data_date, "rules": {"companies_per_city": MIN_COMPANIES, "winners_per_city": WINNERS, "min_reviews": MIN_REVIEWS,
                                                                      "min_rating": MIN_RATING}, "winners": out, "most_reviewed_by_region": special, "no_award": audit},
        indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    when = "2026"
    draft = ("" if LIVE else f'<div class="callout"><p><strong>Draft, not published.</strong> Ratings were collected in {e(when)} and will be refreshed before the winners are announced. '
             'Do not share this page.</p></div>')
    names = {r["code"]: r for r in regions_mod.REGIONS}
    rules = (f'<ol class="aw-steps"><li><b>Rank by Google reviews</b>Every city page ranks local installers by Google rating, weighted by how many reviews they have. A company with hundreds of good reviews ranks above one with a handful.</li>'
             f'<li><b>Check the basics</b>A winner has {MIN_REVIEWS}+ Google reviews, a rating of {MIN_RATING:.1f} or better, and a working phone or website. The company\'s own website must show that it does this work. If one fails, the next takes its place, and a city with fewer than three qualifying companies has fewer winners.</li>'
             f'<li><b>Up to {WINNERS} win</b>Up to three equal winners, listed alphabetically, because the scores at the top are often very close. Nobody pays, applies or buys anything. Money never changes a ranking.</li></ol>'
             f"<p>Ratings and review counts are from Google Maps, from {e(when)}.</p>")
    sp_rows = ""
    for rg in sorted({rg for sv in special.values() for rg in sv}, key=lambda k: (names[k]["country"] != "ca", names[k]["name"])):
        cells = "".join(f'<td>{e(special[sv][rg]["name"])}<br><span class="muted">{e(special[sv][rg]["city"])}, {special[sv][rg]["reviews"]:,} reviews</span></td>' if rg in special[sv] else "<td>n/a</td>" for sv in CATS)
        sp_rows += f"<tr><td>{e(names[rg]['name'])}</td>{cells}</tr>"
    sp = ('<h2 class="aw-sec">Most reviewed in each province and state</h2><p>A simple count, not a score: the company with the most Google reviews, among those rated '
          f'{MIN_RATING:.1f} or better.</p><div class="table-wrap"><table class="hub-table"><thead><tr><th>Region</th>' + "".join(f"<th>{e(v[0])}</th>" for v in CATS.values())
          + f"</tr></thead><tbody>{sp_rows}</tbody></table></div>")
    faqs = [("How are the winners chosen?", f"Up to {WINNERS} companies per city and category: the highest on each city's ranking whose own website shows that work, using the same score as the city pages (Google rating weighted by review count), among companies with at least {MIN_REVIEWS} reviews and a {MIN_RATING:.1f} rating or better."),
            ("Can a company pay to win or to rank higher?", "No. Nobody pays to enter, to win or to rank higher, and nobody has to apply. There is nothing to buy."),
            ("Why three winners and not one?", "Because the scores at the top are often very close. A tiny gap in a rating is not a good reason to name one company the best, so up to three are winners, listed in alphabetical order. Where fewer than three companies qualified, there are fewer winners."),
            ("I think my company's rating or listing is wrong. What can I do?", "Email hello@homepowerrebate.com. Ratings and review counts come from Google Maps, so a fix to your Google listing shows up in the next refresh. If you do not want to be listed, we remove you the same day."),
            ("Why is my city missing?", f"We name winners only where at least one ranked company meets the review, rating and service tests, and only in the cities we rank for that category.")]
    # one record per city across categories, for the finder and the city index
    cmap = {}
    for sv, cs in out.items():
        for c in cs:
            d = cmap.setdefault(f'{c["region"]}|{c["slug"]}', {"label": c["city"], "abbr": names[c["region"]]["abbr"], "region": c["region"], "slug": c["slug"], "cats": {}})
            d["cats"][sv] = {"label": SINGULAR[sv], "ranking": c["ranking_url"], "winners": [{"n": w["name"], "r": w["rating"], "c": w["reviews"], "p": w["profile"]} for w in c["winners"]]}
    order = sorted(cmap, key=lambda k: (names[cmap[k]["region"]]["country"] != "ca", names[cmap[k]["region"]]["name"], cmap[k]["label"]))
    opts, last = "", None
    for k in order:
        rg = names[cmap[k]["region"]]
        if rg["name"] != last:
            opts += ("</optgroup>" if last else "") + f'<optgroup label="{e(rg["name"])}">'
            last = rg["name"]
        opts += f'<option value="{e(k)}">{e(cmap[k]["label"])}, {e(rg["abbr"])}</option>'
    opts += "</optgroup>"
    finder = (f'<div class="aw-finder"><label for="aw-city">Find your city</label>'
              f'<select id="aw-city"><option value="">Choose your city...</option>{opts}</select>'
              f'<div id="aw-result" class="aw-result" aria-live="polite"></div></div>'
              f'<script>var AW={json.dumps(cmap, ensure_ascii=False, separators=(",", ":"))};(function(){{var s=document.getElementById("aw-city"),o=document.getElementById("aw-result");'
              'function x(t){return String(t).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c]})}'
              's.addEventListener("change",function(){var d=AW[s.value];if(!d){o.innerHTML="";return}var h="<div class=\\"aw-cities\\" style=\\"margin-top:6px\\">";'
              'for(var sv in d.cats){var c=d.cats[sv];h+="<div class=\\"aw-city\\"><h4>Best "+x(c.label.toLowerCase())+" installers in "+x(d.label)+"</h4><small>Winners, in alphabetical order</small><ol>";'
              'c.winners.forEach(function(w){h+="<li>"+(w.p?"<a href=\\""+x(w.p)+"\\">"+x(w.n)+"</a>":x(w.n))+"<span><b>"+w.r.toFixed(1)+"\\u2605</b> "+w.c.toLocaleString("en-US")+" reviews</span></li>"});'
              'h+="</ol><p style=\\"margin:10px 0 0\\"><a href=\\""+x(c.ranking)+"\\">See the full ranking</a></p></div>"}'
              'o.innerHTML=h+"</div>";if(window.gtag)gtag("event","awards_city_view",{city:s.value})})})();</script>')
    blurbs = {"heat-pump": "Warm in winter, cool in summer.", "battery": "Lights on when the grid goes off.", "solar": "Sunshine, handled."}
    n_cities = len(cmap)
    honoured = len({(c["region"], w["name"]) for v in out.values() for c in v for w in c["winners"]})
    cities_by_sv = {sv: len(out[sv]) for sv in CATS}
    shields = "".join(f'<a href="{BASE}{sv}/"><img src="/assets/awards/shield-{sv}-{YEAR}.svg" width="220" height="228" alt="Award Winner {YEAR} badge for {e(CATS[sv][0].lower())}"></a>' for sv in ("battery", "heat-pump", "solar"))
    hero = (f'<section class="hero aw-hero"><div class="wrap"><div class="aw-hero-grid"><div><span class="aw-eyebrow">And the winners are...</span>'
            f'<h1 class="aw-h1">The {YEAR} <em>Best Installers</em></h1>'
            f'<p class="aw-lead">Your neighbours left the reviews. These are the companies they loved most. Nobody paid to be here. Pick your city to meet your winners.</p></div>'
            f'<div class="aw-shields">{shields}</div></div>'
            f'<div class="aw-stats"><div><b>{total_w:,}</b><span>award wins</span></div><div><b>{honoured:,}</b><span>companies honoured</span></div>'
            f'<div><b>{n_cities}</b><span>cities</span></div><div><b>{n_reviews:,}</b><span>Google reviews read</span></div></div></div></section>')
    # the most-reviewed winners, shown up front so nobody has to hunt for them
    pool, seen = [], set()
    for sv, cs in out.items():
        for c in cs:
            for w in c["winners"]:
                pool.append((w["reviews"], sv, c, w))
    feat = []
    for sv in ("battery", "heat-pump", "solar"):
        n = 0
        for rv, v2, c, w in sorted((x for x in pool if x[1] == sv), key=lambda x: -x[0]):
            if w["name"] in seen:
                continue
            seen.add(w["name"]); feat.append((rv, sv, c, w)); n += 1
            if n == 2:
                break
    stars = "".join(f'<a class="aw-star" href="{BASE}{sv}/#{c["slug"]}"><img src="/assets/awards/shield-{sv}-{YEAR}.svg" width="62" height="64" alt="">'
                    f'<span><b>{e(w["name"])}</b><small>{e(SINGULAR[sv])} · {e(c["city"])}, {e(names[c["region"]]["abbr"])}<br><em>{w["rating"]:.1f}★</em> from {w["reviews"]:,} Google reviews</small></span></a>' for rv, sv, c, w in feat)
    trades = "".join(f'<a class="aw-trade" href="{BASE}{sv}/"><img src="/assets/awards/shield-{sv}-{YEAR}.svg" width="150" height="156" alt="Award Winner {YEAR} badge for {e(CATS[sv][0].lower())}">'
                     f'<b>Best {e(SINGULAR[sv].lower())} installers</b><span>{blurbs[sv]}<br>{cities_by_sv[sv]} cities</span><i>See every winner</i></a>' for sv in ("heat-pump", "battery", "solar"))
    index = ""
    for rg in sorted({cmap[k]["region"] for k in cmap}, key=lambda c: (names[c]["country"] != "ca", names[c]["name"])):
        chips = ""
        ks = [k for k in order if cmap[k]["region"] == rg]
        for k in ks:
            d = cmap[k]
            others = "".join(f'<a href="{BASE}{sv}/#{d["slug"]}">{e(SINGULAR[sv].lower())}</a>' for sv in d["cats"])
            chips += f'<li><a href="{BASE}{next(iter(d["cats"]))}/#{d["slug"]}">{e(d["label"])}</a><span>{others}</span></li>'
        index += f'<div class="aw-region"><h3>{e(names[rg]["name"])} <small>{len(ks)} cities</small></h3><ul>{chips}</ul></div>'
    write(BASE, f"Best Installers {YEAR}: Heat Pump, Solar and Battery Award Winners",
          f"The best-reviewed heat pump, solar and battery installers in your city for {YEAR}, picked from Google reviews. Nobody pays to win.",
          f"The {YEAR} Best Installers", "And the winners are...",
          "Your neighbours left the reviews. These are the companies they loved most. Pick your city to meet them.",
          [("Installers", "/installers/"), ("Awards " + YEAR, None)],
          draft + finder + f'<h2 class="aw-sec">Meet the most-reviewed winners</h2><p class="aw-sub">The winners with the most Google reviews in each trade.</p><div class="aw-stars">{stars}</div>'
          f'<h2 class="aw-sec">Or pick your trade</h2><div class="aw-trades">{trades}</div>'
          f'<h2 class="aw-sec">Every winning city</h2><div class="aw-regions">{index}</div>'
          f'<h2 class="aw-sec">How we picked the winners</h2>{rules}{sp}', faqs, hero_html=hero)
    for sv, (label, plural) in CATS.items():
        cs = out[sv]
        close = sum(1 for c in cs if c["third_vs_fourth_gap"] is not None and c["third_vs_fourth_gap"] < 0.02)
        repl = sum(1 for c in cs if c["replaced"])
        jump = "".join(f'<optgroup label="{e(rg["name"])}">' + "".join(f'<option value="{c["slug"]}">{e(c["city"])}</option>' for c in cl) + "</optgroup>" for rg, cl in region_groups(cs))
        body = draft + (f'<div class="aw-trade-hero"><img src="/assets/awards/shield-{sv}-{YEAR}.svg" width="170" height="176" alt="Award Winner {YEAR} badge for {e(label.lower())}">'
                        f'<div><label for="aw-jump">Jump to your city</label>'
                        f'<select id="aw-jump" onchange="if(this.value)location.hash=this.value">'
                        f'<option value="">Choose your city...</option>{jump}</select></div></div>')
        body += '<h2 class="aw-sec">The winners</h2><p class="aw-sub">Up to three equal winners in every city, in alphabetical order.</p>'
        for rg, cl in region_groups(cs):
            body += f'<h3 id="{rg["code"]}" style="margin:28px 0 12px">{e(rg["name"])}</h3><div class="aw-cities">'
            for c in cl:
                items = "".join(winner_li(w) for w in c["winners"])
                body += (f'<div class="aw-city" id="{c["slug"]}"><h4><a href="{c["ranking_url"]}">{e(c["city"])}</a></h4><small>{c["companies"]} {"company" if c["companies"] == 1 else "companies"} ranked</small><ol>{items}</ol></div>')
            body += "</div>"
        body += (f'<h2 class="aw-sec">Why these companies</h2>{rules}<p>For {e(label.lower())}: {len(cs)} cities had enough ranked companies and enough that met the tests. '
                 f"In {close} of them the third and fourth place were within 0.02 of each other, which is why we do not rank the winners against each other. "
                 f"In {repl} cities a company that would have placed in the top {WINNERS} was skipped because it failed a test, and the next one took its place.</p>")
        write(f"{BASE}{sv}/", f"Best {SINGULAR[sv]} Installers {YEAR}: Award Winners by City", f"The best-reviewed {plural} in your city for {YEAR}, picked from Google reviews. Nobody pays to win.",
              f"Best {SINGULAR[sv]} installers {YEAR}", "Your neighbours' favourites", "The companies your neighbours rated highest in each city. Find yours.",
              [("Installers", "/installers/"), ("Awards " + YEAR, BASE), (label, None)], body, faqs[:4])
    for sv, cs in out.items():
        print(sv, len(cs), "cities,", sum(len(c["winners"]) for c in cs), "winners,", sum(1 for c in cs if c["replaced"]), "cities with a skipped company")
    print(len(audit), "city lists with no award;", "ratings collected", data_date, "; LIVE =", LIVE)

if __name__ == "__main__":
    main()
