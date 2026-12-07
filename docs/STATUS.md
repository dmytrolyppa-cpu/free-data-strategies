# Status

As of 2026-12-07. Keep this file short: current state and next step only. Decisions go in `docs/DECISIONS.md`, results in `docs/findings/`.

## Where things stand
- **Repo set up 2026-12-04** like `steel-share-price`: rules, hooks, CI (`check_data`, `tests` required), branch protection, `lib/` with tests.
- **Data:** 34 ETFs (Yahoo split-adjusted closes, plus dividends and splits) and 10 FRED series, from launch. Total returns checked against published years: SPY 2008 -36.8%, AGG 2008 +7.9%, TLT 2022 -31.2%.
  - The nightly refresh runs on weekdays at 23:47 (`fds-refresh.timer`, lingering on). It opens a PR only when raw data changed.
- **Portfolio v1** (`prereg/portfolio_v1.md`, with an implementation Amendment):
  - Code: `lib/` (returns, pit, strategies, backtest, sleeves, stats) and `scripts/analysis/portfolio_v1.py`. 69 tests pass, including a point-in-time test shown to catch lag errors.
  - **Development run 1 (2005-2014), trial 1: the portfolio fails.**
    - Alpha -0.6% a year (t -0.51); Sharpe -0.23, vs 0.61 for 60/40 and 0.41 for the no-signal baseline.
    - Only the trend sleeve is positive: +2.2% a year, t 0.92, correlation -0.24 with 60/40.
    - Causes: the 1.5x gross cap binds every month, and 1/σ weights fill the book with short Treasuries (IEF and SHY take 0.56 of the gross), so the book runs at 4.5% volatility instead of 12%. Turnover of 9.8x a year costs 1.0% a year. Momentum crashed in 2009.
    - Details: `docs/findings/portfolio_v1_development.md`.
  - v1 stops here: its test (2015-01 to 2026-10) was not run.
- **Background:** `steel-share-price` found no reliable edge in steel stocks. Its forward ledger (HRC lead, HAR-X) continues there; its first forecasts are due by 2026-12-31.

## Portfolio v2 (decided 2026-12-07)
- v1 stops at development; its test was not run. Decisions: `docs/DECISIONS.md` (2026-12-07).
- v2 = one slow trend book: sign of the 12-month excess return, equal risk across six asset classes, no SHY or AGG, 8% volatility with the 1.5x cap, no-trade band 0.25% of NAV.
- Pre-registration: `prereg/portfolio_v2.md` (test 2015-01 to 2026-11, run once), with an implementation Amendment.
- **Development run (2005-2014), 2026-12-07: "consistent but unproven".**
  - Alpha +2.5% a year (t 1.15, p 0.12); Sharpe 0.35, vs 0.61 for 60/40 and 0.40 for the no-signal baseline; max drawdown -8.7%.
  - Turnover 5.0x a year (v1: 9.8x); realised volatility 6.2%; the cap binds in 71% of months.
  - Placebos passed (98% and 100%). Deflated Sharpe ratio 0.49 over 25 trials.
  - The alpha comes from 2008; without 2008 it is 0.0%. These numbers flatter v2 (designed after v1's development run).
  - Details: `docs/findings/portfolio_v2_development.md`.

## Next steps
1. The test, once: `python3 scripts/analysis/portfolio_v2.py --test`, only after the user says go. No further development run is planned (no bug found).
2. Then `docs/findings/portfolio_v2.md`, the used holdout recorded in `CLAUDE.md` and `docs/RESEARCH_PROTOCOL.md`, and the decision rule's follow-up (paper trading or stop).
3. Steel forward ledger: the 2027-01 forecasts are due by 2026-12-31 (in `steel-share-price`).
