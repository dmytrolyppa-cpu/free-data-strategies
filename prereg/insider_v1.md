# Pre-registration: insider_v1, open-market insider purchases (SEC Form 4) as a trading signal

Committed on 2026-12-07. At that time no insider data had been fetched, no price of any event stock was stored, and no code for this track existed. Changes after the commit go in "Amendments" at the end.

Decisions taken with the user on 2026-12-07 are recorded in `docs/DECISIONS.md`:
- a track in this repository;
- primary signal: broad non-routine purchases;
- holding period: 126 trading days;
- development 2006-2015, test 2016-01 to 2026-09.

**What we saw before writing this.**
- Published results only (section 1). Nothing from our own data.
- The authors' own earlier studies (steel, ETF portfolios) used other assets and share no observations with this track.

## 1. Question and decision
- **Question, in one sentence:** after an insider's open-market purchase (Form 4, transaction code P) becomes public, does a rules-based, equal-entry portfolio of those stocks earn a positive four-factor alpha after realistic, liquidity-dependent trading costs?
- **Decision the result will drive:**
  - "Supported" and the capped book passes (section 5): paper trade the capped book, which becomes the forward ledger.
  - Otherwise: stop this line. No v2 on the same history.
- **Mechanism:** insiders know more about their firm than the market does. A purchase with their own money is a costly signal; sales have many non-information motives (diversification, taxes, liquidity).
- **Evidence so far:**
  - Purchases predict abnormal returns; sales much less. Jeng, Metrick and Zeckhauser (2003): purchase portfolios earn about 37-47 bps a month after size, value and momentum adjustment. Measured from the trade date, before the 2-day filing rule.
  - Cohen, Malloy and Pomorski (2012): "routine" insiders (who trade in the same calendar month every year) carry no information. Opportunistic trades earn 82 bps a month value-weighted and about 180 bps a month equal-weighted (sample to 2007).
  - Lakonishok and Lee (2001): the effect is concentrated in small firms. Multiple insiders buying strengthens it.
- **Reasons to expect less now:**
  - Anomalies lose about half their returns after publication (McLean and Pontiff 2016).
  - Since 2002 Form 4 is due within 2 business days. Since about 2007 free websites list filings within minutes, so part of the reaction happens before we can trade.
  - Much of the remaining effect sits in stocks that are expensive to trade.

## 2. Data
All data come from the shared repository `market-data` as new datasets. Each arrives in its own PR, with a card, fetcher, checks, reader and tests, after this pre-registration is merged. Every result records `mdata.provenance()`.

| Dataset (market-data) | Source | Contents kept | When a value is known |
|---|---|---|---|
| `sec_insider_tx` | SEC Insider Transactions Data Sets, quarterly, 2006 Q1 to 2026 Q3 | Non-derivative transactions with codes P and S. Submission fields: accession, filing date, form type, issuer CIK, trading symbol, AFF10B5ONE. Reporting-owner fields: CIK, director/officer/10%-owner/other flags, officer title. Transaction fields: security title, date, code, shares, price, acquired/disposed, shares owned after, direct/indirect. One CSV per quarter. | Filing date (see Timing) |
| `stock_daily`, `stock_events` | Yahoo chart endpoint, event stocks only | Daily open, high, low, close (split-adjusted), volume; dividends and splits. One file per ticker, from 260 trading days before the ticker's first event to 260 trading days after its last (or the present). | Close of day d |
| `ff_factors` | Kenneth French data library | Monthly Mkt-RF, SMB, HML, UMD, RF. Daily size-decile portfolio returns (equal-weighted). Monthly NYSE ME breakpoints. | As published; only months before the run's end date are used |
| `sec_shares_out` | SEC XBRL frames, `dei:EntityCommonStockSharesOutstanding`, one request per calendar quarter | CIK, cover-page date, shares | Cover-page date + 10 calendar days |
| `sec_issuer_events` | EDGAR submissions, only for issuers of unmatched events (see Survivorship) | Forms 25, 25-NSE, 15-12B, 15-12G, 15-15D, DEFM14A, SC TO-T, S-4; 8-K with item numbers | Filing date |

