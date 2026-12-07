# Portfolio v2: development result (2005-01 to 2014-12)

Run once on 2026-12-07 on the laptop (trial 2 of the portfolio program in `experiments/trials.csv`, commit 5f2e839). The code and the implementation Amendment were committed before the run. Data after 2014-12-31 was not read. The test period (2015-01 to 2026-11) has not been run.

**Read with care.** v2 was designed after seeing v1's development run on these same years, so these numbers flatter it. Only the test period can judge it.

## Result
By the decision rule this would read **"consistent but unproven"**: the alpha is positive but not significant, and the Sharpe ratio is below the no-signal baseline's.

| | Annual return | Sharpe | Alpha vs 60/40 (t) | Max drawdown |
|---|---|---|---|---|
| Portfolio (8% target, 1.5x cap, 10 bps) | 3.4% | 0.35 | +2.5% a year (1.15) | -8.7% |
| 60/40 (SPY/AGG) | 6.8% | 0.61 | n/a | -32.0% |
| No-signal baseline (long only, same class risk) | 4.5% | 0.40 | -0.5% (-0.25) | -24.1% |
| v1 portfolio, for reference | 0.3% | -0.23 | -0.6% (-0.51) | -11.2% |

- One-sided p for the alpha: 0.12. The decision rule needs p < 0.05.
- Correlation with 60/40: -0.10. Beta: -0.07.
- Excess return over T-bills by year:
  - 2005: -0.4%; 2006: -0.8%; 2007: -2.0%;
  - 2008: +10.1%; 2009: -4.2%;
  - 2010: +7.1%; 2011: -1.0%; 2012: +5.1%; 2013: +6.3%; 2014: +0.4%.
- Placebos:
  - Shuffled signals: the real alpha beat 98% of 200 (needed 95%).
  - Random signals with the same 10% monthly change rate: it beat 100%.
  - The signal one month late gave -0.65% a year, so the effect depends on timing.
- Multiple testing, with v1's 14 variants and v2's 11 counted (25 in all):
  - deflated Sharpe ratio 0.49 (v1: 0.00);
  - SPA p 0.23 (v1: 0.96).

## What the fixes did
- **No more short-Treasury book.** Average gross exposure is 1.35 (v1: 1.50), and SHY and AGG are never held.
  - Realised volatility is 6.2%, below the 8% target. The cap still binds in 71% of months.
- **Turnover:** 5.0x a year (v1: 9.8x), costing 0.5% a year (v1: 1.0%).
  - The no-trade band removes little: without it, 5.2x.
  - The 1/3/12 blend in the same book trades 13.4x a year.
- **Gross P&L by class, a year:**
  - US equity +1.6%; real assets +1.4%; international equity +0.9%; Treasuries +0.7%;
  - credit 0.0%; currencies +0.1%.

## Caveats
1. **The alpha comes from 2008.**
   - 2005-2007: alpha -2.1% a year.
   - 2008-2009: +1.7%.
   - 2010-2014: +0.1%.
   - **Without 2008: 0.0%.**

   One crisis year carries the result, which is what trend often looks like, but 10 years cannot separate skill from one good year.
2. **Below the no-signal baseline's Sharpe ratio** (0.35 vs 0.40). Most of the risk-adjusted return here could come from holding the six classes at all.
3. **Exploratory and secondary variants were reported, not chosen:**
   - Long-only: alpha +2.5%, t 1.68, Sharpe 0.76.
   - Seven classes: alpha +2.9%, t 1.30.

   Switching to either now would be a design choice made on development data. That needs a new pre-registration, and it would use up more of this period's honesty.
4. **The trial row has `dirty` = 1:** the laptop's working tree had uncommitted or untracked files when the run started. The code commit (5f2e839) and the config hash (bc2cca2e9c3c, the committed `configs/portfolio_v2.yaml`) match. The dirty file was an untracked `Claude outputs/portfolio_v2.md`: a copy of `prereg/portfolio_v2.md`, byte for byte, saved by the Claude desktop app at 10:55 (the run started at 10:57). It does not affect the run. `Claude outputs/` is now in `.gitignore`.

## Data checks
- 120 months, no missing monthly values.
- SPY 2008 total return -36.8%; AGG 2008 +7.9%.
- No daily return beyond ±25%. No missing returns after each ETF's first close.
- Classes taking part: 4 in 2004-2005, 5 in 2006, 6 from 2007.
- No signal exactly 0.
- `errors.txt`: no errors.

## What this means
- The parameters are fixed, and no bug was found. So no further development run is planned; the 3 allowed are for bug fixes only.
- The next step is the test period, run once with `--test`, when the user says go.
- Power: the test can detect an information ratio of about 0.48 or more at one-sided p 0.05. This development IR is about 0.36 (t 1.15 / √10). A result like this one in the test would most likely read "consistent but unproven" again.
