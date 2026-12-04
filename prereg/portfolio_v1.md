# Pre-registration: portfolio v1, three strategy sleeves on US-listed ETFs against 60/40

Committed on 2026-12-04, before any ETF price was fetched into this repo and before any strategy was run. Checked beforehand, with nothing stored: Yahoo first trading dates of the 34 ETFs, and the date ranges of the FRED rate series. Changes after the commit go in "Amendments" at the end.

Decisions taken with the user on 2026-12-04 (long/short sleeves, 12% portfolio volatility) are recorded in `docs/DECISIONS.md`.

## 1. Question and decision
- **Question:** does an equal-risk portfolio of three rules-based sleeves (trend, cross-asset momentum, carry and term structure) on liquid US-listed ETFs earn a positive alpha against a 60/40 portfolio after costs, without a deeper drawdown?
- **Decision it drives:** whether to paper-trade the portfolio and later put real money in it, and at what leverage (up to 1.5x).
- **Mechanism and evidence:** each sleeve rests on a long published record, outside our own data.
  - **Trend:** time-series momentum in futures over more than 100 years (Hurst, Ooi and Pedersen 2017; Moskowitz, Ooi and Pedersen 2012), and it tends to earn money in equity crises.
  - **Cross-asset momentum:** Asness, Moskowitz and Pedersen 2013.
  - **Carry:** Koijen, Moskowitz, Pedersen and Vrugt 2018.
  - **Why combine them:** each sleeve has a modest information ratio (IR, risk-adjusted excess return) of about 0.2-0.5 after publication. Low correlation between them is what could make the combination worth it.
  - **Our own evidence:** in `steel-share-price` only a commodity-momentum effect survived (the HRC lead), which fits the trend and momentum mechanism.

## 2. Data
- **Universe:** 34 ETFs, fixed now. Each enters once it has 13 months of history.
  - US equity: SPY (1993), IWM (2000).
  - International equity: EFA (2001), EEM (2003), EWJ (1996), VGK (2005).
  - US sectors: XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY (all 1998).
  - Treasuries and inflation-linked: SHY, IEF, TLT (2002), TIP (2003).
  - Credit: LQD (2002), AGG (2003), HYG (2007), EMB (2007).
  - Real assets: GLD (2004), SLV (2006), DBC (2006), VNQ (2004).
  - Currencies: FXE (2005), FXY (2007), FXB, FXA, FXC, FXF (2006), UUP (2007).

  Rule behind the list: the main liquid ETF of each major asset class, region and US sector, launched by the end of 2007.
- **Prices:** Yahoo daily adjusted closes (total return: dividends and distributions reinvested). Stored append-only with `retrieved_at`. A value for day d is known at that day's close.
- **Rates (FRED):**
  - Daily: 3-month T-bill (DGS3MO) and 10-year Treasury yield (DGS10). A value for day d is used from day d+1.
  - Monthly OECD 3-month rates: US, Germany (for the euro), Japan, Australia, Canada, Switzerland (`IR3TIB01{US,DE,JP,AU,CA,CH}M156N`).
  - UK: `IR3TIB01GBM156N`, falling back to the overnight rate `IRSTCI01GBM156N` for months where it is missing (it stops at 2026-01).
  - The monthly series are used with a two-month lag: at the end of month t, the value for month t-2.
- **Periods:**
  - Development: 2005-01 to 2014-12 (120 months), with the universe growing as ETFs enter.
  - Test: 2015-01 to 2026-10 (142 months), run once behind `--test`.
  - Then forward months through the ledger and paper trading.
- **Known biases:**
  - The list was chosen in 2026 among ETFs that still exist. For core asset-class ETFs from large issuers, closures are rare, so the bias is small. Disclosed.
  - Yahoo adjusted closes can be restated. The raw file keeps every version.
  - The test months have been lived through and widely discussed. No strategy here has been run on them, which is the same situation as `steel-share-price` Track A.

## 3. Primary specification (one, fixed)
- **Signal timing:** signals at the close of the last trading day of month t; trades at the close of the first trading day of month t+1. Positions drift daily between rebalances. Daily returns are the adjusted-close returns.
- **Volatility estimate:** σ_i = annualised standard deviation of the asset's daily returns over the past 63 trading days. Covariances for scaling use the past 252 trading days, pairwise where history is shorter.
- **Sleeve 1, trend:** all eligible ETFs.
  - Excess return e_h = total return over h months minus the T-bill return over the same months.
  - Signal s_i = (sign(e_1) + sign(e_3) + sign(e_12)) / 3, one of -1, -1/3, 1/3, 1.
  - Raw weight w_i = s_i × (1 / σ_i) / N_t, where N_t is the number of eligible ETFs.
