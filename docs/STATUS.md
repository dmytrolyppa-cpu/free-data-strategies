# Status

As of 2026-12-04. Keep this file short: current state and next step only. Decisions go in `docs/DECISIONS.md`, results in `docs/findings/`.

## Where things stand
- **Repo created 2026-12-04.** Setup copied from `steel-share-price`: rules, hooks, CI (`check_data`, `tests`), branch protection, `lib/` with tests. No data and no results yet.
- **Background:** `steel-share-price` found no reliable edge in predicting ten steel producers from free data. Monthly returns were close to unpredictable. One weak signal remains, the Chinese HRC lead, which is on its forward ledger. HAR is a good volatility model there.

## Program (agreed 2026-12-04)
- **Goal:** a portfolio of independent, rules-based strategies on free data that beats a 60/40 portfolio with acceptable risk. Leverage up to 1.5x; unlevered results reported too.
- **First sleeves:** trend (time-series momentum), cross-asset relative momentum, carry and term structure. They trade about 30-40 liquid US-listed ETFs with monthly signals and 10 bps per side.
- **Primary test:** the portfolio's alpha against 60/40. Development 2005-2014; test 2015-01 to 2026-10, run once; then forward months and paper trading.
- **Power:** three sleeves with information ratio (IR) 0.4 each and correlation 0.2 give a portfolio IR of about 0.59, so t ≈ 2.0 over the 12 test years. That is borderline.

## Next steps
1. Pre-registration `prereg/portfolio_v1.md`: committed 2026-12-04.
   - Long/short sleeves, 12% volatility, gross exposure capped at 1.5x.
   - 34 ETFs; 60/40 = 60% SPY and 40% AGG.
   - Test 2015-01 to 2026-10, run once.
2. Fetchers: done 2026-12-04.
   - Yahoo ETF bars and dividends/splits for all 34 ETFs from their launch, and 10 FRED series.
   - Checked: total returns rebuilt from close and dividends match published years (SPY 2008 -36.8%, AGG 2008 +7.9%, TLT 2022 -31.2%).
   - Nightly refresh at 23:47 (`fds-refresh.timer`).
3. Code: done 2026-12-04 (`lib/` returns, pit, strategies, backtest, sleeves; `scripts/analysis/portfolio_v1.py`; point-in-time test). Implementation Amendment committed before the first run.
4. **Development run (2005-2014): the portfolio fails** (alpha -0.6% a year, Sharpe -0.23 vs 60/40 0.61). Only trend is positive. The 1.5x cap binds every month, so the book runs at 4.5% volatility, mostly in short Treasuries. See `docs/findings/portfolio_v1_development.md`.
5. **Decision pending (user):** run the registered test once anyway, or write a v2 pre-registration that fixes the design. The test period is untouched.
