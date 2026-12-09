# Internal Link Proposals — 2026-10-27

**PROPOSAL ONLY. Nothing on the site has been changed. Awaiting approval.**

Data: `seo gsc-query --project=homepowerrebate --dimensions=query,page`, 2026-07-27 to 2026-10-24 (90 days). The pull returned exactly 5,000 rows, which is the row limit, so the long tail is truncated. Link counts come from parsing 5,428 local HTML pages and counting links in the page body only. Links inside nav, header, footer, aside and form are excluded, so a page linked only from the footer counts as having 0.

## Summary

- Only 342 query-and-page rows have 5+ impressions and an average position of 20 or better. This site is too low-volume for the full "rank by position" method to produce a long list.
- A first automatic pass found 525 candidate links. I rejected nearly all of them. They were generic phrases ("heat pump rebate", "BC Hydro rebates") aimed at city pages, or cross-region links such as a California post linking to an Ontario thermostat post. Those would be over-optimized or wrong for the reader.
- **9 links are worth proposing** (table below). Every one was checked by hand against the source sentence.
- **The bigger finding is structural.** 96 blog posts and about 50 powerscore comparison pages have fewer than 4 body links pointing at them. Fixing that with a hub list does more than any single anchor.

## Proposed links

| # | Source post | Anchor text (in context) | Target | Target's query and position | Target's body inbound links |
| --- | --- | --- | --- | --- | --- |
| 1 | /blog/newfoundland-oil-heat-prices-heat-pump-rebate/ | "...pays a **Home Heating Supplement** of $400 to $1,000 to people who buy furnace or stove oil..." (second paragraph; the first mention is already a link) | /ca/nl/heating-assistance/ | "home heating supplement program", 19 impressions, position 9.4 | 9 |
| 2 | /blog/ontario-home-renovation-savings-program-explained/ | "...for a **smart thermostat**, and up to..." | /blog/ontario-smart-thermostats-100-rebate-compared/ | "smart thermostat rebate", 128 impressions, position 14.6 | 7 |
| 3 | /blog/ontario-home-renovation-savings-deadlines-2026/ | "Heat pumps, **smart thermostats** and appliances:" (bold label; confirm it is not inside a heading) | /blog/ontario-smart-thermostats-100-rebate-compared/ | same as #2 | 7 |
| 4 | /blog/free-heat-pump-bc-income-qualified-kelowna/ | "...run by **BC Hydro and FortisBC**. An energy evaluator visits..." | /blog/fortisbc-vs-bc-hydro-rebates/ | "fortis rebate bc", 11 impressions, position 48 (56 impressions across all queries) | 3 |
| 5 | /blog/window-doors-replacement-rebates-bc-guide-maple-ridge/ | "...from **BC Hydro or FortisBC**. The City of Vancouver is excluded." | /blog/fortisbc-vs-bc-hydro-rebates/ | same as #4 | 3 |
| 6 | /blog/bc-approved-home-battery-rebate/ | "...within 14 days of the in-service date" sentence containing **Peak Saver enrollment** | /blog/bc-hydro-peak-saver-battery-rebate-5000-vs-1500/ | "is the bc hydro peak saver battery rebate worth it", 3 impressions, position 47 | 3 |
| 7 | /blog/solar-heat-pump-water-heater-stacking-real-numbers/ | "...(or **$5,000 if enrolled in Peak Saver**)" | /blog/bc-hydro-peak-saver-battery-rebate-5000-vs-1500/ | same as #6 | 3 |
| 8 | /blog/energy-saving-ideas-bc-home-burnaby/ | "They come pre-enrolled in **Peak Saver**, which pays a $50 reward each winter" | /blog/bc-hydro-peak-saver-explained/ | "is the bc hydro peak saver battery rebate worth it", 20 impressions, position 13 | 32 |
| 9 | /blog/heat-pump-or-solar-california/ | "**LADWP heat pump water heater** pays up to $2,500." | /blog/ladwp-rebate-stacking-california/ | "ladwp multi-zone rebate", 1 impression, position 19 | 3 |

