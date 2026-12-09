#!/usr/bin/env python3
"""Link the six running-cost tools from the blog posts a reader would come from (added 2026-12-09). A post-step; marker COST-BLOG-LINK-START/END.

Each post below gets one short box before the end of the article with two or three links to the tools that answer the question the post raises
(gas, oil, baseboard, electric bill, cold weather), with plain anchors that differ from post to post. Which tool fits which post is the table POSTS;
it is a hand choice (a post about Ontario links the Canada page, a Massachusetts one the state page). The marker ends in -LINK, so sitemap dates ignore it.
Never hand-edit the block; add a post to POSTS and rerun."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from apply_canonical_nav_footer import content_insert_point  # noqa: E402

MARK = "COST-BLOG-LINK"
S, P = "/heat-pump-vs-gas-cost-by-state/", "/ca/heat-pump-vs-gas-cost-by-province/"
BILL, COLD, OIL, BB = "/heat-pump-electric-bill-increase/", "/heat-pump-cold-weather-ranking/", "/heat-pump-vs-oil-propane-cost/", "/heat-pump-vs-electric-baseboard-cost/"

POSTS = {
    # cold weather
    "heat-pump-bc-winter-actually-works": [(COLD, "See how hard winter is on a heat pump in 140 cities"), (P, "Compare heat pump and gas running cost in BC")],
    "heat-pump-winter-bc": [(COLD, "Check your city's coldest nights and hours below zero"), (P, "What a heat pump costs to run next to gas in BC")],
    "heat-pumps-cold-climate-bc-winter": [(COLD, "Rank of cities by how cold winter gets"), (BILL, "How much a heat pump adds to your electric bill")],
    "heat-pump-winter-massachusetts": [(COLD, "See Boston and other cities on the cold-weather ranking"), (S, "Heat pump vs gas running cost by state")],
    "heat-pump-winter-ontario": [(COLD, "Where Ontario cities rank for winter cold"), (P, "Heat pump vs gas running cost in Ontario")],
    "heat-pumps-alberta-saskatchewan-cold-federal-rebate": [(COLD, "How cold Prairie cities get, ranked"), (P, "Heat pump vs gas running cost in Saskatchewan and Manitoba")],
    "heat-pump-myths-busted": [(COLD, "Test the cold-weather myth with real hourly weather"), (S, "See the yearly cost by state")],
    # running cost, buying, switching
    "heat-pump-buyers-guide": [(S, "Heat pump vs gas yearly cost, state by state"), (BILL, "What a heat pump does to your electric bill"), (BB, "Replacing baseboards? See the saving")],
    "heat-pumps-explained-bc": [(P, "Compare heat pump and gas running cost in BC"), (BB, "Heat pump vs electric baseboard heat")],
    "heat-pump-vs-air-conditioner-furnace": [(S, "Heat pump vs gas furnace yearly cost by state"), (P, "The same comparison for Canadian provinces")],
    "furnace-buying-guide": [(S, "What a gas furnace costs to run next to a heat pump"), (OIL, "Heating with oil or propane? Compare the cost")],
    "heat-pump-natural-gas-home-federal-rebate": [(S, "Will a heat pump cost more than gas? Check your state"), (P, "Check your province"), (BILL, "How your electric bill changes")],
    "should-you-wait-federal-heat-pump-rebate": [(P, "Running cost of a heat pump vs gas in your province"), (BILL, "How much more electricity a heat pump uses")],
    "fair-heat-pump-quote-canada": [(P, "Yearly running cost to weigh against a quote"), (BILL, "Estimate the electric bill change")],
    "9-questions-to-ask-heat-pump-installer": [(BILL, "Estimate how much a heat pump adds to your bill"), (COLD, "Check how cold your city gets")],
    "heat-pump-brands-comparison-mitsubishi-daikin-bosch": [(COLD, "How hard winter is on a heat pump where you live"), (S, "Yearly running cost by state")],
    "mitsubishi-vs-daikin-heat-pump-bc-cost": [(P, "What a heat pump costs to run in BC"), (COLD, "Winter hours below the cold limit")],
    # heat pump or solar
    "heat-pump-or-solar-bc": [(P, "Heat pump vs gas running cost in BC"), (BB, "Heat pump vs electric baseboard")],
    "heat-pump-or-solar-ontario": [(P, "Heat pump vs gas running cost in Ontario"), (BILL, "How much more electricity a heat pump uses")],
    "heat-pump-or-solar-massachusetts": [(S, "Heat pump vs gas yearly cost in Massachusetts"), (OIL, "Heat pump vs oil and propane")],
    "heat-pump-or-solar-new-york": [(S, "Heat pump vs gas yearly cost in New York"), (OIL, "Heat pump vs oil and propane")],
    "heat-pump-or-solar-california": [(S, "Heat pump vs gas yearly cost in California"), (BILL, "How a heat pump changes your bill")],
    "heat-pump-or-solar-bay-area": [(S, "Heat pump vs gas yearly cost in California"), (BILL, "How a heat pump changes your bill")],
    "heat-pump-or-solar-inland-empire": [(S, "Heat pump vs gas yearly cost in California"), (BILL, "How a heat pump changes your bill")],
    "heat-pump-or-solar-san-diego": [(S, "Heat pump vs gas yearly cost in California"), (BILL, "How a heat pump changes your bill")],
    # electric heat, oil and income-qualified
    "free-heat-pump-bc-income-qualified": [(BB, "How much less electricity a heat pump uses than baseboards"), (P, "Heat pump vs gas running cost in BC")],
    "cleanbc-income-qualified-free-heat-pump-2026": [(BB, "Heat pump vs electric baseboard, kWh and dollars"), (P, "Heat pump vs gas running cost in BC")],
    "heat-pump-rebates-income-tiers-bc-2026": [(BB, "Switching from baseboards: what you save a year"), (P, "Heat pump vs gas running cost in BC")],
    "ontario-heat-pump-rebate-tiers-explained": [(BB, "Heat pump vs electric baseboard in Ontario"), (P, "Heat pump vs gas running cost in Ontario")],
    "vermont-heat-pump-rebates-efficiency-vermont-2026": [(OIL, "Heat pump vs oil and propane in Vermont"), (BB, "Heat pump vs electric baseboard"), (COLD, "How cold Vermont cities get")],
    "oil-to-heat-pump-seattle-2000-milestone": [(OIL, "Heat pump vs heating oil, yearly cost by state"), (S, "Heat pump vs gas by state")],
    "newfoundland-oil-heat-prices-heat-pump-rebate": [(BB, "Heat pump vs electric baseboard heat"), (COLD, "How cold Newfoundland and Canadian cities get")],
    "new-york-cities-ranked-fastest-heat-pump-payback": [(S, "Yearly running cost in New York and other states"), (OIL, "Heat pump vs oil and propane")],
    "6-new-york-heat-pump-programs-stack-together": [(S, "What a heat pump costs to run in New York"), (OIL, "Heat pump vs oil and propane")],
    "7-california-heat-pump-rebates-you-can-stack": [(S, "What a heat pump costs to run in California"), (BILL, "How a heat pump changes your electric bill")],
    "top-5-california-cities-heat-pump-rebate": [(S, "Heat pump vs gas yearly cost in California"), (COLD, "Winter cold by city")],
    "upstate-ny-rebate-guide-buffalo-rochester-syracuse": [(COLD, "How cold Buffalo, Rochester and Syracuse get"), (OIL, "Heat pump vs oil and propane")],
    "heat-pump-water-heater-easiest-upgrade": [(BILL, "How a heat pump changes your electric bill")],
}


def box(links):
    items = " &middot; ".join(f'<a href="{p}">{t}</a>' for p, t in links)
    return (f'<!-- {MARK}-START --><aside style="max-width:880px;margin:24px auto;padding:0 20px;" aria-label="Running-cost tools"><p style="background:#f5efe5;border-radius:8px;'
            f'padding:14px 18px;margin:0;"><b>Run the numbers for your home:</b> {items}</p></aside><!-- {MARK}-END -->')


def main():
    changed = missing = 0
    for slug, links in POSTS.items():
        f = ROOT / "blog" / slug / "index.html"
        if not f.exists():
            print("missing post:", slug)
            missing += 1
            continue
        s = f.read_text(encoding="utf-8")
        a, b = f"<!-- {MARK}-START -->", f"<!-- {MARK}-END -->"
        base = re.sub(re.escape(a) + ".*?" + re.escape(b) + r"\n?", "", s, flags=re.S)
        i = base.rfind("</article>")
        if i < 0:
            i = content_insert_point(base)  # older posts without an <article> wrapper
        new = base[:i] + box(links) + "\n" + base[i:]
        if new != s:
            f.write_text(new, encoding="utf-8")
            changed += 1
    print(f"cost tool links: {changed} of {len(POSTS)} posts updated, {missing} missing")


if __name__ == "__main__":
    main()
