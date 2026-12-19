# Search Console daily on/off log

Updated 2026-12-18. Source: `python3 scripts/gsc_onoff_check.py --write-log`.
ON = 1000+ impressions a day, off = under 150.

| Date | Impressions | Clicks | Avg position | State |
|---|---:|---:|---:|---|
| 2026-11-02 | 29 | 0 | 26.9 | off |
| 2026-11-03 | 40 | 1 | 55.5 | off |
| 2026-11-04 | 50 | 0 | 50.2 | off |
| 2026-11-05 | 25 | 0 | 51.2 | off |
| 2026-11-06 | 21 | 1 | 56.3 | off |
| 2026-11-07 | 29 | 1 | 44.2 | off |
| 2026-11-08 | 46 | 1 | 53.6 | off |
| 2026-11-09 | 43 | 0 | 57.7 | off |
| 2026-11-10 | 38 | 0 | 57.1 | off |
| 2026-11-11 | 1078 | 14 | 25.2 | ON |
| 2026-11-12 | 3002 | 23 | 16.9 | ON |
| 2026-11-13 | 2940 | 25 | 20.0 | ON |
| 2026-11-14 | 2025 | 11 | 21.3 | ON |
| 2026-11-15 | 115 | 0 | 23.8 | off |
| 2026-11-16 | 158 | 0 | 21.0 | mid |
| 2026-11-17 | 2037 | 13 | 18.9 | ON |
| 2026-11-18 | 2741 | 19 | 23.7 | ON |
| 2026-11-19 | 2356 | 16 | 24.6 | ON |
| 2026-11-20 | 2276 | 13 | 24.7 | ON |
| 2026-11-21 | 950 | 4 | 24.4 | mid |
| 2026-11-22 | 80 | 1 | 62.4 | off |
| 2026-11-23 | 59 | 0 | 58.4 | off |
| 2026-11-24 | 47 | 0 | 52.2 | off |
| 2026-11-25 | 70 | 0 | 62.1 | off |
| 2026-11-26 | 72 | 1 | 64.1 | off |
| 2026-11-27 | 80 | 0 | 66.5 | off |
| 2026-11-28 | 105 | 0 | 66.3 | off |
| 2026-11-29 | 96 | 0 | 69.2 | off |
| 2026-11-30 | 91 | 0 | 69.5 | off |
| 2026-12-01 | 81 | 0 | 68.8 | off |
| 2026-12-02 | 67 | 0 | 69.3 | off |
| 2026-12-03 | 70 | 0 | 65.2 | off |
| 2026-12-04 | 69 | 0 | 71.6 | off |
| 2026-12-05 | 92 | 0 | 63.5 | off |
| 2026-12-06 | 88 | 0 | 66.3 | off |
| 2026-12-07 | 54 | 0 | 68.7 | off |
| 2026-12-08 | 67 | 0 | 64.5 | off |
| 2026-12-09 | 48 | 0 | 59.9 | off |
| 2026-12-10 | 54 | 0 | 69.2 | off |
| 2026-12-11 | 50 | 0 | 70.7 | off |
| 2026-12-12 | 70 | 0 | 60.6 | off |
| 2026-12-13 | 62 | 0 | 65.4 | off |
| 2026-12-14 | 28 | 0 | 61.4 | off |
| 2026-12-15 | 25 | 0 | 52.6 | off |
| 2026-12-16 | 6 | 0 | 45.8 | off |
| 2026-12-17 | 8 | 0 | 68.9 | off |

ON in the last 5 reported days: 0. Step 2 gate: 3 of 5.

## Hand checks (signed out)

- homepowerrebate
- Federal Heat Pump Rebate: $10,000 or $2,000 from Early 2027
- NS Heating Rebate Status: Check It and See When $400 Pays
- Bosch vs Mitsubishi Heat Pump 2026: Which Wins?
- NL Oil Rebate 2026: Apply Online for $400 to $1,000

## Hand check results

Add a dated block per run; a `--write-log` refresh keeps this section.

### 2026-12-18 (signed out, built-in browser, `gl=ca`; first results page only)

Method limits: the country was set in the URL, the browser's real location is unknown; Google showed 7 to 9 results a page and ignored `num=30`, so positions past page 1 were not checked. One run each.

| Search | Our page on page 1? | Who ranks |
|---|---|---|
| homepowerrebate (unquoted) | No (8 results) | Facebook posts, Ontario installer sites, Barrie 360, subsidyfinder.ca |
| "homepowerrebate" (quoted) | Yes, two HomePowerRebate results | n/a |
| Federal Heat Pump Rebate: $10,000 or $2,000 from Early 2027 | No (7 results) | Canada.ca (2), Ontario installers, ontariorebatecheck.ca, RedFlagDeals |
| NS Heating Rebate Status: Check It and See When $400 Pays | No (8 results) | Nova Scotia government (4), EcoFlow, MLA page, Holo Alert |
| Bosch vs Mitsubishi Heat Pump 2026: Which Wins? | No (8 results) | Installer comparison, YouTube, Reddit, BC installer blogs |
| NL Oil Rebate 2026: Apply Online for $400 to $1,000 | No (9 results) | Government of NL (5), 211 NL, localbusinessnl.ca |

Also: `site:homepowerrebate.com` returns many of our pages (calculators, home battery, Quebec), so the site is indexed. The four exact-title searches do not surface us on page 1, against position 5 to 10 for similar queries in October and early November.

