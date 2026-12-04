"""Portfolio v1 (prereg/portfolio_v1.md): monthly signals, sleeve weights and portfolio weights.

Timing: signals at the close of the last trading day of month t (a "signal date"); the book
trades to the new weights at the close of the next trading day (the "trade date").
Everything computed for signal date t uses closes up to t, daily FRED values dated before t,
and monthly OECD values for months up to t - 2 (lib.pit). tests/test_portfolio_pit.py checks
this by recomputing the signals from data cut at the signal date.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from lib import strategies as st
from lib.pit import asof_daily, asof_monthly, with_fallback
from lib.returns import (
    first_dates,
    load_closes,
    load_dividends,
    load_fred,
    tbill_daily,
    total_returns,
    wealth,
)

SLEEVES = ("trend", "mom", "carry")


def _nanstd(a, days):
    """Annualised std per column; NaN (without a warning) for columns with fewer than 2 values."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanstd(a, axis=0, ddof=1) * np.sqrt(days)


SIGNALS = ("trend", "mom", "dur", "fx")
SLEEVE_OF = {"trend": "trend", "mom": "mom", "dur": "carry", "fx": "carry"}


@dataclass
class Data:
    tickers: list
    close: pd.DataFrame
    returns: pd.DataFrame
    rf: pd.Series
    wealth: pd.DataFrame
    first: pd.Series
    fred: dict


@dataclass
class State:
    dates: pd.DatetimeIndex  # signal dates
    trade: pd.DatetimeIndex  # trade dates (next trading day; NaT after the data end)
    elig: np.ndarray  # months x assets, bool
    sigma: np.ndarray  # months x assets, annualised
    cov: np.ndarray  # months x assets x assets, daily


def load(universe: dict, end=None, calendar_ticker="SPY", days=252) -> Data:
    """Read the raw files up to `end` (inclusive) and build daily total returns and the T-bill."""
    tickers = list(universe["etfs"])
    close = load_closes(tickers, end)
    cal = close[calendar_ticker].dropna().index
    ret = total_returns(close, load_dividends(tickers, end), cal)
    fred = load_fred(end)
    rf = tbill_daily(fred["DGS3MO"], cal, days)
    return Data(tickers, close, ret, rf, wealth(ret), first_dates(close), fred)


def month_ends(calendar) -> pd.DatetimeIndex:
    """Last trading day of each calendar month."""
    cal = pd.DatetimeIndex(calendar)
    s = pd.Series(cal, index=cal)
    return pd.DatetimeIndex(s.groupby(cal.to_period("M")).max().to_numpy())


def signal_dates(data: Data, first_month: str, last_month: str) -> pd.DatetimeIndex:
    me = month_ends(data.returns.index)
    p = me.to_period("M")
    return me[(p >= pd.Period(first_month, "M")) & (p <= pd.Period(last_month, "M"))]


def state(data: Data, dates, vol_days=63, cov_days=252, elig_months=13, days=252) -> State:
    """Eligibility, volatility and covariance at each signal date (data up to that close only)."""
    cal = data.returns.index
    R = data.returns.to_numpy(dtype=float)
    k = len(data.tickers)
    dates = pd.DatetimeIndex(dates)
    elig = np.zeros((len(dates), k), bool)
    sig = np.full((len(dates), k), np.nan)
    cov = np.full((len(dates), k, k), np.nan)
    trade = []
    for m, t in enumerate(dates):
        i = cal.get_loc(t)
        trade.append(cal[i + 1] if i + 1 < len(cal) else pd.NaT)
        cutoff = t - pd.DateOffset(months=elig_months)
        e = (data.first <= cutoff).to_numpy() & np.isfinite(R[i])
        elig[m] = e
        win = R[max(0, i - vol_days + 1) : i + 1]
        sig[m] = np.where(e, _nanstd(win, days), np.nan)
        idx = np.flatnonzero(e)
        if len(idx):
            c = pd.DataFrame(R[max(0, i - cov_days + 1) : i + 1][:, idx]).cov(min_periods=vol_days)
            cov[m][np.ix_(idx, idx)] = c.to_numpy()
    return State(dates, pd.DatetimeIndex(trade), elig, sig, cov)


