# Pre-registration: portfolio v2, a slow trend book on US-listed ETFs against 60/40

Committed on 2026-12-07, before any v2 code was written and before any v2 result was computed. The test period (2015-01 to 2026-11) has not been run by v1 or v2. Changes after the commit go in "Amendments" at the end.

Decisions taken with the user on 2026-12-07 (trend only, 12-month sign, six asset classes at equal risk, 8% volatility with the 1.5x cap) are recorded in `docs/DECISIONS.md`.

**What we saw before writing this.** v2 was designed after portfolio v1's development run (trial 1, `docs/findings/portfolio_v1_development.md`). Everything in v1's development summary was seen, including:
- the trend sleeve alone: +2.2% a year alpha, t 0.92, correlation -0.24 with 60/40;
- momentum: -3.2% a year; carry: -1.7% a year;
- the exploratory "trend 12 months only" portfolio (all three sleeves, with trend on 12 months only): -0.7% a year alpha, turnover 7.2x a year, gross cap binding every month.

So v2's development numbers will flatter it. Only the test period can judge it. v1's 14 variants count in v2's multiple-testing figures.

## 1. Question and decision
- **Question:** does a slow time-series trend book on liquid US-listed ETFs, with equal risk per asset class, earn a positive alpha against a 60/40 portfolio after costs, without a deeper drawdown?
- **Decision it drives:** whether to paper-trade it, and later whether to put real money in it, at up to 1.5x gross exposure.
- **Mechanism and evidence:**
  - Time-series momentum in futures over more than 100 years (Hurst, Ooi and Pedersen 2017; Moskowitz, Ooi and Pedersen 2012). Trend tends to earn money in long equity sell-offs, which is why it could improve a 60/40 holder's results even with a modest return of its own.
  - The 12-month horizon is the most studied and the most robust single lookback in that literature.
  - Development (v1): trend was the only sleeve with a positive alpha.
- **Why v1 failed, and what v2 changes:**
  - *The gross cap filled up with short Treasuries.* v1 weighted by 1/σ per ETF, so SHY and IEF took 0.56 of the 1.5 gross. Realised volatility was 4.5% instead of 12%. v2: SHY and AGG leave the trading universe, risk is split equally across six asset classes, and the volatility target (8%) fits the 1.5x cap.
  - *High turnover* (9.8x a year; the trend sleeve alone 13.7x, with 59% of its signals changing each month). v2: one 12-month signal, σ over 126 days instead of 63, and a no-trade band.
  - *Weak momentum and carry.* v2 drops them from the primary test. They are **not run on the test period at all**, so they stay untouched for a possible later design.

## 2. Data
- **Universe:** the 34 ETFs of v1 (`configs/universe.yaml`), already stored. 32 are traded; SHY and AGG are not. AGG stays in the benchmark.
- **Six asset classes (fixed):**

  | Class | ETFs |
  |---|---|
  | US equity | SPY, IWM, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY |
  | International equity | EFA, EEM, EWJ, VGK |
  | Treasuries and inflation-linked | IEF, TLT, TIP |
  | Credit | LQD, HYG, EMB |
  | Real assets | GLD, SLV, DBC, VNQ |
  | Currencies | FXE, FXY, FXB, FXA, FXC, FXF, UUP |

- **Eligibility:** an ETF is eligible at a signal date once its first close is at least 13 calendar months earlier. A class takes part once at least one of its ETFs is eligible. C_t is the number of classes taking part at signal date t.
- **Prices and returns:** as in v1 Amendment 1. Total return = (close_t + dividend_t) / close_{t-1} − 1, from Yahoo's split-adjusted close and the dividends file. Trading calendar: SPY's dates. A missing bar keeps the last close.
- **T-bill:** as in v1 Amendment 2 (DGS3MO known before the day / 100 / 252).
- **Periods:**
  - Development: 2005-01 to 2014-12 (120 months). All data after 2014-12-31 is cut before anything is computed.
  - **Test: 2015-01 to 2026-11 (143 months), run once behind `--test`, only when the user says go.** All data after 2026-11-30 is cut.
  - Forward: from 2026-12, through the forward ledger and paper trading.
- **Known biases:**
  - Survivorship: the list was chosen in 2026 among ETFs that still exist. The bias is small for core asset-class ETFs from large issuers. Disclosed, as in v1.
  - Design after development: see "What we saw before writing this" above.
  - The test months have been lived through. Everyone knows that 2022 was a strong year for trend. The result without 2022 is reported next to the main result.

## 3. Primary specification (one, fixed)
- **Timing:** as in v1. Signals at the close of the last trading day of month t. Trades at the close of the first trading day of month t+1. Positions drift daily between rebalances.
- **Signal:** for each eligible ETF,
  - e_12 = total return from the close of month t−12 to the close of month t, minus the compounded T-bill over the same days;
  - s_i = sign(e_12): +1, −1, or 0 if e_12 is exactly 0.
