#!/usr/bin/env python3
"""Region hub cleanup: drop the legacy city list (the city finder above already links every city) and fold the long
legacy sections (rebate finder, FAQ, guides) into closed <details> so the page is short. Content stays in the HTML.
Run after build_hub_showcase.py; safe to re-run.   python3 scripts/build_hub_tidy.py
"""
import html
import json
import re
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import regions
ROOT = Path(__file__).resolve().parent.parent
HUBS = regions.HUBS
CITY_H = re.compile(r"Cities We Cover|Where HomePowerRebate operates", re.I)
FOLD = [(re.compile(r"rebate finder|rebate program", re.I), "Open the full rebate list"),
        (re.compile(r"common questions|quick questions|what you should know", re.I), "Read the questions and answers"),
        (re.compile(r"before you sign|read more", re.I), "See the guides"),
        (re.compile(r"by utility \(", re.I), "Read the utility-by-utility breakdown")]


def strip(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()


ART_FOLD = re.compile(r"common questions|quick questions|^sources|rebate finder|more .* (guides|rebates)|status by city|what closed|scams|read more", re.I)
CITY_ART = re.compile(r"cities( we cover)?$", re.I)


def tidy_article(t, have):
    """Hubs that are one flat <article> of h2 blocks: fold the long ones, drop city lists the finder covers."""
    m = re.search(r'<article class="article"[^>]*>(.*?)</article>', t, re.S)  # the restamp may already have tagged it role="main" id="main"
    if not m:
        return t
    body = m.group(1)
    parts = re.split(r"(?=<h2[ >])", body)
    out = [parts[0]]
    for p in parts[1:]:
        h2 = re.match(r"<h2[^>]*>(.*?)</h2>", p, re.S)
        title = strip(h2.group(1))
        rest = p[h2.end():]
        if "hub-fold" in rest:
            out.append(p)
            continue
        if CITY_ART.search(title):
            links = set(re.findall(r'href="(/(?:ca|us)/[a-z-]+/[a-z-]+/)"', rest))
            if links and links <= have:
                continue
        if ART_FOLD.search(title) and len(rest) > 1200:
            label = "Read the questions and answers" if re.search(r"questions", title, re.I) else "Open this section"
            # the last block still carries the closers of the article's wrapper div: they must stay outside the <details>, or the
            # markup nests wrongly, the restamp cannot wrap the page in <main>, and the hub CSS (main > .hub-block) never applies
            tail = ""
            for _ in range(max(0, len(re.findall(r"</div>", rest)) - len(re.findall(r"<div\b", rest)))):
                k = re.search(r"\s*</div>\s*$", rest)
                if not k:
                    break
                tail, rest = rest[k.start():] + tail, rest[:k.start()]
            p = p[:h2.end()] + f'\n<details class="hub-fold"><summary>{label}</summary>' + rest + "</details>\n" + tail
        out.append(p)
    res = t[:m.start(1)] + "".join(out) + t[m.end(1):]
    return re.sub(r"</div>(\s*)</details>(\s*)</article>", r"</details>\1</div>\2</article>", res)  # repair an earlier inverted fold


TOC_SKIP = re.compile(r"calculators for|not sure|weekly email|sources|newsletter|installers|not ready to talk|learn the rules before|quiz", re.I)  # last three: the LEARN block (add_learn_blocks.py)


TOC_LABELS = [(r"check (my|your) heating rebate status", "Check status"), (r"changed for bc rebates", "What changed"), (r"which bc hydro programs", "BC Hydro"), (r"solar and a battery earn", "Solar and battery"), (r"peak saver and the free", "Peak Saver"), (r"free or income-qualified", "Income-qualified"), (r"fortisbc, kelowna", "FortisBC"), (r"bc hydro bills", "Bill help"), (r"check before i sign", "Before you sign"), (r"home energy rebate in 2026", "Is there a rebate"), (r"ceip status", "CEIP by city"), (r"each upgrade", "By upgrade"), (r"closed, and what changed", "What closed"), (r"national heat pump rebate", "Federal rebate"), (r"efficiency vermont pay for a heat pump", "Heat pumps"), (r"burlington electric and the other", "Other utilities"), (r"what does weatherization pay", "Weatherization"), (r"solar, batteries, evs", "Solar and more"), (r"help is there with heating", "Bill help"), (r"are vermont.s rebates organized", "How it works"), (r"help is there with heating", "Bill help"), (r"xcel energy pay for a heat pump", "Xcel heat pumps"), (r"other xcel", "More Xcel"), (r"any colorado utility", "Any utility"), (r"city utilities", "City utilities"), (r"what does peco pay", "PECO"), (r"what does ppl", "PPL"), (r"gas works", "Gas and others"), (r"state or federal", "State and federal"), (r"can i stack", "Rebate stack"), (r"nys clean heat work", "Clean Heat"), (r"pseg long island pay", "PSEG Long Island"), (r"insulation, solar and batteries", "Solar and more"), (r"rebate finder|rebate program|by category|by utility", "Rebate finder"), (r"question|faq|ask about|what you should know", "FAQ"), (r"which .* rebates can i get", "Rebate finder"), (r"before i sign", "Guides"), (r"which .* programs can i use", "Programs"),
              (r"before you sign|read more|guides|scams", "Guides"), (r"cities", "Cities"), (r"stack", "Rebate stack"),
              (r"utility|serves you", "Your utility"), (r"statewide|federal|covers|program", "Programs"), (r"what to do next|next", "Next steps"),
              (r"heat pump|furnace", "Heat pumps"), (r"status", "Status by city"), (r"closed", "What closed"),
              # short labels for long headings (2026-12-08); these run after the rules above, on the heading's old wording
              (r"pg(&amp;|&)e", "Your utility"), (r"what you can get", "By upgrade"), (r"which nova scotia rebate", "Your rebate"),
              (r"nova scotia heating|harp", "Heating rebate"), (r"power rebate", "Power rebate"), (r"everything else", "Other rebates"),
              (r"how .*(rebates|aea).*(work|organi)", "How it works"), (r"what is open", "What is open"), (r"what has ended", "What ended"),
              (r"getting off oil", "Switch off oil"), (r"already on electric", "Electric heat"), (r"help with .*oil", "Oil bill help"),
              (r"lower.income", "Lower income"), (r"free (upgrades|help|insulation)", "Free upgrades"), (r"water heating", "Water heating"),
              (r"insulation", "Insulation"), (r"stoves", "Stoves and appliances"), (r"dependable grid", "Dependable Grid"), (r"financing", "Financing"),
              (r"heating cost", "Running costs"), (r"solar and a battery", "Solar and battery"), (r"what does home renovation savings", "What it pays"), (r"what do the assessment", "Assessments"), (r"take the solar rebate", "Solar or net metering"), (r"rules catch", "Rules that catch you"), (r"help paying", "Bill help"), (r"can.t use mass save", "Left out"), (r"pay for it", "Loans and help"), (r"solar, batteries", "Solar and more"), (r"applications get rejected", "Rejections"), (r"in 2027", "In 2027"), (r"could we not|could not confirm|did not find|did not read|not checked", "Not confirmed")]


def toc_label(title):
    for rx, label in TOC_LABELS:
        if re.search(rx, title, re.I):
            return label
    t = re.sub(r"[.?:]+$", "", title)
    return t if len(t) <= 26 else t[:26].rsplit(" ", 1)[0] + "…"


def toc_ids(mid):
    """Give every h2 an id (slug of its text) so the table of contents can link to it."""
    seen = set(re.findall(r'\bid="([^"]+)"', mid))

    def add(m):
        if re.search(r'\bid="', m.group(1)):
            return m.group(0)
        slug = re.sub(r"[^a-z0-9]+", "-", strip(m.group(2)).lower()).strip("-")[:40] or "section"
        while slug in seen:
            slug += "-x"
        seen.add(slug)
        return f'<h2{m.group(1)} id="{slug}">{m.group(2)}</h2>'
    return re.sub(r"<h2([^>]*)>(.*?)</h2>", add, mid, flags=re.S)


def tidy(t):
    a = t.find("<!-- HUB-SHOWCASE-END -->")
    b = t.find("<!-- CANONICAL-FOOTER-START")
    if a < 0 or b < 0:
        return t
    a += len("<!-- HUB-SHOWCASE-END -->")
    head, mid, tail = t[:a], t[a:b], t[b:]
    showcase = t[t.find("<!-- HUB-SHOWCASE-START -->"):a]
    have = set(re.findall(r'href="(/[^"]+)"', showcase))
    out, pos = [], 0
    for m in re.finditer(r"<section\b[^>]*>.*?</section>", mid, re.S):
        out.append(mid[pos:m.start()])
        s = m.group(0)
        pos = m.end()
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", s, re.S)
        title = strip(h2.group(1)) if h2 else ""
        if h2 and CITY_H.search(title):
            links = set(re.findall(r'href="(/(?:ca|us)/[a-z-]+/[a-z-]+/)"', s))
            for u in sorted(links - have):  # region pages the finder lacks move into "Explore more"
                nm = u.strip("/").split("/")[-1].replace("-", " ").title() + " guide"
                chip = f'<a class="hs-chip" href="{u}">{nm}</a>'
                k = head.rfind('<div class="hs-chips">')
                if k >= 0:
                    e2 = head.find("</div>", k)
                    head = head[:e2] + chip + head[e2:]
                    have.add(u)
            if links <= have:
                continue  # every city is now reachable from the finder
        if h2 and "hub-fold" not in s and len(s) > 2000:
            label = next((l for rx, l in FOLD if rx.search(title) or (rx.pattern.startswith("rebate finder") and 'id="rebate-finder"' in s[:200])), None)
            if label:
                ins = h2.end()
                lede = re.match(r'\s*<p class="lede">.*?</p>', s[ins:], re.S)
                if lede:
                    ins += lede.end()
                close = s.rfind("</div>", 0, s.rfind("</section>"))
                if close > ins:
                    s = s[:ins] + f'\n<details class="hub-fold"><summary>{label}</summary>' + s[ins:close] + "</details>\n" + s[close:]
        out.append(s)
    out.append(mid[pos:])
    mid = "".join(out).replace('href="#cities"', 'href="#find-city"')
    mid = re.sub(r"<!-- HUB-TOC-START -->.*?<!-- HUB-TOC-END -->\s*", "", mid, flags=re.S)
    mid = re.sub(r'<nav class="toc"[^>]*>.*?</nav>\s*', "", mid, flags=re.S)
    mid = toc_ids(mid)
    links = ['<a href="#find-city">Find your city</a>']
    for m in re.finditer(r'<h2[^>]*\bid="([^"]+)"[^>]*>(.*?)</h2>', mid, re.S):
        title = INV.get(_norm(strip(m.group(2))), strip(m.group(2)))
        if TOC_SKIP.search(title) or len(links) >= 7:
            continue
        label = toc_label(title)
        if any(f">{label}<" in l for l in links):
            continue
        links.append(f'<a href="#{m.group(1)}">{label}</a>')
    toc = ('<!-- HUB-TOC-START --><nav class="toc" aria-label="On this page"><span class="toc-lbl">On this page:</span>'
           + "".join(links) + "</nav><!-- HUB-TOC-END -->")
    mid = "\n" + toc + mid
    r = (head + mid + tail).replace('href="#cities" class="btn"', 'href="#find-city" class="btn"')
    if "<article" in mid:
        r = tidy_article(r, have)
    return r


# Generic legacy headings become the question a visitor would ask (2026-12-08). The id stays, so contents links and anchors keep working.
Q_HEADINGS = [(r"common questions|quick questions", "What do people ask about {n} rebates?"),
              (r"what to do next", "What should I do next in {n}?"),
              (r"rebate finder, by category", "Which {n} rebates can I get?"),
              (r"read more", "Where can I read more about {n} rebates?"),
              (r"what we could not confirm", "What could we not confirm in {n}?"),
              (r"what has closed", "Which {n} rebates have closed?"),
              (r"statewide programs that apply no matter your utility", "Which {n} programs apply on any utility?")]


# Region-specific legacy headings (BC and Ontario, 2026-12-08), keyed by hub path. Same ids, so contents links keep working.
REGION_Q = json.loads((ROOT / "data" / "hub-headings.json").read_text(encoding="utf-8"))


def _norm(x):
    return html.unescape(x).replace("\u2019", "'").replace("\u2014", "-").strip()


# a renamed heading maps back to its old text so the contents-bar label does not depend on the new wording
INV = {_norm(v): _norm(k) for d in REGION_Q.values() for k, v in d.items()}


def question_headings(t, name, path=""):
    own = {_norm(k): v for k, v in REGION_Q.get(path, {}).items()}
    t = re.sub(r"<h2([^>]*)>(.*?)</h2>", lambda m: f"<h2{m.group(1)}>{html.escape(own[_norm(strip(m.group(2)))], quote=False)}</h2>" if _norm(strip(m.group(2))) in own else m.group(0), t, flags=re.S)

    def sub(m):
        title = strip(m.group(2))
        for rx, q in Q_HEADINGS:
            if re.fullmatch(rx, title, re.I):
                return f"<h2{m.group(1)}>{q.format(n=name)}</h2>"
        return m.group(0)
    return re.sub(r"<h2([^>]*)>(.*?)</h2>", sub, t, flags=re.S)


def clean_head(t):
    """Drop the per-hub city-picker script (the shared nav picks the region from the URL) and the old Home / All States strip."""
    t = re.sub(r"\s*<script>\s*document\.addEventListener\('DOMContentLoaded', function \(\) \{ showProvinceCities\('[a-z]+'\); \}\);\s*</script>", "", t, count=1)
    t = re.sub(r'\s*<section class="wrap"[^>]*>\s*<div[^>]*>\s*<span[^>]*><a href="/">&larr; Home</a></span>\s*<span[^>]*><a href="/(?:us|ca)/">All [A-Za-z ]+</a></span>\s*</div>\s*</section>', "", t, count=1)
    return t


def main():
    for reg in HUBS:
        f = ROOT / reg / "index.html"
        t = clean_head(f.read_text(encoding="utf-8"))
        n = question_headings(tidy(t), regions.BY_CODE[regions.CODE_BY_PATH[reg]]["name"], reg)
        f.write_text(n, encoding="utf-8")
        print(reg, len(t), "->", len(n))


if __name__ == "__main__":
    main()
