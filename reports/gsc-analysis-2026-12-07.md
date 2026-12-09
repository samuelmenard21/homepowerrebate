# GSC Content Gap Analysis — 2026-11-28 to 2026-12-04

Live data via `seo gsc-query --project=homepowerrebate` (7-day window, ends 3 days back). Run Monday 2026-12-07. Previous report: `gsc-analysis-2026-12-02.md`.

## ⚠ Read this first: the impressions drop is now 15 days old
- This window: **451 impressions, 0 clicks, 173 queries** (179 query-page rows). On 11-01 the same window had 11,207 impressions and 34 clicks.
- Daily impressions, whole site: 11-20 = 2,276 (13 clicks), 11-21 = 950, then **11-22 to 12-04 = 47 to 105 per day, average position 52 to 72**. Zero sign of recovery. The earlier dip (11-02 to 11-10) lasted 9 days; this one is at 13 days and counting.
- Not a crawl fault I can see: the home page returns 200 to a Googlebot user agent. The repo has **no commits since 2026-11-01** (last commit 8757001893d).
- **Flag:** the working tree has **192 uncommitted modified files** (for example `blog/energy-saving-ideas-bc-home-*`, `blog/bc-approved-home-battery-rebate/`). I did not make these. Someone should review them before they ship, run the pre-push size check, and re-validate JSON-LD.
- **Action for you (manual):** in Search Console check Pages (indexing), Manual actions, Security issues, and Core Web Vitals for 11-21 onward, and compare with the Google update calendar. Do not edit pages in reaction to this dip.
- Because the 7-day window is too thin to rank gaps, the analysis below treats it as a sample only. Trends from the 12-02 report (19-day window) still stand.

## Summary
- Total queries analyzed: 173 (451 impressions, 0 clicks).
- Tier 1 gaps (10+ impressions, 0 clicks): **12**
- Tier 2 gaps (20+ impressions, 1-3 clicks): **0** (no clicks at all)
- Tier 3 (5-10 impressions, 0 clicks): 15
- Biggest cluster: **PSE&G rebates**, about 150 impressions across 14 variants (33% of all), pos 65 to 80, all landing on `/programs/pseg-rebates/`. Second: BC Hydro air conditioner and appliance variants (about 50), pos 69 to 91.
- Excluded: installer names (e.g. "c2s energy", "ecologic energy advisors").

## Change ledger status (LEDGER.md)
No row has reached its check date (earliest 2027-01-21), so none is judged. Every row is "not due". No commits since 11-01, so no new ledger rows to add.

| Page | Target query | Check on | This week, exact page + query | Verdict |
| --- | --- | --- | --- | --- |
| /ca/bc/penticton/ | energy rebates penticton bc | 2027-01-21 | "penticton utilities" 6 impr, pos 46.8 | Not due |
| /ca/on/ottawa/smart-thermostats/ | free thermostat ottawa | 2027-01-21 | no volume | Not due |
| NS status post | ns heating rebate check status | 2027-01-24 | no volume (site-wide drop) | Not due |
| NS status post + HARP page | heating rebate status, harp | 2027-01-25 | "harp rebate status" 2 impr pos 17; "ns heating rebate 2026 payment dates" 4 impr pos 50 | Not due |
| /blog/ontario-smart-thermostats-100-rebate-compared/ | smart thermostat rebate | 2027-01-24 | 5 impr, pos 83.8 (was 23 before the drop) | Not due. Drop effect, not a page failure |
| /ca/qc/heat-pump/ (+ /fr/) | logivert | 2027-01-25 | no volume | Not due |
| /furnace-rebates/alberta/ | air conditioner rebate alberta | 2027-01-25 | no volume | Not due |
| /ca/nl/heating-assistance/ | oil rebate nl 2026 | 2027-01-25 | 2 impr ("newfoundland home heating rebate application form", pos 43.5) | Not due |
| /blog/bc-hydro-product-rebates-appliances/ | bc hydro air fryer rebate | 2027-01-30 | "bc hydro airfryer rebate" 1 impr pos 13 | Not due |

## Top 10 Abandoned Queries (Highest Opportunity)
Aggregated across pages, 7-day window.

