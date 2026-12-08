# Conclusion, December 2026: free data, a laptop and AI

The question since 2026-11: can free data, a laptop and AI produce a good enough trading strategy? This note sums up both programs as of 2026-12-07: the steel study (`steel-share-price`) and the portfolio of ETF strategies (this repo).

## Answer so far: no edge that survived an honest test
| Study | Test (run once) | Verdict |
|---|---|---|
| Steel stocks, Stages 0-3: returns of ten producers from commodity, macro and earnings data | Stage 3 holdout, 2025-01 to 2026-10 | No reliable edge. The only survivor is the one-month SHFE HRC lead (+1.9% per SD, p 0.06), a risk-timing signal. |
| Steel Track A: volatility forecasts (HAR-X vs HAR) | 2024-01 to 2026-10 | Consistent but unproven: 5.8% lower QLIKE, p 0.15 (3% worse in development). |
| Portfolio v1: trend + momentum + carry on 34 ETFs | Not run: failed in development (alpha -0.6% a year) | Stopped at development. |
| Portfolio v2: one slow trend book, equal risk across six classes | 2015-01 to 2026-11 | **Not supported:** alpha -1.4% a year (t -0.75), Sharpe -0.34 vs 0.68 for 60/40. |

Trials logged in this repo: 36 variants over three runs. Deflated Sharpe ratio of v2 in the test: 0.00.

## Why, in plain terms
1. **Liquid markets price public information fast.**
   - Steel stock returns absorbed commodity and earnings news within days.
   - The ETF signals (trend, momentum, carry) are among the most studied rules in finance. What is left of them after costs is small.
2. **ETFs are the wrong tool for the published strategies.**
   - Trend and carry results come from futures, where levering bonds and currencies is cheap.
   - With ETFs and a 1.5x cap, the book ran at about 6% volatility, the cap bound in most months, and costs and financing took most of a gross edge of about 1% a year.
3. **Development results flatter.**
   - v2 went from +2.5% a year alpha in development to -1.4% in the test.
   - The variants that looked best in development (long-only, seven classes) also lost money in the test.
   - The process did its job by catching this before any money was at stake.
4. **The benchmark had an exceptional decade.** 60/40 earned a Sharpe of 0.68 over 2015-2026. Diversifiers with little equity exposure struggle to beat that on alpha. That was known before the test and is not an excuse after it.

## What did work
- **The method:**
  - pre-registration committed before results;
  - placebo tests;
  - every trial counted;
  - a test period run once.

  It turned three promising development results into honest negatives instead of false positives. Most retail backtests skip these steps.
- **A crisis hedge, at a price.** Trend made money in 2008 and 2022. As an overlay (60/40 + 0.5 × v2) it cut the test-period drawdown from -20% to -14%, at about 1 point of return a year. That is an insurance decision, not an edge, and it was not a pre-registered test.

## What is still open
- **The steel forward ledger:** not pursued (decision 2026-12-07). The steel effects stay unconfirmed.
- **Shared data:** all live data now sits in the `market-data` repository, refreshed nightly by GitHub Actions, for any future project.
- **Insider buying (next, in a separate session).** Open-market purchases by company insiders, from SEC Form 4 filings (free).
  - It is cross-sectional and event-based, so it has far more independent observations, and therefore power, than monthly asset-class signals.
  - The hard problems:
    - survivorship: free price data lacks delisted stocks;
    - trading costs in small, illiquid stocks;
    - the effect is widely known, so it may have decayed.
- **AI signals on text:** only testable on forward months, because the models have read past news. Not started.

## What not to do
- No v3 of the ETF trend design on the same history. 2015-2026 is used for trend designs, and 2005-2014 has been seen twice.
- No paper trading of v2: the decision rule says stop.
- No real money on anything in either repo.

## Postscript 2026-12-08: insider_v1
- The first event-driven track (SEC Form 4 insider purchases) was designed, pre-registered and stopped at its coverage gate before any return was computed: free price data lacks too many delisted stocks (at most 74.9% of test events covered; gate 85%). `docs/findings/insider_v1.md`.
- Its data (SEC insider transactions, French factors, XBRL shares, Yahoo bars for event stocks) stays in `market-data` for reference.
