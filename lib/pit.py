"""Point in time: which value of a published series may be used on a given date.

configs/fred.yaml sets the lag per series:
- daily (next_day): a value dated d is used from day d+1 (H.15 yields are posted after the close);
- monthly (2_months): at any date in month m, the latest value for a month <= m - 2.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def asof_daily(series: pd.Series, dates, lag_days=1) -> pd.Series:
    """For each date, the latest observation dated at least `lag_days` calendar days earlier."""
    s = series.dropna().sort_index()
    dates = pd.DatetimeIndex(dates)
    cut = dates - pd.Timedelta(days=lag_days)
    pos = s.index.searchsorted(cut, side="right") - 1
    vals = s.to_numpy()[np.clip(pos, 0, None)] if len(s) else np.full(len(dates), np.nan)
    return pd.Series(np.where(pos >= 0, vals, np.nan), index=dates)


def asof_monthly(series: pd.Series, dates, lag_months=2) -> pd.Series:
    """For each date in month m, the latest observation for a month <= m - lag_months."""
    s = series.dropna().sort_index()
    dates = pd.DatetimeIndex(dates)
    obs = s.index.to_period("M").asi8
    cut = (dates.to_period("M") - lag_months).asi8
    pos = np.searchsorted(obs, cut, side="right") - 1
    vals = s.to_numpy()[np.clip(pos, 0, None)] if len(s) else np.full(len(dates), np.nan)
    return pd.Series(np.where(pos >= 0, vals, np.nan), index=dates)


def with_fallback(primary: pd.Series, fallback: pd.Series) -> pd.Series:
    """The primary series, with the fallback's value for observation dates the primary lacks."""
    return primary.dropna().combine_first(fallback.dropna()).sort_index()
