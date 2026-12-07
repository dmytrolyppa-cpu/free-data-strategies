# Status

As of 2026-12-07. Keep this file short: current state and next step only. Decisions go in `docs/DECISIONS.md`, results in `docs/findings/`.

## Where things stand
- **Repo set up 2026-12-04** like `steel-share-price`: rules, hooks, CI (`check_data`, `tests` required), branch protection, `lib/` with tests.
- **Data:** 34 ETFs (Yahoo split-adjusted closes, plus dividends and splits) and 10 FRED series, from launch. Total returns checked against published years: SPY 2008 -36.8%, AGG 2008 +7.9%, TLT 2022 -31.2%.
  - **Frozen since 2026-12-07** (data retrieved up to 2026-12-05): it is the evidence behind portfolio v1 and v2. The fetchers and the nightly refresh moved to the shared repository `market-data` (GitHub Actions); the laptop timer is retired.
- **Portfolio v1** (`prereg/portfolio_v1.md`, with an implementation Amendment):
  - Code: `lib/` (returns, pit, strategies, backtest, sleeves, stats) and `scripts/analysis/portfolio_v1.py`. 69 tests pass, including a point-in-time test shown to catch lag errors.
  - **Development run 1 (2005-2014), trial 1: the portfolio fails.**
    - Alpha -0.6% a year (t -0.51); Sharpe -0.23, vs 0.61 for 60/40 and 0.41 for the no-signal baseline.
    - Only the trend sleeve is positive: +2.2% a year, t 0.92, correlation -0.24 with 60/40.
    - Causes: the 1.5x gross cap binds every month, and 1/σ weights fill the book with short Treasuries (IEF and SHY take 0.56 of the gross), so the book runs at 4.5% volatility instead of 12%. Turnover of 9.8x a year costs 1.0% a year. Momentum crashed in 2009.
    - Details: `docs/findings/portfolio_v1_development.md`.
  - v1 stops here: its test (2015-01 to 2026-10) was not run.
- **Background:** `steel-share-price` found no reliable edge in steel stocks. Its study is closed; no forward ledger (decision 2026-12-07).

## Portfolio v2 (decided 2026-12-07)
- v1 stops at development; its test was not run. Decisions: `docs/DECISIONS.md` (2026-12-07).
- v2 = one slow trend book: sign of the 12-month excess return, equal risk across six asset classes, no SHY or AGG, 8% volatility with the 1.5x cap, no-trade band 0.25% of NAV.
- Pre-registration: `prereg/portfolio_v2.md` (test 2015-01 to 2026-11, run once), with an implementation Amendment.
- Development (2005-2014): "consistent but unproven" (alpha +2.5% a year, t 1.15; zero without 2008). `docs/findings/portfolio_v2_development.md`.
- **Test (2015-01 to 2026-11), run once 2026-12-07: not supported.**
  - Alpha -1.4% a year (t -0.75); Sharpe -0.34, vs 0.68 for 60/40 and 0.12 for the no-signal baseline; max drawdown -16.4% vs -20.0%.
  - Hedged 2022 (+5.8% vs -17.6% for 60/40), but without 2022 the alpha is -3.3% a year. Lost 7.5% in 2020.
  - The ETF trend design stops; no paper trading. 2015-2026 is used for trend designs. `docs/findings/portfolio_v2.md`.
- **Conclusion of both programs:** `docs/findings/conclusion_2026-12.md`. No edge survived an honest test so far.

## insider_v1: insider purchases from SEC Form 4 (designed 2026-12-07)
- **Pre-registration:** `prereg/insider_v1.md`. Officer and director open-market purchases of at least $25k, routine insiders and 10b5-1 trades excluded. Held 126 trading days. Costs 25-75 bps per side by liquidity.
- **Periods:** development 2006-2015. Test 2016-01 to 2026-09, run once.
- **Power:** borderline. The smallest detectable net alpha in the test is 3.0-4.9% a year, against a realistic 0-4%.
- **Gates before any return:** price coverage of at least 85% (survivorship), and a detectable alpha of at most 4% a year.
- No data fetched and no code written yet.

## Next steps
1. `market-data` PRs, one per dataset: `sec_insider_tx`, `ff_factors`, `sec_shares_out`, `stock_daily` and `stock_events`, `sec_issuer_events`. Measure storage on two quarters first.
2. Coverage gate and power gate, then the development run.