- **Periods:**
  - Development: events filed 2006-01-01 to 2015-12-31. Portfolio returns 2006-01-03 to 2015-12-31.
  - **Test:** portfolio returns 2016-01-04 to 2026-09-30 (10.75 years, 129 months). Run once behind `--test`, only when the user says go.
    - Warm start: the test portfolio contains events filed from 2015-07-01, so it is fully built on 2016-01-04. Returns before 2016-01-04 are not counted.
    - Events filed after 2026-09-30 are not used. Positions still open on 2026-09-30 are closed that day at its close, with exit costs.
  - Forward: paper trading, only if the decision rule says so. The daily EDGAR-index feed is built at that point, not before.
- **Storage:** about 0.5-0.8 GB in git in total. The fetcher for `sec_insider_tx` first measures two quarters. If the full backfill would take `market-data` above 0.8 GB, S rows are kept only for issuers that also have P rows. That changes only the routine classification (section 3), and the change is recorded as an amendment before any return is computed.

### Survivorship (known bias, handled before any return is computed)
Free price data lacks most delisted stocks, and insider buying is common in small, distressed firms. The event list comes from the SEC, so it is complete: we know exactly which events lack prices.

1. **Ticker match.** First the symbol as filed, then the issuer's most recent symbol in later filings of the same CIK. A match is accepted only if the Form 4 price per share is within the stock's Yahoo low-high range on the trade date, widened by 10% each side, after undoing later splits. This rejects symbols that were reused by another company.
2. **Coverage gate.** The denominator is insider-qualified events (section 3, before the price and liquidity filters) with a Form 4 price of at least $2.
   - Required: matched coverage of at least 85% over the test period, and at least 70% in every calendar year 2016-2026.
   - If not met: stop and report "survivorship cannot be handled honestly with free data". No returns are computed.
3. **Fate of unmatched events,** from `sec_issuer_events` in the window [filing date − 30 days, filing date + 2 years]:
   - *merger*: an 8-K item 2.01, DEFM14A, SC TO-T or S-4 tied to the issuer's acquisition;
   - *performance*: an 8-K item 1.03 (bankruptcy), or a Form 15 or 25 with no merger evidence;
   - *unknown*: anything else.
4. **Bounds.** Each unmatched event is added as a position held 126 trading days. Its daily return is the French smallest-decile return, plus a one-off return on its exit day:
   - **pessimistic:** −30% for performance and unknown, 0 for merger;
   - **worst case:** −100% for performance, −30% for unknown, 0 for merger.
   The pessimistic bound is part of the decision rule; the worst case is reported.
5. A matched series that ends before the planned exit: the position exits at the last close. In the pessimistic bound it also takes the same one-off return as an unmatched event of the same fate.

Other known limits:
- The 10b5-1 flag exists only from 2023. Planned purchases before 2023 cannot be removed (they are rare).
- Market capitalization needs XBRL shares, which cover small issuers from about 2011. The size-matched baseline is therefore reported in development from 2011 only. It covers the whole test period.

## 3. Primary specification (one, fixed)
**Qualifying rows** in `sec_insider_tx`:
- form type 4 (amendments 4/A are ignored);
- transaction code P, acquired (A);
- security title not matching preferred|warrant|option|note|debenture|unit|right|bond (case-insensitive);
- price > 0 and shares > 0;
- trade date within 30 calendar days before the filing date (later filings are stale);
- the reporting owner is a director or an officer (an owner who is only a 10% holder or "other" does not count);
- AFF10B5ONE not equal to 1;
- the owner is not routine.

**Routine insider** (Cohen, Malloy and Pomorski):
- At the start of each calendar year Y from 2009 on, an owner CIK is routine for year Y if there is a calendar month m in which the owner had at least one P or S row in each of years Y−3, Y−2 and Y−1.
- Before 2009 no owner is routine (only 3 years of history).
- Owners with less history are not routine.

**Event:** an issuer CIK and filing date F where the qualifying rows add up to at least $25,000 (shares × price).