- **Sleeve 2, cross-asset relative momentum:** the 27 non-currency ETFs.
  - Score = total return over months t-11 to t-1 (skipping month t), divided by σ over the same 12 months. This makes bonds and equities comparable.
  - Long the top third and short the bottom third. Inside each leg, weights ∝ 1/σ_i, and each leg's weights sum to 1 in absolute value.
- **Sleeve 3, carry and term structure,** two parts with equal risk:
  - **(a) Duration:** IEF with position sign(DGS10 − DGS3MO), weight ∝ 1/σ.
  - **(b) Currency carry** across the six currency ETFs FXE, FXY, FXB, FXA, FXC, FXF. Carry = the currency's 3-month rate minus the US rate. Long the two highest, short the two lowest, weights ∝ 1/σ.
- **Scaling:**
  - Each sleeve is scaled to 10% annual volatility, estimated ahead from the 252-day covariance.
  - The portfolio holds the three sleeves at 1/3 each and is scaled to **12% annual volatility**.
  - Leverage cap: gross exposure (sum of absolute weights) at most 1.5 × NAV. If the cap binds, all weights shrink proportionally.
- **Costs and financing:**
  - Trading: 10 bps per side on the change in each weight at rebalance (0 and 25 bps reported).
  - Uninvested cash earns the T-bill rate.
  - Borrowing (long exposure above NAV) costs the T-bill rate plus 1.5% a year.
  - Shorts pay a 1% a year borrow fee, and short proceeds earn nothing.
- **Benchmark:** 60% SPY and 40% AGG total return, rebalanced monthly, 10 bps per side, unlevered.
- **Metric and statistical test:**
  - Monthly regression of the portfolio's net excess return (over the T-bill) on the benchmark's excess return.
  - The test is on the intercept α: Newey-West standard errors with 3 lags, one-sided p for α > 0.
- **Baselines the portfolio must beat:**
  - the 60/40 benchmark;
  - the **equal-risk no-signal portfolio**: all eligible ETFs long with weights ∝ 1/σ, scaled to the same 12% volatility and the same leverage cap. Diversification alone, no skill.

## 4. Power
- **The alpha t-statistic** is about IR × √(years).
  - Test period: 11.8 years.
  - Detectable IR: 0.48 at one-sided p 0.05 (t 1.65), and 0.58 at t 2.0.
  - Development, 10 years: 0.52 at one-sided p 0.05.
- **Expected portfolio IR:** each sleeve's realistic IR after publication and costs is 0.2-0.5.
  - Trend: about 0.3 in 2011-2019 and stronger in 2022.
  - Currency carry: weak after 2008.
  - With three sleeves at average correlation ρ = 0.2, the portfolio IR is IR_sleeve × √(3 / (1 + 2ρ)) = IR_sleeve × 1.46, so 0.3 to 0.7.
- **Reading:**
  - The test can detect only the upper half of that range. A realistic chance of "supported" is roughly 30-50%.
  - Each sleeve alone (IR 0.3, t ≈ 1.0) cannot be confirmed. The sleeves are reported but not decided on.
  - Sleeve correlations are measured in development and reported before the test.

## 5. Decision rule
- **"Supported" if all three hold in the test period:**
  - α > 0 with one-sided p < 0.05;
  - the portfolio's maximum drawdown (month-end net asset value) is no deeper than the 60/40's;
  - the portfolio's Sharpe ratio is above that of the equal-risk no-signal portfolio.
- **"Consistent but unproven"** if α > 0 but at least one condition fails.
- **"Not supported"** if α ≤ 0.
- **What we do:**
  - Supported: paper trading for at least 12 months, with forecasts and positions committed before each month; then a decision on real money.
  - Consistent but unproven: paper trading and the forward ledger; new sleeves only through a new pre-registration.
  - Not supported: stop this sleeve set and report it.
  - In every case: `docs/findings/portfolio_v1.md`.

## 6. Secondary analyses (labelled exploratory where stated)
- Each sleeve alone: α against 60/40, Sharpe ratio, correlations between the sleeves (Benjamini-Hochberg over 3).
- Unlevered version (gross cap 1.0).
- Long-only version: every short becomes cash.
- 60/40 plus the portfolio as an overlay: 60/40 + 0.5 × portfolio return.
- Costs of 0 and 25 bps; turnover; average and maximum gross exposure; the worst 12-month return; the share of months the leverage cap binds.
- Deflated Sharpe ratio, using the number of logged trials.
- Exploratory robustness, reported but never chosen from: trend on 12 months only; sleeves weighted by inverse volatility instead of equally; volatility windows of 21 and 126 days.

