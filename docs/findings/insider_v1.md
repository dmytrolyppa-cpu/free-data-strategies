# insider_v1: stopped at the coverage gate (2026-12-08)

**Result:** the pre-registered survivorship gate fails, so the study stops before any return is computed (`prereg/insider_v1.md`, section 2, Survivorship, step 2). With free prices (Yahoo), insider buying cannot be tested honestly for 2016-2026.

## What was tested
- **Question:** do open-market purchases by officers and directors (SEC Form 4, code P), as a rules-based signal, earn abnormal returns that survive realistic costs?
- **Gate:** before any return is computed, at least 85% of test-period events (2016-01 to 2026-09) must match a verified price series, and at least 70% in every calendar year. Otherwise the study stops.
- **Events counted:**
  - all section 3 rules apply: officers and directors only, at least $25,000 per issuer and filing date, filed within 30 days of the trade;
  - excluded: routine insiders, flagged 10b5-1 trades and non-common securities;
  - Form 4 price of at least $2.
- **Match rate:** the share of events whose issuer has *any* Yahoo price series (`market-data` dataset `stock_daily`). This is an upper bound: the pre-registered match also requires each Form 4 price to fall inside that day's trading range, which can only remove events.
- **Script:** `scripts/analysis/insider_v1_coverage.py`, trial `b807350` in `experiments/trials.csv`, market-data `4fa92408f9d3`. No variants compared, and no returns read or computed.

## Result

| Year | Events | Issuer has prices (upper bound) |
|---|---|---|
| 2016 | 4,045 | 59.4% |
| 2017 | 3,546 | 62.1% |
| 2018 | 4,531 | 63.8% |
| 2019 | 4,207 | 68.8% |
| 2020 | 5,521 | 71.6% |
| 2021 | 4,298 | 73.0% |
| 2022 | 4,790 | 78.8% |
| 2023 | 3,872 | 84.0% |
| 2024 | 2,793 | 87.5% |
| 2025 | 3,514 | 93.1% |
| 2026 (to Sept.) | 2,753 | 96.3% |
| **Test 2016-01 to 2026-09** | **43,870** | **74.9%** (gate: 85%) |
| Development 2006-2015 | 47,799 | 47.2% |

- **Gate: FAILED** overall (74.9% < 85%) and in 2016-2019 (59-69% < 70%).
- **Why:** Yahoo keeps almost no delisted stocks. Of the 10,291 symbols tried for 9,207 issuers, 4,323 have prices; 5,273 are unknown to Yahoo and 695 exist on Yahoo but have no bars in their window (often a symbol later reused by another company). The missing firms are the ones insider buying is most about: small, distressed and later delisted.
- **Shorter test windows do not help.** Coverage and power move in opposite directions:

  | Test window | Years | Coverage (upper bound) | Worst year | Detectable net alpha (t = 2) |
  |---|---|---|---|---|
  | 2016-01 to 2026-09 | 10.75 | 74.9% | 59% | 3.1-4.9%/yr |
  | 2020-01 to 2026-09 | 6.75 | about 82% | about 72% | 3.9-6.2%/yr |
  | 2022-01 to 2026-09 | 4.75 | about 87% | about 79% | 4.6-7.3%/yr |

  Only windows from 2022 on clear the coverage gate. They then fail the pre-registered power gate (detectable alpha at most 4.0%/yr), against a realistic net effect of 0-4%/yr.

## What this does and does not say
- It says nothing about whether insider buying predicts returns. No return was computed.
- **The test period 2016-01 to 2026-09 is still unused** for insider-trading designs. A rerun with better data can use it once, as pre-registered.
- The data work is reusable: `market-data` now holds the SEC insider transactions (2006 Q1 to 2026 Q3), Ken French factors and size deciles, XBRL shares outstanding (2009 on), and Yahoo bars for the 4,323 event stocks it has.

## Lesson
Coverage of the universe in free data should be checked at design time, before pre-registering power and before fetching history. The design estimated power from event counts and assumed the price data would be there. A one-hour check (how many of the issuers that insiders buy are still on Yahoo?) would have shown the gap before a day of data work. Added to `docs/RESEARCH_PROTOCOL.md` as rule 2a.

## If continued
Only with a price source that includes delisted US stocks from 2006, at a cost the user accepts. See `docs/next_session_insider_paid_data.md`.
