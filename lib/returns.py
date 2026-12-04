"""Daily total returns of the ETFs and the T-bill, from the append-only raw files.

Raw layout (docs/DECISIONS.md, 2026-12-04): Yahoo's split-adjusted close per ticker in
data/raw/prices/etf_daily/<TICKER>.csv, and dividends and splits in data/raw/prices/etf_events.csv.
The total return of day t is (close_t + dividend_t) / close_{t-1} - 1, where dividend_t is the
cash paid per share going ex on day t. Readers keep the latest retrieved_at per key (lib.data).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from lib.data import read_latest
from lib.pit import asof_daily

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data" / "raw"
ETF_DIR = RAW / "prices" / "etf_daily"
EVENT_FILE = RAW / "prices" / "etf_events.csv"
FRED_FILE = RAW / "rates" / "fred.csv"


def load_closes(tickers, end=None, etf_dir=ETF_DIR) -> pd.DataFrame:
    """Wide table of split-adjusted closes: dates (Timestamp) x tickers, up to `end` inclusive."""
    cols = {}
    for t in tickers:
        df = read_latest(Path(etf_dir) / f"{t}.csv", ["date", "ticker"])
        s = pd.Series(df["close"].astype(float).to_numpy(), index=pd.to_datetime(df["date"]))
        cols[t] = s.sort_index()
    out = pd.DataFrame(cols).sort_index()
    if end is not None:
        out = out.loc[: pd.Timestamp(end)]
    return out


def load_dividends(tickers, end=None, events_file=EVENT_FILE) -> pd.DataFrame:
    """Wide table of dividends per share by ex-date: dates x tickers (only dates with a dividend)."""
    ev = read_latest(events_file, ["date", "ticker", "type"])
    ev = ev[(ev["type"] == "div") & ev["ticker"].isin(list(tickers))]
    ev = ev.assign(date=pd.to_datetime(ev["date"]), value=ev["value"].astype(float))
    if end is not None:
        ev = ev[ev["date"] <= pd.Timestamp(end)]
    wide = ev.pivot_table(index="date", columns="ticker", values="value", aggfunc="sum")
    return wide.reindex(columns=list(tickers)).fillna(0.0)


def load_fred(end=None, fred_file=FRED_FILE) -> dict:
    """FRED series by name, each a float Series indexed by observation date (up to `end`)."""
    df = read_latest(fred_file, ["date", "series"])
    df = df.assign(date=pd.to_datetime(df["date"]), value=df["value"].astype(float))
    if end is not None:
        df = df[df["date"] <= pd.Timestamp(end)]
    return {k: g.set_index("date")["value"].sort_index() for k, g in df.groupby("series")}


def total_returns(close: pd.DataFrame, divs: pd.DataFrame, calendar=None) -> pd.DataFrame:
    """Daily total returns on a trading calendar (default: the dates of `close`).

    A ticker without a bar on a calendar day keeps its last close (return 0 that day). A
    dividend dated on a non-calendar day is moved to the next calendar day. Returns are NaN
    before a ticker's first close.
    """
    cal = pd.DatetimeIndex(calendar if calendar is not None else close.index)
    c = close.reindex(cal).ffill()
    d = divs.reindex(columns=close.columns).fillna(0.0)
    if len(d):
        pos = cal.searchsorted(d.index, side="left")
        keep = pos < len(cal)
        d = d[keep].groupby(cal[pos[keep]]).sum()
    d = d.reindex(cal).fillna(0.0)
    return (c + d) / c.shift(1) - 1


def tbill_daily(dgs3mo: pd.Series, calendar, days=252) -> pd.Series:
    """Daily T-bill return: the 3-month yield known before day t (dated t-1 or earlier), / days."""
    y = asof_daily(dgs3mo, pd.DatetimeIndex(calendar), lag_days=1)
    return (y / 100.0 / days).rename("rf")


def wealth(returns: pd.DataFrame) -> pd.DataFrame:
    """Cumulative growth of 1 from each ticker's first return; NaN before it."""
    started = returns.notna().cumsum() > 0
    w = (1 + returns.fillna(0.0)).cumprod()
    return w.where(started | returns.shift(-1).notna())


def period_return(w: pd.DataFrame, a, b) -> pd.Series:
    """Total return from the close of date a to the close of date b (both on w's index)."""
    return w.loc[b] / w.loc[a] - 1


def first_dates(close: pd.DataFrame) -> pd.Series:
    """Date of each ticker's first close."""
    return close.apply(lambda s: s.first_valid_index())


def annualised_std(r: np.ndarray, days=252) -> float:
    r = np.asarray(r, dtype=float)
    r = r[np.isfinite(r)]
    return float(np.std(r, ddof=1) * np.sqrt(days)) if len(r) > 1 else np.nan
