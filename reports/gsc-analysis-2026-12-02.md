# GSC Content Gap Analysis — 2026-11-23 to 2026-11-29

Live data via `seo gsc-query --project=homepowerrebate` (7-day window, ends 3 days back). Run Wednesday 2026-12-02. Previous report: `gsc-analysis-2026-11-01.md`. (No reports exist for 11-09 to 11-23; the last ledger "open items" review date of 11-09 was not run.)

## ⚠ Read this first: Google impressions collapsed
- This 7-day window has **438 impressions and 1 click** (180 unique queries). The 11-01 report had 11,207 impressions and 34 clicks.
- Daily impressions (whole site) are on/off, not a slow decline:
  - 10-20 to 11-01: 2,100 to 4,100 per day.
  - **11-02 to 11-10: 21 to 50 per day** (average position 45 to 57).
  - 11-11 to 11-21: back to 1,000 to 3,000 per day (11-15 and 11-16 dipped to ~100).
  - **11-22 to 11-29: 47 to 105 per day, average position 52 to 69.** Still down as of the last data day.
- Not a site fault that I can see. Today `/`, `/robots.txt`, `/sitemap.xml`, the NS status post, the NS HARP page and the NL page all return 200 to a Googlebot user agent. The NS status post has `index, follow` and a correct canonical. robots.txt allows everything except template files. The repo has no site commits since 2026-11-01.
- It is the same pattern as the 11-02 to 11-10 dip, which recovered on its own after 9 days. Probable cause is ranking volatility on Google's side (positions slid to 50 to 70, so the pages are still indexed but sit deep). I cannot confirm that from here.
- **Action for you (manual, I cannot do it):** in Search Console check Pages (indexing), Manual actions, and Security issues for the week of 11-21; look at Core Web Vitals; compare with a Google core update calendar. Do not edit pages in response to this dip. Edits during a volatile stretch make it impossible to tell what worked.
- Because the 7-day window is too thin to analyze, the tables below use two views: the required 7-day window (11-23 to 11-29) and a supplemental 19-day window (11-11 to 11-29, 12,374 impressions, 21 clicks, 2,191 queries), which includes the recovered days.

## Summary
- Total queries analyzed: 180 in the 7-day window (186 query-page rows, 438 impressions, 1 click); 2,191 in the 19-day window.
- Tier 1 gaps (10+ impressions, 0 clicks): **10** in the 7-day window; **268** in the 19-day window.
- Tier 2 gaps (20+ impressions, 1-3 clicks, CTR under 5%): **0** in the 7-day window; 6 in the 19-day window.
- Tier 3 (5-10 impressions, 0 clicks): about 12 in the 7-day window; 342 in the 19-day window.
- Biggest clusters in the 7-day window: PSE&G rebates (about 66 impressions, 15% of all, positions 66 to 82); BC Hydro appliance rebates (29); Bosch vs Mitsubishi (26). Nova Scotia status queries, which were 25% of impressions on 11-01, are almost absent this week (1 impression), which fits the site-wide dip.
- Excluded: installer names, street addresses and phone-number queries (e.g. "heat pump installation near me" landing on Chula Vista installer page, Climate Masters West Babylon).

## Change ledger status (LEDGER.md)
No ledger row has reached its check date (earliest is 2027-01-21). None is judged. The 11-01 commit (BC Hydro appliances meta) already has a row. There are no site commits since, so no new rows to add.

| Page | Target query | Check on | Early read (19-day window, exact page + query) | Verdict |
| --- | --- | --- | --- | --- |
| /ca/bc/penticton/ | energy rebates penticton bc | 2027-01-21 | Only 7 impressions for "penticton utilities" at pos 46.9 this week; no usable sample | Not due |
| /ca/on/ottawa/smart-thermostats/ | free thermostat ottawa | 2027-01-21 | 72 impressions, pos 36.9, 0 clicks (was 47.6 / 120 at change) | Not due. Position better, page still deep |
| NS status post | ns heating rebate check status | 2027-01-24 | 293 impressions at pos 5.7, 0 clicks; the whole cluster is 700+ impressions with 1 to 3 clicks | Not due. See note below |
| NS status post + HARP program page | heating rebate status, harp nova scotia | 2027-01-25 | status post pos 4 to 7 on most variants; HARP page "harp status" 38 impr at pos 5.9 | Not due |
| /blog/ontario-smart-thermostats-100-rebate-compared/ | smart thermostat rebate, ecobee rebate | 2027-01-24 | "smart thermostat rebate" 127 impr, pos 23.1 (was 27.3); "ontario thermostat rebate 2026" 91 impr, pos 8.5 | Not due. Progressing |
| /ca/qc/heat-pump/ and /fr/ | logivert, programme logivert | 2027-01-25 | "programme logivert" 38 impr pos 76; "subvention logivert" 36 impr pos 75 | Not due. No movement yet |
| /furnace-rebates/alberta/ | air conditioner rebate alberta | 2027-01-25 | No volume this week | Not due |
| /ca/nl/heating-assistance/ | oil rebate nl 2026, home heating rebate 2026 | 2027-01-25 | "oil rebate nl 2026" 66 impr pos 8.8, 1 click; "home heating rebate 2026" 57 impr pos 7.8, 0 clicks; best page this period (489 impr, 8 clicks, pos 8.2 for 11-17 to 11-20) | Not due. Progressing |
| /blog/bc-hydro-product-rebates-appliances/ | bc hydro air fryer rebate | 2027-01-30 | "bc hydro air fryer rebate" 57 impr, pos 9.8, 0 clicks; "bc hydro rebates" 263 impr at pos 3.1, 0 clicks | Not due |

