# Prompt for a possible new session: insider_v1 with paid price data

Paste everything below the line into a new session that has access to `~/free-data-strategies` and `~/market-data`. Written 2026-12-08, when insider_v1 stopped at its coverage gate with free data.

---

New stage: insider_v1 with a paid price source that includes delisted US stocks. Decide the data first; no code that reads returns, and no result, before the pre-registration amendment is committed and shipped.

Repositories:
- `~/free-data-strategies`: research. Read `CLAUDE.md`, `docs/RESEARCH_PROTOCOL.md`, `prereg/insider_v1.md`, `docs/findings/insider_v1.md` and `docs/DECISIONS.md` (2026-12-07 and 2026-12-08) first.
- `~/market-data`: the shared, append-only data repo (private on GitHub; check before storing licensed data). Read `README.md`, `CLAUDE.md`, `docs/REFRESH.md` and the cards `datasets/sec_insider_tx.yaml`, `ff_factors.yaml`, `sec_shares_out.yaml`, `stock_daily.yaml`.

Where things stand:
- insider_v1 is pre-registered (`prereg/insider_v1.md`, merged 2026-12-07). Primary: officer and director open-market purchases of at least $25,000 per issuer and filing date, not routine, not 10b5-1, entry at the close of the first trading day after the filing date, 126-day hold, Carhart alpha net of 25/50/75 bps per side. Development 2006-2015, test 2016-01 to 2026-09, run once.
- It stopped at the coverage gate on 2026-12-08. With Yahoo, at most 74.9% of the 43,870 test events have prices (gate 85%), and 2016-2019 are at 59-69% (gate 70% every year). No return was computed, so **the test period is still unused**.
- In market-data already: SEC insider transactions (codes P and S, 2006 Q1 to 2026 Q3), Ken French factors and size deciles (to 2026-09), XBRL shares outstanding (2009 on), Yahoo bars for the 4,323 event stocks Yahoo has (`stock_daily`, with a status file of the 5,968 symbols it lacks), and the event-stock universe `configs/stock_universe.csv`.
- Lessons: two earlier programs and insider_v1 found no edge that survived an honest test. Coverage of the universe in the data must be checked before power and before fetching (protocol rule 2a).

The question for this session: is there a paid source that makes the pre-registered test possible, at a price worth paying for one study? If yes, amend the pre-registration and continue; if no, stop for good.

Steps:
1. **Candidates:** look up current offers for end-of-day US stock prices that include delisted stocks from 2006 (for example Sharadar on Nasdaq Data Link, Norgate Data, EODHD, Tiingo; others if better). For each: delisted coverage and from when, identifiers (ticker history, CIK, CUSIP or a permanent ID), adjustments, delisting dates and last prices, market cap or shares, API and rate limits, monthly and one-off cost, and the licence.
2. **Licence vs storage:** market-data is private (as of 2026-12-08; confirm). Paid data usually forbids redistribution and sometimes any copy outside the vendor's tools, and free-data-strategies is public. Read the licence, then propose where the data lives (market-data if the licence allows storage in a private repo, otherwise local only and git-ignored, with a manifest and checksums committed instead) and how results stay reproducible.
3. **Coverage check before buying:** use free samples, trial periods or the vendor's symbol lists to measure coverage of our event issuers (CIKs and symbols in `configs/stock_universe.csv`), by year, against the gate (at least 85% overall and 70% each year of 2016-2026). Report it before any purchase.
4. **Ask me only the decisions that matter** (3-6, each with a recommendation): which vendor and plan, how long to subscribe, where the data lives, and whether the pre-registered rules need any change caused by the new data. Cost is my decision.
5. **After my answers:**
   - record them in `docs/DECISIONS.md`;
   - write a dated **Amendment** in `prereg/insider_v1.md`: new price source, how the match and the survivorship bounds use it (delisting returns where the vendor has them), and anything else that changes;
   - show it to me and ship it before any data that holds returns is read.
6. Then data work, the coverage gate and the power gate, development, and the one-time test on my go, as pre-registered.

How to work: plain English, short sentences, numbers with units. Be critical: if no affordable source covers delisted stocks well enough, say so and stop.
