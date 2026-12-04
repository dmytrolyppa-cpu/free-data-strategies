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
1. Pre-registration `prereg/portfolio_v1.md` (`/prereg`):
   - the ETF universe rule and the 60/40 definition (default 60% SPY, 40% AGG, rebalanced monthly);
   - each sleeve's rule with textbook parameters;
   - leverage financing cost (default 3-month T-bill plus 1.5%);
   - power, placebos, and the decision rule.
2. Fetchers: Yahoo ETF prices (daily, adjusted), FRED rates. Then `check_data`, the manifest, and a refresh timer.
3. Code, development run, then the test run once.
