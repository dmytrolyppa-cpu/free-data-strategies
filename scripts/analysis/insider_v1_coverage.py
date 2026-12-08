#!/usr/bin/env python3
"""
insider_v1, coverage gate (prereg/insider_v1.md, section 2, "Survivorship", step 2).

Counts the insider-qualified purchase events of section 3 (before the price and liquidity filters)
with a Form 4 price of at least $2, and the share whose issuer has any Yahoo price series in
market-data's stock_daily. That share is an UPPER BOUND of the pre-registered match rate: the
gate also requires each event's Form 4 price to fall inside the day's trading range, which can only
remove events. If the upper bound already fails the gate, the gate fails.

No returns are computed or read. Data: market-data (mdata) datasets sec_insider_tx and stock_daily.
Settings: configs/insider_v1_coverage.yaml. Output: data/processed/insider_v1_coverage/summary.md.

Usage (from the repo root, with market-data installed: pip install -e ~/market-data):
  python3 scripts/analysis/insider_v1_coverage.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

CFG = yaml.safe_load((REPO / "configs" / "insider_v1_coverage.yaml").read_text())
MIN_VALUE, MIN_PRICE = CFG["min_value_usd"], CFG["min_price_usd"]
MAX_FILING_LAG_DAYS = CFG["max_filing_lag_days"]
TEST, DEV = tuple(CFG["test"]), tuple(CFG["development"])
GATE_OVERALL, GATE_YEAR = CFG["gate_overall"], CFG["gate_every_year"]
OUT = REPO / "data" / "processed" / "insider_v1_coverage"
NOT_COMMON = re.compile(r"preferred|warrant|option|note|debenture|unit|right|bond", re.IGNORECASE)


def routine_owners(tx: pd.DataFrame) -> set[tuple[str, int]]:
    """(owner_cik, year Y) pairs where the owner is routine in Y: there is a calendar month with at
    least one P or S row in each of Y-3, Y-2 and Y-1 (Cohen-Malloy-Pomorski). Only Y >= 2009."""
    t = tx[tx["trans_code"].isin(["P", "S"])]
    om = t.assign(y=t["date"].dt.year, m=t["date"].dt.month)[["owner_cik", "y", "m"]].drop_duplicates()
    have = set(map(tuple, om.to_numpy()))
    out = set()
    for owner, y, m in om.itertuples(index=False):
        for year in (y + 1, y + 2, y + 3):  # (owner, m) traded in y could make `year` routine
            if year >= 2009 and all((owner, year - k, m) in have for k in (1, 2, 3)):
                out.add((owner, year))
    return out


def qualifying_events(tx: pd.DataFrame) -> pd.DataFrame:
    """Section 3 events before the price and liquidity filters: issuer_cik, date, value, price."""
    routine = routine_owners(tx)
    q = tx[(tx["form"] == "4") & (tx["trans_code"] == "P") & (tx["acq_disp"] == "A")
           & ~tx["security_title"].fillna("").str.contains(NOT_COMMON)
           & (tx["price"] > 0) & (tx["shares"] > 0)
           & (tx["is_director"] | tx["is_officer"]) & (tx["aff10b5one"].fillna(0) != 1)]  # fmt: skip
    lag = (q["date"] - q["trans_date"]).dt.days
    q = q[lag.between(0, MAX_FILING_LAG_DAYS)]
    keys = list(zip(q["owner_cik"], q["date"].dt.year, strict=True))
    q = q[[k not in routine for k in keys]].drop_duplicates(["accn", "trans_sk"])
    ev = q.groupby(["issuer_cik", "date"]).agg(value=("value", "sum"), price=("price", "median"))
    ev = ev[(ev["value"] >= MIN_VALUE) & (ev["price"] >= MIN_PRICE)]
    return ev.reset_index()


def coverage(events: pd.DataFrame, ciks_with_prices: set[int], start: str, end: str) -> dict:
    e = events[(events["date"] >= start) & (events["date"] <= end)]
    has = e["issuer_cik"].astype(int).isin(ciks_with_prices)
    by_year = has.groupby(e["date"].dt.year).mean()
    return {"events": int(len(e)), "overall": float(has.mean()), "by_year": by_year.round(3).to_dict(),
            "events_by_year": e.groupby(e["date"].dt.year).size().to_dict()}  # fmt: skip


def main() -> int:
    import mdata
    from mdata.insider import load_insider_tx
    from mdata.stocks import load_status, load_universe

    from lib.trials import log_trial

    tx = load_insider_tx()
    ev = qualifying_events(tx)
    st = load_status()
    ok = set(st.index[st["status"] == "ok"])
    u = load_universe().explode("ciks")
    ciks = set(u.loc[u["symbol"].isin(ok), "ciks"].astype(int))
    test, dev = coverage(ev, ciks, *TEST), coverage(ev, ciks, *DEV)
    worst = min(test["by_year"].values())
    passed = test["overall"] >= GATE_OVERALL and worst >= GATE_YEAR
    prov = mdata.provenance()

    lines = [
        "# insider_v1 coverage gate", "",
        f"Test {TEST[0]} to {TEST[1]}: {test['events']} events; issuer has prices (upper bound): "
        f"{test['overall']:.1%}; worst year {worst:.1%}.", "",
        "| Year | Events | Issuer has prices |", "|---|---|---|",
        *[f"| {y} | {test['events_by_year'][y]} | {v:.1%} |" for y, v in test["by_year"].items()], "",
        f"Development {DEV[0]} to {DEV[1]}: {dev['events']} events; {dev['overall']:.1%}.", "",
        f"Gate (>= {GATE_OVERALL:.0%} overall and >= {GATE_YEAR:.0%} every year): "
        f"{'PASSED on the upper bound; the price match is still to check' if passed else 'FAILED'}.", "",
        f"market-data {prov['data_sha']} (dirty {prov['data_dirty']}). No returns computed.",
    ]  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")
    (OUT / "errors.txt").write_text("")
    print("\n".join(lines))
    log_trial(
        track="insider_v1", script="scripts/analysis/insider_v1_coverage.py", run="coverage_gate",
        config=CFG,
        n_variants=0, primary_metric="coverage_upper_bound", primary_value=round(test["overall"], 4),
        notes=(f"{test['events']} test events; worst year {worst:.1%}; "
               f"gate {'passed' if passed else 'FAILED'}; no returns computed; "
               f"market-data {prov['data_sha']}"),
    )  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
