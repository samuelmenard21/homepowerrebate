# GSC Content Gap Analysis — 2026-12-05 to 2026-12-11

Live data via `seo gsc-query --project=homepowerrebate` (7-day window, ends 3 days back). Run Thursday 2026-12-17 (re-run of the weekly task). Previous report: `gsc-analysis-2026-12-07.md`. Ledger read from `origin/main` (see Notes: the copy in this checkout is stale).

## ⚠ Read this first: the impressions drop is now 20 days old, and one earlier claim needs correcting
- This window: **355 impressions, 0 clicks, 149 queries** (154 query-page rows). The 11-01 window had 11,207 impressions and 34 clicks.
- Daily impressions, whole site: 11-20 = 2,276 (13 clicks), 11-21 = 950, then **11-22 to 12-11 = 47 to 105 per day, average position 52 to 72**. No recovery yet. The earlier dip (11-02 to 11-10) lasted 9 days and ended on its own on 11-11; this one is 20 days.
- **Correction to the 12-02 and 12-07 reports.** They said "no commits since 2026-11-01". That came from a stale checkout (branch `claude/linkedin-posts`). `origin/main` has many commits in the days just before the drop. Notably:
  - 11-18: heat pump installer hub taken off noindex; four ranking pages retitled (#245).
  - 11-19: **32 pages set to noindex** and dropped from the sitemap, 962 to 931 URLs (#249); **quizzes moved below the first answer on 231 blog posts** (#252); author, method and reviewed-by trust pages (#250); federal heat pump facts and pillar retitle (#246, #253).
  - 11-20: sitemap lastmod logic changed (#262); federal page rewrite (#255); external links pointed at final URLs (`67c7627`).
  - 11-21: share cards added to 47 pages (#266); 40 weakly linked pages got links (#265).
- These changes landed 1 to 3 days before the 11-22 drop. See the on/off log check at the end of this report: **it does not support them as the cause.**
- Our own fixes since then (expired-bonus work, 12-07 onward) came after the drop started, so they did not cause it.
- **Action for you (manual, I cannot do it):** in Search Console check Pages (indexing) for the 32 noindexed URLs and the sitemap, Manual actions, Security issues and Core Web Vitals from 11-21. Check whether a Google update was announced around 11-21. If the drop is still on in another week, consider whether the 11-19 sitewide blocks (quiz move on 231 posts, noindex on 32 pages) should be reviewed. I am not recommending a revert: the evidence does not support it yet.
- No edits to reacted-to pages this week.

## Summary
- Total queries analyzed: 149 (355 impressions, 0 clicks).
- Tier 1 gaps (10+ impressions, 0 clicks): **4**
- Tier 2 gaps (20+ impressions, 1-3 clicks): **0** (no clicks at all)
- Tier 3 (5-10 impressions, 0 clicks): 13
- Biggest cluster: **Mass Save** program and assessment queries, about 86 impressions (24%) across about 20 variants, all landing on `/blog/mass-save-home-energy-assessment-explained/` at positions 41 to 87. Second: PSE&G rebates (about 33, pos 62 to 85, `/programs/pseg-rebates/`); third: Tesla Powerwall 3 (about 32, pos 56 to 91, `/batteries/tesla-powerwall-3/`).
- Excluded: installer-name and phone queries.

## Change ledger status (LEDGER.md on origin/main)
No row has reached its check date, so none is judged. Earliest open row is the 11-19 BC prune (check 2026-12-19, in two days; 26 impressions in 90 days before the change, so there is little to measure).

| Page | Target query | Check on | This week, exact page + query | Verdict |
| --- | --- | --- | --- | --- |
| 18 BC city heat pump guides + 14 hub pages (noindex 11-19) | n/a (prune) | 2026-12-19 | Not measurable: pages had almost no impressions | Not due. Judge on 12-19 only for "no harm" |
| /ca/bc/penticton/ | energy rebates penticton bc | 2027-01-21 | "penticton utilities" 5 impr, pos 49.2 | Not due |
| /ca/on/ottawa/smart-thermostats/ | free thermostat ottawa | 2027-01-21 | no volume | Not due |
| NS status post, NS HARP page | heating rebate status, harp | 2027-01-24/25 | "harp status" 4 impr pos 36.0; "check status of heating rebate" 4 impr pos 76 | Not due. Cluster is almost absent site-wide |
| /blog/ontario-smart-thermostats-100-rebate-compared/ | smart thermostat rebate | 2027-01-24 | no volume | Not due |
| /ca/bc/smart-thermostats/ (rank row) | smart thermostat rebate | n/a | 4 impr, pos 88.5 | Not due |
| /blog/bc-hydro-product-rebates-appliances/ | bc hydro air fryer rebate | 2027-01-30, 2027-02-16 | "bc hydro air fryer rebate" 2 impr pos 57.5 | Not due |
| /blog/heat-pump-brands-comparison-mitsubishi-daikin-bosch/ | bosch vs mitsubishi heat pump | 2027-02-16 | no volume | Not due |
| Expired-bonus and expired-offer fact fixes (12-07 to 12-17) | n/a | 2027-03 | n/a | Not due. Fact corrections, no ranking claim |

Ledger rows for everything shipped since the last run (PRs 313, 337, 365, 369, 379, 387, 400, 409) are already on `origin/main`.

## Top 10 Abandoned Queries (Highest Opportunity)
Aggregated across pages, 7-day window.

| Query | Impressions | Clicks | Avg Position | CTR | Category | Status |
| --- | --- | --- | --- | --- | --- | --- |
| mass save | 14 | 0 | 61.8 | 0% | Program (MA) | Monitor |
| bc hydro rebates air conditioner | 13 | 0 | 77.6 | 0% | Product eligibility (BC) | Monitor (page exists) |
| mass save program | 13 | 0 | 64.7 | 0% | Program (MA) | Monitor |
| power wall 3 | 13 | 0 | 90.6 | 0% | Product (battery) | Monitor |
| canada greener homes grant windows | 9 | 0 | 72.6 | 0% | Product eligibility (federal) | Monitor |
| con edison air conditioner rebate program | 8 | 0 | 87.1 | 0% | Program (NY) | Monitor |
| mass save home energy assessment | 8 | 0 | 75.2 | 0% | Program (MA) | Monitor |
| mass save appointment | 7 | 0 | 73.6 | 0% | How-to (MA) | Monitor |
| calgary resilient roofing rebate | 6 | 0 | 70.2 | 0% | City-specific (AB) | Monitor |
| heating assistance rebate | 6 | 0 | 76.8 | 0% | Program (NS) | Monitor |

Nothing here is near the top 20. Every position is 36 to 100 and impressions are single digits, which is the site-wide dip, not a content gap.

## Recommended New Blog Posts (Top 5)
Nothing clears the bar this week. Notes on the three biggest clusters:

1. **Mass Save "program" queries (about 86 impressions across about 20 variants).** All land on the assessment post, not `/programs/mass-save/`. In 90 days, "mass save program" has 16 impressions at pos 68.6 on the assessment post and the program page appears for one query ("masssave com rebates", pos 60). I would not write a new post: the program page and four Mass Save posts already exist. Revisit only after positions recover. If they do, check whether the program page should own "mass save program" and the assessment post should own "mass save home energy assessment" (one owner per query).
2. **BC Hydro air conditioner (13 impressions this week, pos 77.6).** I checked bchydro.com results: **there is no standalone BC Hydro central air conditioner rebate.** The heat pump rebate (up to $4,000 whole home, $1,500 partial) is the cooling-related option; the spring instant discounts on window and portable air conditioners ($50 off, May 1 to Aug 21, 2026) have ended. The existing appliance post (title "BC Hydro Rebates 2026: $25 Air Fryer, Appliances, AC") is inside its ledger window and already covers AC. **No new post**; the 12-02 idea of a standalone AC post is withdrawn.
3. **Tesla Powerwall 3 (about 32 impressions, pos 56 to 91).** The page exists (`/batteries/tesla-powerwall-3/`). Positions are too deep to act on. Monitor.
4. Carried backlog (unchanged): French Quebec windows page (verify Rénoclimat first), PSE&G cluster, Con Edison AC.

## Recommended Content Optimizations (Top 3)
None this week. Every page that shows impressions is either inside its 90-day window (appliances post, Bosch post, NS cluster, NL page) or sits at pos 50+, where edits do not help. The Bosch post's expired-bonus fix shipped 12-07 as a fact correction.

## City Page Updates Needed
None. City-level queries are 2 to 6 impressions at pos 40 to 100 (Newton MA pos 57, Calgary pos 70, Paradise NL pos 61, Penticton pos 49), and all pages exist.

## Internal Linking
Skipped (not due). Today is not the first Monday of the month, and the latest report (`internal-links-2026-12-02.md`) is 15 days old. The earlier link-block pass (126 pages) shipped on 12-07.

## Notes
- Data from: 2026-12-05 to 2026-12-11 (7-day) and daily totals 2026-11-01 to 2026-12-11; 90-day Mass Save and Powerwall check from 2026-09-12 to 2026-12-11.
- Next review: Monday 2026-12-21 (or after 12-19 for the BC prune check). If daily impressions are still under 150, spend it on the Search Console checks above, not on content.
- **Ledger caveat:** the checkout at `/Users/sammenard/Downloads/Powerrebate` is on branch `claude/linkedin-posts` and its `reports/LEDGER.md` is stale. The live ledger is on `origin/main`. This report was saved in the checkout's `reports/` folder to match earlier runs. The scheduled task should read the ledger from `origin/main`.
- No site files were edited in this run.

## This week's list
Page changes (max 2): **none.** Every candidate is inside its 90-day window or at pos 50+. Fact corrections stay allowed at any time, and none are pending.

New pages (max 2): **none.** The BC Hydro AC post is withdrawn (no standalone rebate exists). Mass Save and Powerwall pages already exist.

Manual: Search Console checks listed above, and compare the 11-22 drop with the on/off log and the 11-19 noindex and quiz changes.

## Addendum (2026-12-17): on/off log checked against the 11-22 drop
Source: `scripts/gsc_onoff_check.py --days 45` run fresh (read-only). The committed log `reports/gsc-daily-onoff-log.md` is stale (last updated 11-21, data through 11-19).

| Period | State | Impressions a day | Avg position |
| --- | --- | --- | --- |
| 11-02 to 11-10 | off (9 days) | 21 to 50 | 45 to 58 |
| 11-11 to 11-14 | ON (4 days) | 1,078 to 3,002 | 17 to 25 |
| 11-15 to 11-16 | off / mid (2 days) | 115 to 158 | 21 to 24 |
| 11-17 to 11-20 | ON (4 days) | 2,037 to 2,741 | 19 to 25 |
| 11-21 | mid | 950 | 24.4 |
| **11-22 to 12-16** | **off (25 days)** | **6 to 105** | **46 to 71** |

What it shows:
1. **The flipping began on 11-02, before any of the 11-19 to 11-21 changes.** The site has gone off, on, off, on, off. The longest off stretch before this one was 9 days; this one is 25 and counting.
2. **The 11-19 changes did not switch the site off.** The noindex of 32 pages deployed about 17:50 on 11-19 and the quiz move on 231 posts about 18:14. The site stayed ON on 11-19 (2,356) and 11-20 (2,276). The 32 pages had only 26 impressions in 90 days, so they could not account for a loss of about 2,000 a day.
3. **The first decline day, 11-21 (950, still position 24), came before the 11-21 commits** (all landed 22:16 to 22:33 that evening, after that Search Console day). The 11-20 evening commits (sitemap lastmod change #262 at 18:53, heating-assistance refresh #264 at 19:01) are the only deploys just before 11-21. That is a one-day link and unproven. Nothing in the log shows a sitewide removal: the average position slid from about 24 to about 62, which is a ranking change, not pages dropping out of the index.
4. **The earlier recovery followed mass noindex work.** On 11-08 and 11-09 the repo noindexed all installer listing pages, 143 city category pages and 54 BC blog variants; the site went ON on 11-11. Whether that helped cannot be shown from this data.
5. **The repo's own recovery gate is not met.** `gsc_onoff_check.py` reports "ON in last 5 reported days: 0 (Step 2 gate: 3 of 5)". Last reported day 12-16 shows only 6 impressions (likely partial or lagged).
6. **Pages that carried the ON days lost almost everything**, retitled and untouched alike: the NS status post (673 impressions in 4 ON days, about 2 per 4 days now), the Ontario thermostat post (530, about 4), the NL heating page (489, about 6). The top 14 pages were 44% of the ON window.

Bottom line: the data does not point to our 11-19 changes or to the expired-bonus fixes (12-07 onward, after the drop). It looks like the same sitewide on/off pattern that started 11-02, now in its longest off stretch. I cannot say why from Search Console data.

Still manual: the signed-out hand searches listed in `gsc_onoff_check.py` (homepowerrebate, the federal heat pump rebate title, the NS status title, the Bosch title, the NL oil rebate title) and the Search Console checks (Pages, Manual actions, Security issues, Core Web Vitals). Ask for a refresh of `reports/gsc-daily-onoff-log.md` through 12-16 if you want the committed log current.

## Addendum 2 (2026-12-19): Google update overlap and URL Inspection
- `seo update-correlate` (90-day baseline, 21-day recent): clicks -99.6% and impressions -94.9% versus the 09-16 to 11-23 baseline. Google's status dashboard lists the **November core update (11-10 to 11-24)**, the **December core update (11-24 to 12-18)**, the **December spam update (12-08 to 12-09)** and the **January 2027 core update (rolling out since 12-16)**. The tool rates attribution "not established, confidence none": the overlap is strong but not proof.
- `seo url-inspect` on four key URLs (home, NS status post, /ca/bc/heat-pump/, Bosch post): all PASS, indexed, robots allowed, fetch successful, canonical matches. Crawled between 12-07 and 12-18. No technical fault found.
- This answers the earlier "compare with a Google update calendar" action: the drop falls inside a core update period. Remaining manual checks: Manual actions and Security issues in Search Console.
- Advice stands: no sitewide changes while the January update rolls out; fact corrections only. Re-measure and run `seo update-postmortem` after it ends.