- **Volatility:** σ_i = annualised standard deviation of the ETF's daily returns over the past 126 trading days. Covariances for portfolio scaling use the past 252 trading days, pairwise where history is shorter.
- **Raw weights** (equal stand-alone risk per class, then equal stand-alone risk per ETF inside its class):
  - w_i = s_i / (σ_i × n_c × C_t), where n_c is the number of eligible ETFs in the ETF's class c.
  - Risk here means stand-alone volatility, without correlations, so offsetting positions inside a class cannot pile up notional.
- **Scaling:**
  - The raw book is scaled to **8% annual volatility**, estimated ahead from the 252-day covariance.
  - Gross cap: the sum of absolute weights is at most 1.5 × NAV. If the cap binds, all weights shrink in proportion, so the mix does not change.
- **No-trade band:** at each rebalance, an ETF is traded only if |target weight − drifted weight| ≥ 0.25% of NAV. Otherwise it keeps its drifted weight. The band is applied after scaling and the cap. A position whose target is 0 (no longer eligible, or e_12 = 0) is always closed.
- **Costs and financing,** as in v1 and its Amendment 6:
  - Trading: 10 bps per side on |w_new − w_drifted| (0 and 25 bps reported).
  - Cash = 1 − Σ longs earns the T-bill. Negative cash pays the T-bill + 1.5% a year.
  - Shorts pay a 1% a year borrow fee. Short proceeds earn nothing.
- **Benchmark:** 60% SPY and 40% AGG total return, rebalanced monthly, 10 bps per side, unlevered. Same engine as the portfolio.
- **Metric and statistical test,** as in v1 and its Amendment 7:
  - Monthly regression of the portfolio's net excess return (over the T-bill) on the benchmark's excess return.
  - The test is on the intercept α: OLS with Newey-West standard errors (Bartlett, 3 lags), one-sided p for α > 0 from the normal distribution.
  - Sharpe = mean / sd of monthly excess returns × √12. Maximum drawdown on month-end NAV, with the start counting as a peak.
  - Each period's simulation starts with an empty book, at the trade that follows the signal at the end of the month before the period.
- **Baselines the portfolio must beat:**
  - the 60/40 benchmark;
  - the **no-signal baseline**: the same book with every s_i = +1 (long only, equal risk per class), with the same 8% target, 1.5x cap, band and costs. This is diversification without skill.

## 4. Power
- The alpha t-statistic is about IR × √(years), where IR (information ratio) = annual alpha / annual residual volatility.
- **Test period:** 143 months = 11.92 years, √ = 3.45.
  - Smallest detectable IR: 1.645 / 3.45 = **0.48** at one-sided p 0.05; 2.0 / 3.45 = 0.58 at t 2.0.
- **Development:** 10 years, smallest detectable IR 1.645 / √10 = 0.52.
- **Realistic effect:**
  - Diversified trend after its publication: IR about 0.2-0.5 against cash, a little higher against 60/40 because its beta is negative (v1 development: beta −0.17).
  - On ETFs under a 1.5x cap, bonds and currencies cannot be levered as in futures, so the lower half of that range is more likely.
- **Reading:**
  - The test detects only the top of the realistic range. The chance of "supported" is roughly 20-40%.
  - A single trend book is a narrower bet than v1's three sleeves on paper. v1's combination, however, did worse than trend alone in development.

## 5. Decision rule
- **"Supported" if all three hold in the test period:**
  - α > 0 with one-sided p < 0.05;
  - the portfolio's maximum drawdown is no deeper than the 60/40's;
  - the portfolio's Sharpe ratio is above the no-signal baseline's.
- **"Consistent but unproven"** if α > 0 but at least one condition fails.
- **"Not supported"** if α ≤ 0.
- **What we do:**
  - Supported: paper trading for at least 12 months, with signals and positions committed before each month; then a decision on real money.
  - Consistent but unproven: paper trading and the forward ledger. Any new sleeve only through a new pre-registration, tested on forward months.
  - Not supported: stop the ETF trend design and report it. The 2015-2026 period is then used up for trend designs.
  - In every case: `docs/findings/portfolio_v2.md`, and the used holdout recorded in `CLAUDE.md` and `docs/RESEARCH_PROTOCOL.md`.

## 6. Secondary analyses
- **Reported, not decided on:**
  - Costs at 0 and 25 bps. Turnover a year, cost a year, average and maximum gross exposure, the share of months the cap binds, realised volatility.
  - Unlevered version (gross cap 1.0).
  - Long-only version: every short becomes cash, after scaling and the cap, with no rescaling.
  - Overlay: the 60/40's net return + 0.5 × the portfolio's excess return.
  - The contribution of each asset class to the return.
  - The worst 12-month return.
- **Exploratory robustness, reported but never chosen from** (each counts as a variant):
  1. Signal (sign(e_1) + sign(e_3) + sign(e_12)) / 3, v1's blend, in the v2 book;
  2. no no-trade band;
  3. seven classes, with the US sectors as their own class;
  4. a 10% volatility target.
- **Not run:** v1's momentum and carry sleeves, in development or in the test.