## 7. Falsification and robustness
- **Placebo 1 (shuffled signals):** each sleeve's monthly signal vector is permuted across months, 200 times, with the same permutation for all assets of a sleeve. The real portfolio's α must exceed the 95th percentile of the placebo α's. Development, and reported for the test.
- **Placebo 2 (no-signal baseline):** the equal-risk no-signal portfolio, as part of the decision rule.
- **Placebo 3 (signal one month late):** trend and momentum should weaken. The decay is reported.
- **Placebo 4 (random signals with the same turnover):** a long-short book flipped at random with the same monthly turnover. The real α must exceed its 95th percentile.
- **Subperiods:**
  - development: 2005-2007, 2008-2009, 2010-2014, and without 2008;
  - test: 2015-2019, 2020-2021, 2022-2026, and without 2022.

## 8. Multiple testing
- **Family 1 (primary):** the portfolio's α. One test.
- **Family 2:** the three sleeves' α. Benjamini-Hochberg q = 0.10.
- **Development variants allowed:** at most 5 logged runs that change anything, for bug fixes only. The parameters above are fixed. The exploratory robustness variants are reported, never selected. Hansen's SPA test across all logged variants is reported with the test.

## Amendments

### 2026-12-04: implementation details, before the first development run
Committed after the code (`scripts/analysis/portfolio_v1.py`, `lib/`) and before any run. None of these changes a rule above; they fix the choices the text left open.
1. **Prices:** total returns are built from Yahoo's split-adjusted close and the dividends file, (close_t + dividend_t) / close_{t-1} - 1 (DECISIONS 2026-12-04), instead of Yahoo's adjusted close. Same total return; no restatement. Trading calendar: SPY's dates. A missing bar keeps the last close (return 0 that day).
2. **T-bill:** daily return = DGS3MO known before the day (dated the previous day or earlier) / 100 / 252. It is used for cash, borrowing, excess returns and the trend sleeve's T-bill return.
3. **Eligibility:** an ETF is eligible at a signal date if its first close is at least 13 calendar months earlier.
4. **Momentum window:** the return from the close of month t-12 to the close of month t-1 (months t-11 to t-1). σ is the annualised standard deviation of the daily returns in that same window. Each leg has floor(n / 3) ETFs, with at least 3 scores.
5. **Carry:**
   - The FX part runs once at least 4 currency ETFs are eligible (2 long, 2 short). Before that, the carry sleeve is the duration part alone.
   - The US rate is `IR3TIB01USM156N`, with the same two-month lag as the foreign rates.
   - "Equal risk" means each part is scaled to 10% before averaging; the sleeve is then scaled to 10% again.
   - The duration sign uses the yields dated the day before the signal date.
6. **Accounting:**
   - Positions drift daily. On a trade date, the day's return goes to the old positions, then the book moves to the target at the close.
   - Cost = 10 bps × Σ|w_new − w_drifted|.
   - Cash = 1 − Σ longs earns the T-bill. If it is negative, it pays the T-bill + 1.5%.
   - Shorts pay 1% a year on their absolute weight.
   - The 60/40 uses the same engine (monthly rebalance, 10 bps).
7. **Monthly results:**
   - Calendar months. Excess = compounded net return minus the compounded T-bill.
   - α: OLS with Newey-West (Bartlett, 3 lags, no small-sample correction); one-sided p from the normal distribution.
   - Sharpe = mean / sd of monthly excess × √12. Maximum drawdown on month-end NAV, with the start counting as a peak.
   - Each period's simulation starts at the trade date that follows the signal at the end of the month before the period, with an empty book.
   - The development run cuts all data after 2014-12-31 before computing anything.
8. **Placebos:**
   - Placebo 1 permutes the rows of each sleeve's signal matrix over the period's signal months. Duration and FX carry share the carry permutation. Signals of ETFs not eligible in the target month are dropped.
   - Placebo 4 draws each sleeve's signal values from that sleeve's pooled distribution. Each ETF keeps last month's random value or redraws, with a redraw probability set so the expected month-to-month change rate equals the real signal's.
   - Both use 200 draws, seed 20261204, and one random-number stream: Placebo 1, then Placebo 4.
9. **Secondary and exploratory:**
   - Each sleeve alone is run at its 10% target with the 1.5 gross cap.
   - Long-only sets shorts to zero after scaling and the cap, with no rescaling.
   - The overlay is 60/40's net return plus 0.5 × the portfolio's excess return.
   - "Sleeves by inverse volatility" weights the sleeves by 1 / each sleeve's realised volatility over the past 252 days, using each sleeve-alone simulation. Weights are equal until 126 days are available.
   - The variance of Sharpe ratios for the deflated Sharpe ratio is taken across this run's variants. The number of trials is the sum of `n_variants` over the logged runs of this track plus this run's variants.
   - SPA uses losses = minus monthly excess returns against the 60/40's, a block length of 6 and 1,000 bootstrap replications.