**Note on the NS status post:** it sits at position 4 to 6 for hundreds of impressions and gets almost no clicks (1 click on 177 impressions for "check status of heating rebate" at 4.6). That is a click problem, not a ranking problem, and the likely cause is that Google answers the question in a box above the result. The post already had an answer-first pass on 10-26/27 and is inside its window. Leave it alone until 2027-01-24.

## Top 10 Abandoned Queries (Highest Opportunity)
Aggregated across pages. 7-day window first, then the 19-day view, because the 7-day sample is tiny.

**7-day window (11-23 to 11-29):**

| Query | Impressions | Clicks | Avg Position | CTR | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| bosch vs mitsubishi heat pump | 26 | 0 | 25.6 | 0% | Brand comparison | Optimize (not in ledger) |
| mass save newton | 15 | 0 | 58.4 | 0% | City-specific (MA) | Monitor (pos too deep) |
| subvention fenêtres québec 2026 | 13 | 0 | 76.2 | 0% | Product eligibility (QC, French) | New post |
| bc hydro rebates air conditioner | 12 | 0 | 76.2 | 0% | Product eligibility (BC) | New post (page covers AC, but at pos 76) |
| how to lower heating bills in wenatchee | 12 | 0 | 80.5 | 0% | How-to (WA) | Monitor |
| home insulation mount pearl | 11 | 0 | 67.2 | 0% | City-specific (NL) | Monitor (page exists) |
| mass save cambridge | 11 | 0 | 69.5 | 0% | City-specific (MA) | Monitor (page exists) |
| pseg rebates hvac | 11 | 0 | 73.5 | 0% | Program (NJ) | Monitor (page exists, pos 70+) |
| con edison air conditioner rebate program | 10 | 0 | 91.2 | 0% | Program (NY) | Monitor |
| pseg heat pump rebate | 10 | 0 | 72.8 | 0% | Program (NJ) | Monitor |

**19-day window (11-11 to 11-29), non-NS, best targets:**

| Query | Impressions | Clicks | Avg Position | Page | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| bosch vs mitsubishi heat pump | 134 | 0 | 11.7 | /blog/heat-pump-brands-comparison-mitsubishi-daikin-bosch/ | Brand comparison | Optimize |
| bc hydro rebates | 263 | 0 | 3.1 | /blog/bc-hydro-product-rebates-appliances/ | Program | Not due (11-01 change) |
| smart thermostat rebate | 127 | 0 | 23.1 | /blog/ontario-smart-thermostats-100-rebate-compared/ | Product | Not due |
| mysa vs ecobee | 46 | 0 | 18.4 | /blog/smart-thermostat-comparison-nest-ecobee-honeywell-mysa/ | Brand comparison | Leave: title already "Mysa vs Ecobee vs Nest" |
| bc hydro rebates air conditioner | 59 | 0 | 51.5 | /blog/bc-hydro-product-rebates-appliances/ | Product eligibility | New post |
| subvention fenêtres québec 2026 + écoénergétiques + logisvert fenêtres | 44 + 42 + 55 | 0 | 60 to 78 | /ca/qc/quebec-city/fr/, /ca/qc/fr/ | Product eligibility (QC) | New post |
| is the bc hydro peak saver battery rebate worth it | 42 | 0 | 19.5 | /blog/bc-hydro-peak-saver-explained/ | How-to | Monitor |
| home insulation paradise | 38 | 0 | 18.2 | /ca/nl/paradise/ | City-specific (NL) | Monitor |

## Recommended New Blog Posts (Top 5)
Only two clear gaps survive the "no existing content" test and have enough signal. The rest are monitor.

1. **Is There a BC Hydro Air Conditioner Rebate? (What Actually Qualifies in 2026)** — "bc hydro rebates air conditioner" and variants ("bc hydro air conditioning rebate", "bc hydro ac rebate", "bc hydro air conditioner program")
   - Impressions: about 80 across variants in 19 days (59 + 12 + 4 + 3 + 2), mostly at pos 50 to 76. Roughly 100 to 150 per month.
   - Relevance: BC rebate focus; the existing appliance post mentions air conditioners 10 times but is not winning the query. Searchers want a yes or no.
   - Angle: answer in the first sentence. **Verify the facts first from bchydro.com and cleanbc.gov.bc.ca** before writing; I have not confirmed whether a standalone AC rebate exists. If it does not, say so plainly and point to the heat pump rebate (which also cools). Link to the heat pump pages and the appliance post.
   - Difficulty: new post. Risk: overlaps the appliance post that changed 11-01. Make this post own "air conditioner" only and leave the air fryer content there.
