# Portfolio v2: test result (2015-01 to 2026-11, run once)

Run once on 2026-12-07 on the laptop, after the user said go (trial row `test` in `experiments/trials.csv`, commit e39caf7, config hash bc2cca2e9c3c, clean working tree). Data after 2026-11-30 was cut before anything was computed. The specification is `prereg/portfolio_v2.md` and its 2026-12-07 Amendment, unchanged.

## Verdict: **not supported**
The alpha is negative, so by the decision rule the ETF trend design stops. 2015-2026 is now used up for trend designs.

| | Annual return | Sharpe | Alpha vs 60/40 (t) | Max drawdown |
|---|---|---|---|---|
| Portfolio (8% target, 1.5x cap, 10 bps) | -0.1% | -0.34 | -1.4% a year (-0.75) | -16.4% |
| 60/40 (SPY/AGG) | 8.6% | 0.68 | n/a | -20.0% |
| No-signal baseline (long only, same class risk) | 2.9% | 0.12 | -3.6% (-2.43) | -22.1% |
| Development, for reference (2005-2014) | 3.4% | 0.35 | +2.5% (1.15) | -8.7% |

- One-sided p for the alpha: 0.77.
- The three conditions:
  - alpha > 0 with p < 0.05: **no**;
  - drawdown no deeper than 60/40's: yes;
  - Sharpe above the no-signal baseline: **no**.
- Excess return over T-bills by year (portfolio / 60/40):

  | Year | Portfolio | 60/40 |
  |---|---|---|
  | 2015 | +2.2% | +1.0% |
  | 2016 | -9.6% | +7.9% |
  | 2017 | +5.5% | +13.1% |
  | 2018 | -7.8% | -4.2% |
  | 2019 | -0.3% | +19.4% |
  | 2020 | -7.5% | +14.6% |
  | 2021 | +1.5% | +15.7% |
  | 2022 | +5.8% | -17.6% |
  | 2023 | -9.5% | +11.7% |
  | 2024 | -5.4% | +9.3% |
  | 2025 | +2.2% | +8.9% |
  | 2026 (to Nov) | -1.7% | +1.3% |

## What happened
1. **The hedge worked once, and that was not enough.**
   - In 2022 the book made +5.8% while 60/40 lost 17.6%. Correlation with 60/40 over the period: -0.17.
   - The 2022-2026 alpha is still -1.1% a year. **Without 2022 it is -3.3% a year (t -2.24).**
2. **It missed the fast crash.**
   - The book was net long equities going into February 2020 (+0.22 of NAV). It had turned net short by the March and April trades, just in time for the rebound.
   - April alone cost -3.4%. The year cost -7.5%.
3. **The gross edge was too small to pay for the structure.**
   - Gross P&L summed across classes was about +0.8% a year:
     - US equity +0.1%; international equity +0.5%; credit +0.4%;
     - Treasuries 0.0%; currencies 0.0%; real assets -0.3%.
   - Costs took 0.5% a year (turnover 5.3x a year). Financing and short fees took the rest.
   - The cap bound in 78% of months; realised volatility was 6.1%.
4. **The placebos agree.**
   - Shuffled signals: the real alpha beat 88% (95% needed). Failed.
   - Random signals with the same turnover: it beat 96%, but their 95th percentile was itself -1.43% a year. The book's structure loses about that much without any signal, and the real signal added almost nothing on top.
   - The signal one month late: -2.0% a year.
5. **Multiple testing:** deflated Sharpe ratio 0.00 over 36 trials; SPA p 0.92.

## Secondary and exploratory variants (reported, never chosen)
- **Overlay (60/40 + 0.5 × portfolio):** Sharpe 0.57 vs 0.68, max drawdown -14.3% vs -20.0%. As insurance it cut the worst drawdown by about 6 points and cost about 1 point of return a year.
- **Long-only:** alpha -1.3%, Sharpe 0.19.
- **Seven classes:** alpha -1.6%.
- **1/3/12 blend:** alpha -2.6%, turnover 15x a year.
- **10% target:** alpha -1.4%.

The variants that looked better in development (long-only, seven classes) did not hold up. Not choosing them was right.

**Development vs test:** alpha went from +2.5% a year to -1.4%. A design tuned on one period and judged on a fresh one usually does this, and it is why the protocol keeps a test period untouched.

## Data checks
- 143 months, no missing monthly values.
- SPY 2008 -36.8%; AGG 2008 +7.9%.
- One daily return beyond ±25%: SLV -28.5% on 2026-01-30. This was the silver crash; SLV's reported close that day was $75.44, the same as the stored close.
- All 32 traded ETFs and 6 classes are eligible throughout. No signal exactly 0.
- `errors.txt`: no errors.

## What this means
- By the pre-registered rule: stop the ETF trend design and report it.
- No paper trading.
- The 2015-2026 period is used up for trend designs; recorded in `CLAUDE.md` and `docs/RESEARCH_PROTOCOL.md`.
- The program's overall conclusion is in `docs/findings/conclusion_2026-12.md`.
