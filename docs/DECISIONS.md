# Decisions

Dated log of the decisions that shaped the research, newest first. One line each; the reasoning is in the findings or the PR. Add a line whenever the user decides something that changes a design, a rule or the data.

## 2026-12-08: insider_v1 stopped at the coverage gate
- The pre-registered survivorship gate fails with free prices: at most 74.9% of the 43,870 test events have a Yahoo price series (gate 85%); 2016-2019 are at 59-69% (gate 70% every year). No return was computed; the 2016-01 to 2026-09 test period stays unused. `docs/findings/insider_v1.md`.
- A shorter test window was considered (2020-2026) and rejected: about 82% coverage, still below the gate, and a detectable alpha of 3.9-6.2%/yr fails the power gate.
- The study stops. A rerun only with paid price data that includes delisted stocks; prompt for that session: `docs/next_session_insider_paid_data.md`.
- New protocol rule 2a: check coverage of the universe in the data before power and before fetching.

## 2026-12-07: insider_v1 design (SEC Form 4 insider purchases)
- New track `insider_v1` in this repository, not a new repo: same protocol, trial log and CI. The scope widens from ETF sleeves to event-driven single-stock signals from free data.
- Primary signal: open-market purchases (code P) by officers or directors, at least $25,000 per issuer and filing date. Excluded: routine insiders (Cohen-Malloy-Pomorski, from 2009) and flagged 10b5-1 trades (from 2023). Clusters, large-vs-holdings and CEO/CFO-only are secondaries.
- Holding period 126 trading days. Entry at the close of the first trading day after the filing date, which is always after EDGAR acceptance.
- Periods: development 2006-2015; test 2016-01 to 2026-09 (10.75 years), run once on the user's go.
- Default rules, stated not asked:
  - price ≥ $2 and 60-day median dollar volume ≥ $1M;
  - costs 25/50/75 bps per side by dollar-volume bucket;
  - Carhart alpha on the monthly calendar-time portfolio;
  - a coverage gate and a power gate before any return is computed;
  - event-stock prices only, with French size deciles as the survivor-free benchmark.
- Data work goes into `market-data` as new datasets after the pre-registration is merged (`prereg/insider_v1.md`).

## 2026-12-07: data moved to market-data
- Live data, fetchers and the nightly refresh moved to the shared repository `market-data` (GitHub Actions); this repo's raw files were imported there byte for byte (`market-data/validate/imports.yaml`).
- `data/raw/` here is frozen as the evidence behind portfolio v1 and v2 (last retrieval 2026-12-05). The fetchers, `refresh_daily.sh` and the `fds-refresh` timer are retired.
- No forward ledger for the steel study (user); the 2027-01 forecasts are not made.

## 2026-12-07: portfolio v2 test and conclusion
- The user said go; the v2 test (2015-01 to 2026-11) was run once: not supported (alpha -1.4% a year, t -0.75). The ETF trend design stops; no paper trading. 2015-2026 is used for trend designs.
- Program conclusion written (`docs/findings/conclusion_2026-12.md`). Next research line: insider buying from SEC Form 4, in a separate session with its own design and pre-registration.

## 2026-12-07: portfolio v2
- Portfolio v1 stops at development. Its test was not run, so 2015-2026 stays untouched for v2 (`prereg/portfolio_v2.md`).
- v2 primary test: trend only. Momentum and carry are not run in v2, in development or in the test.
- v2 trend signal: the sign of the 12-month excess return over T-bills.
- v2 weights: equal stand-alone risk across six asset classes (US equity with the sectors, international equity, Treasuries, credit, real assets, currencies), then equal risk per ETF inside each class. SHY and AGG are not traded; AGG stays in the benchmark.
- v2 sizing: 8% volatility target with the 1.5x gross cap (proportional shrink). σ over 126 days; no-trade band of 0.25% of NAV per ETF.
- v2 test period: 2015-01 to 2026-11, run once, only when the user says go.

## 2026-12-04: program start
- Portfolio v1 development run 1 failed (alpha -0.6% a year). The test period was not run; the user will choose between running the v1 test and a v2 pre-registration (pending).
- Raw ETF prices: Yahoo daily bars with split-adjusted close (not Yahoo's dividend-adjusted adj_close, which restates the whole history at every dividend), plus a file of dividends and splits; total returns are built from both. One file per ticker (`data/raw/prices/etf_daily/<TICKER>.csv`). A split triggers a full re-fetch of that ticker.
- Daily refresh by a systemd user timer on weekdays at 23:47, ten minutes after the steel refresh.
- Portfolio v1 (`prereg/portfolio_v1.md`): the sleeves may short ETFs, as in the literature (1% a year borrow fee, no interest on short proceeds); a long-only version is reported as a check.
- Portfolio v1: target volatility 12% a year; gross exposure capped at 1.5x NAV.
- Portfolio v1 data: euro rate from Germany's OECD 3-month rate; UK 3-month rate with the overnight rate where it is missing (the OECD euro-area and UK 3-month series stop at 2026-01).
- Goal (user): find out whether free data, a laptop and AI can produce a good enough trading strategy. Task: a portfolio of independent, rules-based strategies that together beat the market with acceptable risk, using free data only. Reason: `steel-share-price` (Stages 0-3, Track A) found no reliable edge in predicting single steel stocks.
- Benchmark: a 60/40 portfolio; the exact ETFs are fixed in the pre-registration.
- Leverage: up to 1.5x at portfolio level; unlevered results reported too.
- First sleeves: trend (time-series momentum), cross-asset relative momentum, carry and term structure. The commodity-to-equity lead is not in the first set.
- Repo: `free-data-strategies`, public (branch rules on the free plan), set up like `steel-share-price`.
- Raw data is append-only, enforced by `check_data.py` in CI: a raw file on a branch must start with the exact bytes it has on `main`.
