"""insider_v1 coverage gate helpers: routine owners, qualifying events, coverage (synthetic data)."""

import importlib.util
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cov", REPO / "scripts" / "analysis" / "insider_v1_coverage.py")
cov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cov)

COLS = ["issuer_cik", "owner_cik", "date", "trans_date", "form", "trans_code", "acq_disp", "security_title",
        "price", "shares", "is_director", "is_officer", "aff10b5one", "accn", "trans_sk"]  # fmt: skip


def _tx(rows):
    df = pd.DataFrame(rows, columns=COLS)
    df["date"], df["trans_date"] = pd.to_datetime(df["date"]), pd.to_datetime(df["trans_date"])
    df["value"] = df["price"] * df["shares"]
    df["aff10b5one"] = df["aff10b5one"].astype("Int64")
    return df


def _row(issuer, owner, date, code="P", price=10.0, shares=3000, director=True, officer=False,
         title="Common Stock", form="4", flag=None, accn=None, sk="1", lag_days=1):  # fmt: skip
    trade = (pd.Timestamp(date) - pd.Timedelta(days=lag_days)).date().isoformat()
    ad = "A" if code == "P" else "D"
    return (issuer, owner, date, trade, form, code, ad, title, price, shares, director, officer, flag,
            accn or f"{issuer}-{owner}-{date}-{code}", sk)  # fmt: skip


def test_routine_needs_the_same_month_in_three_prior_years():
    rows = [_row("1", "R", f"{y}-03-10", code="S") for y in (2009, 2010, 2011)]
    rows += [_row("1", "N", "2009-03-10", code="S"), _row("1", "N", "2010-04-10", code="S"),
             _row("1", "N", "2011-03-10", code="S")]  # fmt: skip
    r = cov.routine_owners(_tx(rows))
    assert ("R", 2012) in r and ("R", 2011) not in r
    assert not any(o == "N" for o, _ in r)


def test_qualifying_events_apply_the_section_3_rules():
    rows = [
        _row("1", "A", "2017-05-02", shares=1500, sk="1"), _row("1", "A", "2017-05-02", shares=1500, sk="2"),
        _row("2", "B", "2017-05-02", director=False),                   # 10% owner only
        _row("3", "C", "2017-05-02", title="Series A Preferred"),       # not common stock
        _row("4", "D", "2024-05-02", flag=1),                           # 10b5-1 plan
        _row("5", "E", "2017-05-02", form="4/A"),                       # amendment
        _row("6", "F", "2017-05-02", lag_days=40),                      # stale filing
        _row("7", "G", "2017-05-02", price=1.5, shares=50000),          # below $2
        _row("8", "H", "2017-05-02", shares=2000),                      # $20,000 < $25,000
    ]  # fmt: skip
    rows += [_row("9", "R", f"{y}-05-10", code="S") for y in (2014, 2015, 2016)]
    rows += [_row("9", "R", "2017-05-02")]                              # routine in 2017
    ev = cov.qualifying_events(_tx(rows))
    assert ev[["issuer_cik", "value"]].values.tolist() == [["1", 30000.0]]


def test_coverage_counts_events_by_year():
    dates = pd.to_datetime(["2016-03-01", "2016-04-01", "2017-01-05", "2026-10-01"])
    ev = pd.DataFrame({"issuer_cik": ["1", "2", "1", "3"], "date": dates})
    c = cov.coverage(ev, {1}, "2016-01-01", "2026-09-30")
    assert c["events"] == 3 and abs(c["overall"] - 2 / 3) < 1e-9
    assert c["by_year"] == {2016: 0.5, 2017: 1.0} and c["events_by_year"] == {2016: 2, 2017: 1}
