# free-data-strategies

Can free data, a laptop and AI produce a trading strategy worth running? This repo builds and tests a portfolio of independent, rules-based strategies on liquid US-listed ETFs, against a 60/40 benchmark, with pre-registered tests, a one-off test period and forward months.

Status and next steps: `docs/STATUS.md`. Rules for every test: `docs/RESEARCH_PROTOCOL.md`. Decisions: `docs/DECISIONS.md`.

Nothing here is investment advice. Backtests overstate what a strategy will earn.

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -r requirements-analysis.txt
pre-commit install
pytest -q && ruff check lib tests
python3 scripts/validate/check_data.py
```
Keys, if a source needs one, go in `.env` (git-ignored).

## Data conventions
- `data/raw/`: append-only CSVs, one row per key and version, with `date` (when the value became known, in the source's time zone) and `retrieved_at` (UTC). Readers take the latest `retrieved_at` per key (`lib.data.latest`).
- `data/processed/`: rebuilt by scripts, git-ignored.
- `experiments/trials.csv`: one row per analysis run (`lib.trials.log_trial`).
