# Portfolio v1: development result (2005-01 to 2014-12)

Run once on 2026-12-04 (trial 1 in `experiments/trials.csv`, commit f81f498), after the code and the implementation Amendment were committed. Data after 2014-12-31 was not read. The test period (2015-01 to 2026-10) has not been run.

## Result
The pre-registered portfolio did not work in development. The decision rule would read "not supported".

| | Annual return | Sharpe | Alpha vs 60/40 (t) | Max drawdown |
|---|---|---|---|---|
| Portfolio (12% target, 1.5x cap, 10 bps) | 0.3% | -0.23 | -0.6% a year (-0.51) | -11.2% |
| 60/40 (SPY/AGG) | 6.8% | 0.61 | n/a | -32.0% |
| No-signal equal risk | 4.3% | 0.41 | -1.0% (-0.68) | -23.7% |
| Trend sleeve alone | 2.5% | 0.19 | +2.2% (0.92) | -8.2% |
| Momentum sleeve alone | -3.4% | -0.64 | -3.2% (-1.23) | -41.9% |
| Carry sleeve alone | 0.3% | -0.16 | -1.7% (-1.05) | -11.2% |

- Only the trend sleeve earned a positive alpha (2.2% a year, t 0.9; not significant). It was negatively correlated with 60/40 (-0.24) and earned money in 2008.
- Placebos: the real alpha beat 88% of shuffled-signal portfolios and 90% of random-signal portfolios with the same turnover, short of the 95% required. Signals one month late were worse (-1.25% a year).
- Multiple testing over 14 variants: deflated Sharpe ratio 0.00; SPA p 0.96.

## Why
1. **The gross cap binds every month.** Weights proportional to 1/σ put most of the book into low-volatility Treasuries: IEF and SHY average 0.56 of the 1.5 gross, and Treasuries take 0.64 overall. At 1.5x the portfolio reaches 4.5% realised volatility, not 12%. Most of its exposure sits in assets that earn little over T-bills. Published trend and carry results use futures, where leverage on bonds is cheap; ETFs under a 1.5x cap cannot copy that.
2. **Turnover is high:** 9.8x NAV a year, mostly from the trend sleeve's 1-month signal (59% of its signals change each month). Costs take 1.0% a year. At 0 bps the alpha is +0.3% a year; at 25 bps, -2.1%.
3. **Momentum crashed in 2009** (sleeve drawdown -42%). Currency carry was weak after 2008, as the pre-registration expected.

## What this means
- The parameters are fixed by the pre-registration. Development runs may only fix bugs. No bug was found: the data checks pass (SPY 2008 -36.8%, AGG 2008 +7.9%), and the point-in-time test passes and was shown to catch lag errors.
- Running the test period as registered would most likely give "not supported". A different design (for example no 1/σ tilt toward short bonds, slower trend signals, no gross cap on bonds) would need a new pre-registration. That is legitimate because the test period is still untouched, but each redesign informed by development data uses up some of the development period's honesty.