def signals(data: Data, stt: State, universe: dict, cfg: dict, raw: dict | None = None) -> dict:
    """Signal arrays (months x assets, NaN = none) for trend, momentum, duration and FX carry.

    If `raw` is a dict, it is filled with the continuous inputs behind the signals (excess returns
    per horizon, momentum scores, the yield slope, carry), which the point-in-time test compares.
    """
    tickers = data.tickers
    cal = data.returns.index
    me = month_ends(cal)
    W = data.wealth
    rfw = (1 + data.rf.fillna(0.0)).cumprod()
    R = data.returns
    etfs = universe["etfs"]
    non_fx = np.array([not etfs[t].get("currency", False) for t in tickers])
    fx = [t for t in tickers if etfs[t].get("rate")]
    M, k = len(stt.dates), len(tickers)
    out = {s: np.full((M, k), np.nan) for s in SIGNALS}
    raw = {} if raw is None else raw
    for name in [f"excess_{h}m" for h in cfg["trend"]["horizons"]] + ["mom_score", "carry"]:
        raw[name] = np.full((M, k), np.nan)
    horizons = cfg["trend"]["horizons"]
    look, skip = cfg["momentum"]["lookback"], cfg["momentum"]["skip"]
    days = cfg["days_per_year"]
    f = data.fred
    slope = asof_daily(f[cfg["carry"]["long_rate"]], stt.dates) - asof_daily(
        f[cfg["carry"]["short_rate"]], stt.dates
    )
    us = asof_monthly(f[cfg["carry"]["us_rate"]], stt.dates, cfg["carry"]["lag_months"])
    raw["slope"] = slope.to_numpy()
    rates = {}
    for t in fx:
        names = etfs[t]["rate"]
        s = f[names[0]]
        for extra in names[1:]:
            s = with_fallback(s, f[extra])
        rates[t] = asof_monthly(s, stt.dates, cfg["carry"]["lag_months"])
    for m, t in enumerate(stt.dates):
        j = me.get_loc(t)
        e = stt.elig[m]
        # trend: excess return over h months, minus the T-bill over the same days
        if j - max(horizons) >= 0:
            ex = []
            for h in horizons:
                a = me[j - h]
                ex.append((W.loc[t] / W.loc[a] - 1).to_numpy() - (rfw.loc[t] / rfw.loc[a] - 1))
                raw[f"excess_{h}m"][m] = np.where(e, ex[-1], np.nan)
            sg = st.trend_signal(np.vstack(ex))
            out["trend"][m] = np.where(e, sg, np.nan)
        # momentum: return over months t-11..t-1 (close of t-12 to close of t-1), over its volatility
        if j - look >= 0:
            a, b = me[j - look], me[j - skip]
            ret = (W.loc[b] / W.loc[a] - 1).to_numpy()
            win = R.loc[(R.index > a) & (R.index <= b)].to_numpy(dtype=float)
            vol = _nanstd(win, days)
            score = np.where(e & non_fx, ret / vol, np.nan)
            raw["mom_score"][m] = score
            out["mom"][m] = st.rank_legs(score, frac=cfg["momentum"]["frac"])
        # duration: IEF long if the 10-year yield is above the 3-month yield, else short
        i_ief = tickers.index(cfg["carry"]["duration_etf"])
        if e[i_ief] and np.isfinite(slope.iloc[m]):
            out["dur"][m, i_ief] = 1.0 if slope.iloc[m] > 0 else -1.0
        # currency carry: foreign 3-month rate minus the US rate; long top k, short bottom k
        carry = np.full(k, np.nan)
        for tk in fx:
            i = tickers.index(tk)
            if e[i]:
                carry[i] = rates[tk].iloc[m] - us.iloc[m]
        raw["carry"][m] = carry
        out["fx"][m] = st.rank_legs(carry, k=cfg["carry"]["fx_k"], min_assets=cfg["carry"]["fx_min"])
    return out


def sleeve_weights(sig: dict, sigma, cov, cfg) -> dict:
    """Weights of each sleeve at its target volatility, from one month's signal rows."""
    sv, days = cfg["sleeve_vol"], cfg["days_per_year"]
    w = {
        "trend": st.scale_to_vol(st.trend_weights(sig["trend"], sigma), cov, sv, days),
        "mom": st.scale_to_vol(st.leg_weights(sig["mom"], sigma), cov, sv, days),
    }
    parts = [
        st.scale_to_vol(st.signed_inverse_vol(sig["dur"], sigma), cov, sv, days),
        st.scale_to_vol(st.leg_weights(sig["fx"], sigma), cov, sv, days),
    ]
    parts = [p for p in parts if np.abs(p).sum() > 0]
    carry = np.mean(parts, axis=0) if parts else np.zeros(len(sigma))
    w["carry"] = st.scale_to_vol(carry, cov, sv, days)
    return w