2. **Subvention pour fenêtres au Québec 2026: ce qui est admissible (Rénoclimat)** — "subvention fenêtres québec 2026", "subvention fenêtres écoénergétiques québec", "logisvert fenêtres"
   - Impressions: about 140 in 19 days across three variants, pos 60 to 78. About 220 per month.
   - Relevance: QC French pages exist (/ca/qc/fr/, /ca/qc/quebec-city/fr/) but there is no windows page (`ca/qc/windows/` does not exist). The 10-27 Logivert edit shows French misspellings drive impressions ("logisvert").
   - Angle: plain French, answer first (amount, who qualifies, how to apply), include the common misspelling once. **Verify current Rénoclimat and Hydro-Québec window subsidy rules first.**
   - Difficulty: new page, French.
3. Backlog (monitor, do not write yet): **PSE&G rebates** cluster (about 10 query variants, 66 impressions this week, pos 66 to 82). A program page already exists with 192 inbound links; the problem is ranking depth, not coverage.
4. Backlog: **Mass Save by town** ("mass save newton" 35 impr 19-day pos 43; "mass save cambridge" 11). Town pages exist. Only revisit if positions reach the top 20.
5. Backlog: **Wenatchee / Washington heating bills** ("how to lower heating bills in wenatchee", 46 impr, pos 48). WA LIHEAP page exists. One-town queries; skip unless more WA towns appear.

## Recommended Content Optimizations (Top 3)
1. **/blog/heat-pump-brands-comparison-mitsubishi-daikin-bosch/** — "bosch vs mitsubishi heat pump": 134 impressions in 19 days at pos 11.7, 0 clicks; 610 impressions in 90 days at pos 14.3. Not in the ledger, so fair game. Title is already "Bosch vs Mitsubishi Heat Pump (2026)".
   - Add: a two-sentence plain verdict at the very top (which brand fits which home, one price range each). **I have not read the page body; check it first.** If the verdict is already above the fold, do nothing.
   - Missing sections (to confirm): cost range per brand in BC, cold-weather rating, warranty length.
   - Estimated CTR lift: low (2 to 4% at pos 11 to 14). The real gain would come from moving to the top 10.
2. **/blog/bc-hydro-product-rebates-appliances/** — "bc hydro rebates" 263 impressions at pos 3.1 with 0 clicks. Inside its window (11-01 change). **No edit.** Only watch whether clicks arrive.
3. **/blog/ontario-smart-thermostats-100-rebate-compared/** — inside its window (10-26 change). **No edit.**

## City Page Updates Needed
None this week. Every city-level query has under 15 impressions at positions 40 to 90, and all the city pages exist. The three below are noted so they are not forgotten:
- Newton, MA: "mass save newton" (15 impressions, pos 58). Page exists; no edit.
- Mount Pearl, NL: "home insulation mount pearl" (11 impressions, pos 67); Paradise, NL "home insulation paradise" (38 in 19 days, pos 18). Pages exist; Paradise is the only one near page 2. Check that its H1 says "home insulation" if you ever touch it.
- Vancouver: "electrical service upgrade rebate vancouver" (8 impressions, pos 98). Noise.

## Internal Linking
Last report: `internal-links-2026-10-27.md` (36 days ago, so a refresh was due). **Not repeated.** The 10-27 proposal has not been approved or applied (no commits to blog or city pages since 11-01 touch it), so a second proposal would duplicate it. See `internal-links-2026-12-02.md`.

## Notes
- Data from: 2026-11-23 to 2026-11-29 (7-day), 2026-11-11 to 2026-11-29 (19-day supplement), 2026-09-01 to 2026-11-29 (90-day, for internal links).
- Next review: Monday 2026-12-07. If daily impressions are still under 100, spend the review on the Search Console checks above rather than on content.
- No site files were edited in this run.

## This week's list
Page changes (max 2):
1. /blog/heat-pump-brands-comparison-mitsubishi-daikin-bosch/ — read the top of the page; add a plain two-sentence verdict only if missing. Pos 11.7 to 14.3 is the closest query to the top 10 outside any ledger window.
2. None. Every other candidate is either inside its 90-day window or too deep (pos 50+) to fix by editing.

New pages (max 2), ranked:
1. Is There a BC Hydro Air Conditioner Rebate? — verify facts first.
2. Subvention fenêtres Québec 2026 (French) — verify facts first.

Hold all edits that react to the impressions drop until Google's volatility settles.