**Filters on day F,** using data up to F's close:
- Yahoo close ≥ $2;
- median daily dollar volume (close × volume) over the 60 trading days ending at F ≥ $1,000,000, with at least 40 of the 60 days traded;
- a matched price series (section 2).

**Timing:**
- Entry at the close of E, the first trading day after F. EDGAR accepts filings until 22:00 ET, and a filing accepted after 17:30 ET gets the next business day's filing date. So every filing is public before E's open.
- Exit at the close of E + 126 trading days.
- While a stock is held, new events for it are ignored (no extension, no second position).

**Portfolio (calendar time, buy and hold):**
- Each event opens a position with the same starting value.
- Daily weights are proportional to each open position's value at the previous close. No daily rebalancing, which avoids bid-ask-bounce bias and rebalancing costs.
- The portfolio is fully invested across open positions. With none open, it earns the T-bill.
- Daily stock return = (close_t + dividend_t) / close_{t−1} − 1, from `stock_daily` and `stock_events`. Later splits are undone before use.

**Costs per side,** by the 60-day median dollar volume at F; the exit uses the entry bucket:

| Dollar volume | Cost per side |
|---|---|
| ≥ $25M | 25 bps |
| $5M to $25M | 50 bps |
| $1M to $5M | 75 bps |

- Each cost is charged on the position's weight on its entry or exit day.
- Also reported: zero costs, and 2× the schedule.
- Cross-check: the Corwin-Schultz spread estimate from Yahoo high and low, by bucket.
- These costs replace the protocol's 0/10/25 bps, which are too low for small stocks.

**Metric:** the monthly net excess return (daily net returns compounded to calendar months, minus RF) regressed on the monthly Carhart factors (Mkt-RF, SMB, HML, UMD):
- reported: alpha × 12 as an annual figure;
- test statistic: Newey-West t-statistic, 3 lags.

**Baselines** (same period, same rules where they apply):
1. **The market:** Mkt-RF + RF (reported: return, volatility, Sharpe ratio, maximum drawdown).
2. **Size-matched:** each position replaced by its French equal-weighted size decile. Market cap at F = XBRL shares (latest known) × close at F, placed against that month's NYSE breakpoints; a missing market cap goes to decile 1. The matched portfolio keeps the same entry and exit days and buy-and-hold weights, with zero costs. Reported: the monthly difference (event net minus matched), with its mean and Newey-West t-statistic.
3. **Insider sales contrast:** the same rules with code S (disposed) instead of P, on issuers that have price data. Reported: the Carhart alpha, gross and net of costs as if bought.

## 4. Power
- **Unit of evidence:**
  - Overlapping positions and common shocks on the same days make events far from independent.
  - The calendar-time portfolio turns them into one return series. The effective sample is the number of months: 129 in the test and 120 in development.
  - With 1,000 to 2,500 names held at once (2,000-5,000 events a year × 0.5 years), stock-specific noise mostly cancels. What remains is the four-factor model's misfit for small, distressed stocks.
- **Residual volatility:** σ assumed 5-8% a year, the range for equal-weighted small-cap portfolios against four factors.
- **Smallest detectable alpha at t = 2:** 2σ / √(years).

  | Period | Years | σ = 5% | σ = 8% |
  |---|---|---|---|
  | Development 2006-2015 | 10 | 3.2%/yr | 5.1%/yr |
  | Test 2016-01 to 2026-09 | 10.75 | 3.0%/yr | 4.9%/yr |

  Per event, a 3.0%/yr alpha is about 1.5% abnormal return over the 6-month hold.
- **Cost drag:** 2 round trips a year at 25-75 bps per side is 1.0-3.0%/yr (about 2%/yr at the expected mix).
- **Realistic effect:**
  - Published gross effects were 4.4-5.6%/yr (all purchases) and up to about 10%/yr (opportunistic), measured from the trade date.
  - About half survives publication, and the filing window costs a further part. In stocks with at least $1M of daily volume, expect roughly 2-6%/yr gross, so about 0-4%/yr net.
