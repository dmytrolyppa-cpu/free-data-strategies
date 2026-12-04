# Status

As of 2026-12-04 (end of session). Keep this file short: current state and next step only. Decisions go in `docs/DECISIONS.md`, results in `docs/findings/`.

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
  - **The test period 2015-01 to 2026-10 is untouched.**
- **Background:** `steel-share-price` found no reliable edge in steel stocks. Its forward ledger (HRC lead, HAR-X) continues there; its first forecasts are due by 2026-12-31.

## Decision pending (user), first thing next session
1. **Run the registered v1 test once anyway.** It would most likely say "not supported", and it would use up 2015-2026 as a test period for any later design.
2. **Stop v1 at development and write `prereg/portfolio_v2.md` (Claude's recommendation).** It would fix the design flaws found in development. Candidates:
   - no SHY, and no 1/σ tilt that fills the cap with short bonds (for example equal risk per asset class);
   - only the slower 12-month trend signal;
   - trend as the core sleeve;
   - a cap that fits the volatility target.

   Caveat: v2 is designed after seeing 2005-2014, so its development numbers will flatter it. The untouched test period keeps it honest. All v1 trials count in the deflated Sharpe ratio.

## Next steps after the decision
- For v2: `/new-stage` design (ask only the decisions that matter), then `/prereg`, then code changes in `lib/` with tests, then a development run with `log_trial`.
- Only after that: the test, once, with `--test`, after the user says go.
- Record the decision in `docs/DECISIONS.md`.