## 7. Falsification and robustness
- **Placebo 1 (shuffled signals):** the monthly signal vector is permuted across the period's signal months, 200 times, with the same permutation for all ETFs. Signals of ETFs not eligible in the target month are dropped. The real α should exceed the 95th percentile of the placebo α's.
- **Placebo 2 (no-signal baseline):** part of the decision rule.
- **Placebo 3 (signal one month late):** the alpha should weaken. The decay is reported.
- **Placebo 4 (random signals with the same turnover):** each ETF keeps last month's random ±1 or redraws it, with a redraw probability set so the expected monthly change rate equals the real signal's. The real α should exceed the 95th percentile.
- Placebos 1 and 4: 200 draws each, seed 20261207, one random-number stream (Placebo 1, then Placebo 4). They are reported for development and the test, and are not part of the decision rule (as in v1).
- **Subperiods:**
  - development: 2005-2007, 2008-2009, 2010-2014, and without 2008;
  - test: 2015-2019, 2020-2021, 2022-2026, and **without 2022**.

## 8. Multiple testing
- **Family 1 (primary):** the portfolio's α. One test.
- **Trial count:** every run is logged with `lib.trials.log_trial` under the track `portfolio_v2`. v1's development run (track `portfolio_v1`, 14 variants) counts, together with every v2 run and its variants.
- **Deflated Sharpe ratio:** the number of trials is the sum of `n_variants` over all logged runs of the tracks `portfolio_v1` and `portfolio_v2`. The variance of Sharpe ratios is taken across the run's variants, as in v1 Amendment 9.
- **Hansen's SPA test** across the run's variants against the 60/40 (losses = minus monthly excess returns, block length 6, 1,000 bootstrap replications). Reported with the test.
- **Development runs allowed:** at most 3 logged runs that change anything, for bug fixes only. The parameters above are fixed.

## Amendments

### 2026-12-07: implementation details, before the first development run
This was committed after the code (`lib/trend_v2.py`, `configs/portfolio_v2.yaml`, `scripts/analysis/portfolio_v2.py`, and two optional arguments added to `lib/backtest.simulate`) and before any v2 run on real prices. None of these details changes a rule above. They fix the choices the text left open. The code was checked on synthetic random-walk data only.
1. **Shared with v1:**
   - total returns, trading calendar (SPY's dates) and T-bill: v1 Amendments 1-2;
   - eligibility: v1 Amendment 3;
   - signal and trade dates, the start of each simulation, monthly results, Sharpe and drawdown: v1 Amendment 7;
   - costs, cash, borrowing and short fees: v1 Amendment 6.

   The development run cuts all data after 2014-12-31 before computing anything. The test run cuts all data after 2026-11-30.
2. **Covariance:** pairwise over the past 252 trading days, with at least 126 common days per pair.
3. **Class counts:**
   - n_c counts the ETFs of class c that are traded, eligible, have a signal (a signal of 0 counts) and have σ > 0.
   - C_t counts the classes with at least one such ETF.
4. **No-trade band:** applied in the simulation on each trade date, against the drifted weights.
   - A non-zero target within 0.25% of NAV of the drifted weight keeps the drifted weight, even if the target has the other sign.
   - A zero target always closes the position.
   - Because kept weights drift, gross exposure can sit slightly above 1.5 between rebalances. The reported maximum gross shows by how much.
   - The band applies to the primary book, the no-signal baseline and every variant except "no no-trade band". It does not apply to the 60/40.
   - Costs are 10 bps × Σ|w_traded − w_drifted|, as in v1.
5. **Long-only version:** shorts are set to 0 after scaling and the cap, before the band, with no rescaling.
6. **Return contribution by class:** the sum over the period's days of the drifted weight × the day's return, per class, per year. It is gross: before costs, financing and short fees.
7. **Placebos:**
   - Placebo 1 permutes whole signal rows over the period's signal months.
   - Placebo 4 uses v1's procedure (`lib.sleeves.random_like`): values are drawn from the signal's pooled distribution, which is ±1, plus 0 if any e_12 is exactly 0. Each ETF keeps last month's value or redraws, with a redraw probability set so the expected monthly change rate equals the real signal's.
   - In both placebos, signals of ETFs not eligible in the target month are dropped.
8. **Exploratory variants:**
   - "Seven classes" moves XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV and XLY into a US-sector class, leaving SPY and IWM as US equity.
   - The 1/3/12 blend uses values −1, −1/3, 1/3 or 1, as in v1.
9. **Variants per run:** 11 are logged, each with its own monthly returns:
   - the portfolio and the no-signal baseline;
   - costs at 0 and 25 bps;
   - the unlevered version, the long-only version and the overlay;
   - the four exploratory variants.

   The deflated Sharpe ratio's number of trials = the sum of `n_variants` over the logged runs of `portfolio_v1` and `portfolio_v2` before this run, plus this run's 11.
10. **Run once:** `--test` refuses to run if `experiments/trials.csv` already holds a test row for `portfolio_v2`.
11. **Outputs:** `data/processed/portfolio_v2/<period>/` holds `summary.md`, `monthly.csv`, `errors.txt` and `weights.csv`. `weights.csv` has the target weights before the band.