def targets(sig: dict, stt: State, cfg: dict, kind="portfolio", cap=None, mix=None, longonly=False):
    """Target weights by trade date, and the share of months the gross cap bound.

    kind: "portfolio" (sleeves combined by `mix`, default 1/3 each, scaled to the portfolio
    volatility), a sleeve name (that sleeve alone at its own target), or "nosignal" (every
    eligible ETF long, weights 1/sigma, scaled to the portfolio volatility). Then the gross cap,
    then (optionally) shorts set to cash.
    """
    cap = cfg["gross_cap"] if cap is None else cap
    days, pv = cfg["days_per_year"], cfg["portfolio_vol"]
    out, bound = {}, []
    for m, td in enumerate(stt.trade):
        if pd.isna(td):
            continue
        e, sigma, cov = stt.elig[m], stt.sigma[m], stt.cov[m]
        row = {s: np.where(e, sig[s][m], np.nan) for s in SIGNALS}
        if kind == "nosignal":
            w = st.scale_to_vol(st.signed_inverse_vol(np.where(e, 1.0, np.nan), sigma), cov, pv, days)
        else:
            sw = sleeve_weights(row, sigma, cov, cfg)
            if kind == "portfolio":
                mx = mix[m] if mix is not None else np.full(len(SLEEVES), 1 / len(SLEEVES))
                w = st.scale_to_vol(sum(mx[n] * sw[s] for n, s in enumerate(SLEEVES)), cov, pv, days)
            else:
                w = sw[kind]
        w, b = st.cap_gross(w, cap)
        bound.append(b)
        out[td] = st.long_only(w) if longonly else w
    return out, float(np.mean(bound)) if bound else np.nan


def permute_rows(sig: dict, rows, rng) -> dict:
    """Placebo 1: each sleeve's signal rows permuted across the given months (one permutation
    per sleeve, the same for all its assets; duration and FX carry share the carry permutation)."""
    rows = np.asarray(rows)
    perm = {s: rows[rng.permutation(len(rows))] for s in SLEEVES}
    out = {}
    for name, a in sig.items():
        b = a.copy()
        b[rows] = a[perm[SLEEVE_OF[name]]]
        out[name] = b
    return out


def lag_rows(sig: dict, n=1) -> dict:
    """Placebo 3: every signal used n months late."""
    out = {}
    for name, a in sig.items():
        b = np.full_like(a, np.nan)
        b[n:] = a[:-n]
        out[name] = b
    return out


def change_rate(a: np.ndarray) -> float:
    """Share of (asset, month) pairs, with a signal in both months, where the signal changed."""
    both = np.isfinite(a[1:]) & np.isfinite(a[:-1])
    return float((a[1:][both] != a[:-1][both]).mean()) if both.any() else 0.0


def random_like(a: np.ndarray, rng) -> np.ndarray:
    """Placebo 4: random signals with the real signal's values and month-to-month change rate.

    Values are drawn from the signal's pooled distribution. Each month an asset keeps last
    month's random value, or with probability p draws a new one; p is set so the expected change
    rate equals the real one (a fresh draw repeats the old value with probability sum(pi^2)).
    """
    vals = a[np.isfinite(a)]
    if not len(vals):
        return a.copy()
    u, cnt = np.unique(vals, return_counts=True)
    pi = cnt / cnt.sum()
    same = float((pi**2).sum())
    p = min(1.0, change_rate(a) / (1 - same)) if same < 1 else 0.0
    out = np.full_like(a, np.nan)
    prev = np.full(a.shape[1], np.nan)
    for m in range(a.shape[0]):
        has = np.isfinite(a[m])
        draw = rng.choice(u, size=a.shape[1], p=pi)
        redraw = ~np.isfinite(prev) | (rng.random(a.shape[1]) < p)
        cur = np.where(redraw, draw, prev)
        out[m] = np.where(has, cur, np.nan)
        prev = np.where(has, cur, np.nan)
    return out