- **Verdict:** borderline. The test can detect the effect only if about half of the published size has survived. A "not supported" result means "no evidence the edge survives costs", not "no effect".
- **Power gate (before any signal return is computed):**
  - After the data are in, count the test-period events that pass all filters.
  - Estimate σ as the residual volatility of one random-date placebo portfolio (seed 0, section 7) on development data only.
  - Stop and report if 2σ / √10.75 > 4.0%/yr, or if fewer than 100 names are held on average in development.

## 5. Decision rule
**"Supported"** if, in the test period, all four hold:
1. net Carhart alpha with t ≥ 2.0;
2. the mean monthly net difference over the size-matched baseline is above 0;
3. the net alpha exceeds the 95th percentile of the 200 random-date placebo alphas;
4. the net alpha under the pessimistic survivorship bound is above 0.

**"Paper trade"** if supported, and the capped book (section 6, S6) has a net Carhart alpha of at least 3.0%/yr in the test.

**"Not supported"** otherwise.

**What we do:**
- Paper trade: build the daily EDGAR feed. Start paper trading the capped book with a committed forward ledger; no real money.
- Supported but the capped book fails: write up the finding. No paper trading.
- Not supported: write up the finding and stop the line.
- In every case, the result is recorded in `docs/findings/insider_v1.md`, and the test period counts as used for insider-trading designs.

## 6. Secondary analyses (labelled exploratory)
All are pre-specified and run with the primary in development and once in the test.
- **S1 clusters:** events only where at least 2 distinct qualifying owners have filed purchases within 30 calendar days. The event is the filing that completes the cluster.
- **S2 large relative to holdings:** shares bought ≥ 10% of the owner's holdings before the trade (shares owned after − shares bought).
- **S3 CEO and CFO only:** officer title matches "chief executive", "CEO", "chief financial" or "CFO".
- **S4** 63-trading-day hold.
- **S5** entry at the open of E instead of the close.
- **S6 capped book (the tradable version):**
  - at most 40 names, each entered at 1/40 of NAV;
  - when full, a new event replaces the oldest position;
  - cash earns the T-bill.
- Reported only, no test:
  - results by dollar-volume bucket and by size decile;
  - 2× costs;
  - the S6 number of names and turnover;
  - the abnormal return from trade date to filing date (not tradable; what the filing window costs);
  - results with and without 2020.

## 7. Falsification and robustness
- **Random event dates (placebo):** 200 replications, seeds 1-200.
  - For each event, a pseudo filing date is drawn uniformly from the firm's trading days within ±365 calendar days of F.
  - The date must lie at least 126 trading days from every true entry of that firm, and must pass the same price and liquidity filters.
  - Events with no eligible day are dropped.
  - The true net alpha must exceed the 95th percentile.
  - This exposes a false result driven by what kind of firm insiders buy (small, cheap, beaten-down), not by the timing of their information.
- **Signal one month late:** entry at the close of E + 21, held 126 days. Reported; a real information effect should weaken. If the late version earns as much or more, the finding is described as a firm characteristic, not timely information.
- **Sales contrast:** a purchase alpha no larger than the sales alpha is reported as a warning of factor-model misfit.
- **Robustness (reported):**
  - Dimson-adjusted regression (factors at lags 0 and 1, daily data), against stale prices in small stocks;
  - years 2016-2020 and 2021-2026 separately;
  - the worst-case survivorship bound;
  - Corwin-Schultz costs.

## 8. Multiple testing
- **Family A:** the primary test alone, judged at t ≥ 2.0.
- **Family B:** S1-S5, with Benjamini-Hochberg at q = 0.10 on their net alpha p-values. S6 is part of the decision rule and is not a discovery test.
- **Development:** at most 20 logged variants, each run logged with `lib.trials.log_trial(track="insider_v1", ...)` and `mdata.provenance()` in its notes.
  - Development may fix bugs and data handling. It may not change the signal, the filters, the holding period, the costs or the decision rule; any such change is a dated amendment made before the test.
- **Deflated Sharpe ratio** of the primary, given all variants logged for this track.

## Amendments
- (none)
