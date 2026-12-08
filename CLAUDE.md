# free-data-strategies: instructions for Claude

Can free data, a laptop and AI produce a good enough trading strategy? The task: a portfolio of independent, rules-based strategies ("sleeves") that together beat a 60/40 portfolio with acceptable risk, using free data only. Leverage up to 1.5x. First sleeves: trend, cross-asset relative momentum, carry and term structure, on liquid US-listed ETFs. Lessons and shared code come from the sister repo `steel-share-price` (steel equities: no reliable edge found). Since 2026-12-07 the repo also covers event-driven single-stock signals from free data. The first, track `insider_v1` (SEC Form 4 insider purchases, `prereg/insider_v1.md`), stopped at its coverage gate on 2026-12-08 (free prices lack delisted stocks).

@docs/STATUS.md
@docs/RESEARCH_PROTOCOL.md

## How we work
- The user decides; Claude proposes. Before code for a new stage, propose a design and ask only the decisions that matter (`/new-stage`). Record each decision in `docs/DECISIONS.md` (dated).
- Commit a pre-registration before looking at results (`/prereg`).
- Claude runs commands itself; the user approves them through the permission prompts. Say in one line what a command changes when it touches git, data or the system.
- Read outputs from `data/processed/` and check them before interpreting: row counts, date ranges, missing values, and known facts (for example SPY's return in 2008, about -37%).
- Write docs and summaries in plain English: short sentences, numbers with units, terms defined once.

## Hard rules
1. **Keys** live in `.env` (git-ignored). Never read, print, log or paste keys or URLs that contain keys. (Nothing here fetches data any more; the keys for fetching live in `market-data`.)
2. **Raw data is frozen.** `data/raw/` holds the data behind portfolio v1 and v2 as of 2026-12-05 and is never changed (`check_data.py` rejects edits; `tests/test_repo_rules.py` rejects new rows). New data comes from the shared repository `market-data` (`pip install -e ~/market-data`, read through `mdata`; record `mdata.provenance()` with every result).
3. **`main` is protected** (checks `check_data` and `tests` required). Every change goes on a branch with a pull request (`/ship-pr`). Wait 30 seconds (`sleep 30`) before `gh pr checks --watch`. Never force-push. Merge with a merge commit when commit order or SHAs are evidence (pre-registration, trial log).
4. **Never end a session with uncommitted changes.**
5. **Point in time.** A signal dated t uses only data known at t (closes up to t, publication lags in `configs/`). Trades happen after the signal. Walk forward only; never shuffle time. AI or LLM signals on past text are tested on forward months only (the models have read the news).
6. **Holdouts are run once**, by the pre-registered rule, behind a `--test` flag. Used in this repo: 2015-01 to 2026-11 for ETF trend designs (portfolio v2, 2026-12-07: not supported).
7. **Count every trial** with `lib.trials.log_trial` (appends to `experiments/trials.csv`). Costs, financing and turnover in every strategy result.

## Layout
- `data/raw/` frozen sources of portfolio v1/v2 (`prices/etf_daily/<TICKER>.csv`, `prices/etf_events.csv`, `rates/fred.csv`); `data/processed/` rebuilt, git-ignored; `data/MANIFEST.md` as of the freeze
- `scripts/validate/check_data.py`; `scripts/analysis/`
- `configs/` settings per script; `lib/` shared helpers (`stats.py`, `vol.py`, `trials.py`, `data.py`); `tests/` pytest
- `docs/` status, decisions, protocol, findings; `prereg/` pre-registrations; `experiments/trials.csv` trial log

## Commands
```bash
source .venv/bin/activate
pytest -q && ruff check                           # tests and lint: lib, tests, scripts (CI job "tests")
python3 scripts/validate/check_data.py            # data checks (CI job "check_data")
pip install -e ~/market-data                      # new data for new research (git -C ~/market-data pull first)
```
Analysis packages: `requirements-analysis.txt` (scipy, statsmodels, arch).

## Environment notes
- Laptop: Linux, Python 3.12 virtual environment in `.venv`; CI uses Python 3.12.
- The GitHub CLI `gh` is logged in with the `repo` and `workflow` scopes.
- Live data, fetchers and the nightly refresh moved to `market-data` (GitHub Actions) on 2026-12-07.