| Query | Impressions | Clicks | Avg Position | CTR | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| pseg rebate program | 16 | 0 | 79.7 | 0% | Program (NJ) | Monitor (page exists) |
| pseg rebate status | 14 | 0 | 64.7 | 0% | Program (NJ) | Monitor |
| pseg rebates hvac | 14 | 0 | 75.1 | 0% | Program (NJ) | Monitor |
| pseg ac rebates | 13 | 0 | 72.9 | 0% | Program (NJ) | Monitor |
| pseg hvac rebates | 13 | 0 | 77.3 | 0% | Program (NJ) | Monitor |
| bc hydro rebates air conditioner | 12 | 0 | 80.3 | 0% | Product eligibility (BC) | Monitor / maybe new post |
| con edison air conditioner rebate program | 12 | 0 | 90.6 | 0% | Program (NY) | Monitor |
| electrical service upgrade rebate vancouver | 10 | 0 | 98.9 | 0% | City-specific (BC) | Monitor (noise) |
| mass save newton | 10 | 0 | 56.5 | 0% | City-specific (MA) | Monitor (page exists) |
| subvention pour changer panneau électrique québec | 10 | 0 | 13.9 | 0% | Product eligibility (QC, French) | Check `/ca/qc/fr/` for a panel upgrade answer |

The French panel query (pos 13.9) is the only one near page 2. Everything else sits at pos 50 to 99, where an edit cannot help.

## Recommended New Blog Posts (Top 5)
Nothing new clears the bar this week. The data is too thin and too deep in the rankings to justify new pages. The two pages queued in the 12-02 report stay queued.

1. **Is There a BC Hydro Air Conditioner Rebate? (What Actually Qualifies in 2026)** — "bc hydro rebates air conditioner" (12 impr, plus about 40 across 8 variants this week)
   - Impressions: about 50 per week across variants, pos 69 to 91. Roughly 200 per month.
   - Relevance: BC rebate focus; searchers want a yes or no. The appliance post covers AC but ranks deep.
   - Angle: answer first. **Verify at bchydro.com and cleanbc.gov.bc.ca before writing**; if there is no standalone AC rebate, say so and point to heat pumps (which also cool).
   - Difficulty: new post. It must own "air conditioner" only, so it does not compete with the appliance post (11-01 change, inside its window).
2. **Subvention fenêtres Québec 2026 (French)** — carried from 12-02 (about 140 impr in 19 days). Verify current Rénoclimat and Hydro-Québec rules first.
3. Backlog: PSE&G cluster. The page has many inbound links; the issue is ranking depth. Revisit only after the site-wide drop clears.
4. Backlog: Mass Save towns (Newton, Cambridge). Pages exist.
5. Backlog: Con Edison AC rebate (12 impr, pos 90). Page exists.

## Recommended Content Optimizations (Top 3)
1. **/blog/heat-pump-brands-comparison-mitsubishi-daikin-bosch/** — factual correction, not an SEO edit. I read the page. It already answers "Bosch vs Mitsubishi" in the first sentence in plain language, so **no ranking edit is needed**. But a banner says "BC Hydro is adding a bonus of up to $1,000 ... for installs completed between August 1 and October 31, 2026". That date has passed. **Verify with BC Hydro whether the bonus was extended, then fix or remove the banner** (log as `fact`). Also "Updated October 16, 2026" should change with it.
   - Query: "bosch vs mitsubishi heat pump", 7 impr this week at pos 37.7 (134 impr at pos 11.7 over 11-11 to 11-29).
2. **/blog/bc-hydro-product-rebates-appliances/** — inside its window. No edit.
3. **/blog/ontario-smart-thermostats-100-rebate-compared/** — inside its window. No edit.

## City Page Updates Needed
None. All city-level queries have 10 or fewer impressions at pos 40 to 99, and the pages exist (Newton, Cambridge, Penticton, Vancouver, Paradise).

## Internal Linking
Skipped (not due again): this is the first Monday, but `internal-links-2026-12-02.md` is 5 days old and is **still awaiting approval**, and the 10-27 proposal was never applied. A third proposal would duplicate them. Please review `reports/internal-links-2026-12-02.md`.

## Notes
- Data from: 2026-11-28 to 2026-12-04 (7-day) and daily totals 2026-11-20 to 2026-12-04.
- Next review: Monday 2026-12-14. If daily impressions are still under 150, spend it on the Search Console checks, not content.
- No site files were edited in this run.

## This week's list
Page changes (max 2):
1. /blog/heat-pump-brands-comparison-mitsubishi-daikin-bosch/ — fix the expired "Oct 31, 2026" BC Hydro bonus banner after verifying the current status (factual correction, allowed inside any window).
2. None.

New pages (max 2), ranked:
1. Is There a BC Hydro Air Conditioner Rebate? — verify facts first.
2. Subvention fenêtres Québec 2026 (French) — verify facts first.

Before anything ships: review the 192 uncommitted files in the repo.