Notes on the table:
- #1 is the strongest. The target ranks on page one for the anchor topic and has only 9 body links.
- #2 and #3 are the only Ontario-specific mentions of the topic. Posts from other regions were rejected for #2 and #3.
- #4 to #9 are mostly about raising a thin link count, not about ranking gains. Their current rankings are far from page one. #8 is the lowest priority because the target already has 32 body links.
- #6 and #7 anchors are long. Shorten them to "Peak Saver enrollment" and "Peak Saver" if you prefer.
- Before applying, open each source and confirm the quoted sentence is still there and the phrase is not inside a heading, FAQ block or existing link. I checked the text outside links, but did not read every post in full.
- Posts #2 and #3 get one link each, and the other targets get at most one link per source, so the 3–5 per post limit is respected.

## Rejected on purpose

| Auto-match | Why rejected |
| --- | --- |
| "heat pump rebate" in about 120 blog posts, pointing to /ca/on/brampton/heat-pump/, /ca/on/richmond-hill/heat-pump/ and /blog/heat-pump-rebate-guide-richmond-2026/ | The anchor is generic and the targets are city-specific. Mass-linking it is the over-optimization and doorway pattern we agreed to avoid. |
| "BC Hydro rebates" to /blog/bc-hydro-product-rebates-appliances/ and /programs/bc-hydro-rebates/ | Generic phrase, wrong topic (the target is about appliances), and the programs page already has 168 body links. |
| "smart thermostat rebate" from California, NY and BC posts to the Ontario thermostat post | Wrong region for the reader. |
| "water heater rebate" in MA, AB and CA buying guides to /us/pa/philadelphia/water-heater/ | Wrong region. |
| "ontario heat pump rebate 2026" to /calculator/on/ | Target already has 221 body links. |

## Pages needing inbound links

Counts are body links only (footer and nav excluded).

**With search impressions in the last 90 days**

| Page | Body inbound | 90-day impressions | Top query |
| --- | --- | --- | --- |
| /us/ca/los-angeles/ | 1 | 67 | ladwp solar rebate contractor (pos 55) |
| /us/ny/con-edison/ | 3 | 55 | con edison hvac rebates (pos 84) |
| /blog/fortisbc-vs-bc-hydro-rebates/ | 3 | 56 | fortis rebate bc (pos 48) |
| /blog/vermont-virtual-power-plant-battery-rebates/ | 1 | 51 | home battery systems vermont (pos 78) |
| /ca/qc/heat-pump/fr/ | 2 | 23 | hydro quebec logivert (pos 78) |
| /us/ma/cape-cod/ | 3 | 17 | mass save rebates cape cod (pos 17) |
| /programs/orange-and-rockland-rebates/ | 2 | 16 | orange and rockland rebates (pos 29) |
| /questions/peak-saver-program-bc-how-it-works/ | 3 | 14 | is the bc hydro peak saver battery rebate worth it (pos 69) |

For the Los Angeles, Vermont and Con Edison pages, no natural anchor phrase turned up in other posts. They need a link added in a related-reading block rather than inline text.

**Structural gaps (no search data needed)**

- **/powerscore/compare/**: 53 comparison pages have fewer than 4 body links, and 43 have none. The /powerscore/ hub contains only one `compare/` link in its HTML. Add a server-rendered "compare this city" list to each city's leaderboard row or page so each comparison page gets real inbound links. This follows the no-orphan-pages rule.
- **Blog posts**: 96 posts have fewer than 4 body links. The largest group is the per-city series (`free-heat-pump-bc-income-qualified-*`, `window-doors-replacement-rebates-bc-guide-*`, `energy-saving-ideas-bc-home-*`). A "same guide in other cities" list on each, linking to its siblings, would fix most of them in one template change.
- **Other sections with many pages under 4 body links**: /installers/ (667), /energy-auditors/ (197), /stacking-calculator/ (153), /energy-advisors/ (94), /rebate-sheet/ (44), /questions/ (25), /calculator/ (23, 23 with none). I did not review these; some may be linked only from hub footers.
- Ignore `/scripts/`, `/og-image`, and template files in the zero-link counts. They are not live pages.

## If approved

1. Apply as a single git commit with `git diff` as the changelog. Revert with `git revert`.
2. Before pushing, run the pre-push file-size check against HEAD and re-validate JSON-LD on every touched file.
3. Leave these pages alone for 3–4 weeks before the next link run so changes can be attributed.

## Notes

- This was a manual run on 2026-10-27. The task's monthly rule would next fire on the first Monday of the month once this report is 4+ weeks old (2026-12-07 at the latest).
- Working files are in the session scratchpad and are not saved to the repo. The matching script is rough and the automatic phrase-matching produced mostly noise on this site. For future runs, lean on the curated approach used here: pick targets from the data, then search for natural mentions by hand.
