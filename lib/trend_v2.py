"""Portfolio v2 (prereg/portfolio_v2.md): one slow trend book with equal risk per asset class.

Reuses v1's data loading, signal dates and per-month state (eligibility, sigma, covariance) from
lib.sleeves, with v2's settings (sigma over 126 days). Timing is v1's: signals at the close of
the last trading day of month t, trades at the close of the next trading day.

Weights (prereg section 3): w_i = s_i / (sigma_i * n_c * C_t), where n_c is the number of
eligible ETFs of the ETF's class c and C_t the number of classes with at least one eligible ETF.
Risk here is stand-alone volatility, without correlations. The book is then scaled to the target
volatility with the 252-day covariance and capped at the gross limit (proportional shrink). The
no-trade band is applied in lib.backtest.simulate, against the drifted weights.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from lib import strategies as st
from lib.sleeves import Data, State, month_ends


def class_labels(tickers, classes: dict, override: dict | None = None) -> np.ndarray:
    """Class name per ticker ("" = not traded). `override` moves the listed tickers to new classes."""
    of = {t: c for c, ts in classes.items() for t in ts}
    for c, ts in (override or {}).items():
        for t in ts:
            of[t] = c
    unknown = set(of) - set(tickers)
    if unknown:
        raise ValueError(f"classes name tickers outside the universe: {sorted(unknown)}")
    return np.array([of.get(t, "") for t in tickers], dtype=object)


def trend_signals(data: Data, stt: State, horizons, raw: dict | None = None) -> np.ndarray:
    """Months x assets: mean of sign(e_h) over the horizons, e_h = total return over h months minus
    the T-bill over the same days. NaN where not eligible or before enough history.

    If `raw` is a dict, it is filled with e_h per horizon (for the point-in-time test).
    """
    me = month_ends(data.returns.index)
    W = data.wealth
    rfw = (1 + data.rf.fillna(0.0)).cumprod()
    M, k = len(stt.dates), len(data.tickers)
    out = np.full((M, k), np.nan)
    raw = {} if raw is None else raw
    for h in horizons:
        raw[f"excess_{h}m"] = np.full((M, k), np.nan)
    for m, t in enumerate(stt.dates):
        j = me.get_loc(t)
        if j - max(horizons) < 0:
            continue
        e = stt.elig[m]
        ex = []
        for h in horizons:
            a = me[j - h]
            ex.append((W.loc[t] / W.loc[a] - 1).to_numpy() - (rfw.loc[t] / rfw.loc[a] - 1))
            raw[f"excess_{h}m"][m] = np.where(e, ex[-1], np.nan)
        out[m] = np.where(e, st.trend_signal(np.vstack(ex)), np.nan)
    return out


def class_weights(signal, sigma, labels) -> np.ndarray:
    """w_i = s_i / (sigma_i * n_c * C): equal stand-alone risk per class, then per ETF in its class.

    An ETF counts in n_c when it is traded (label not ""), has a signal (0 counts) and a sigma > 0.
    """
    s, v = np.asarray(signal, dtype=float), np.asarray(sigma, dtype=float)
    lab = np.asarray(labels, dtype=object)
    ok = np.isfinite(s) & np.isfinite(v) & (v > 0) & (lab != "")
    w = np.zeros(len(s))
    if not ok.any():
        return w
    names, n_c = np.unique(lab[ok], return_counts=True)
    count = dict(zip(names, n_c, strict=True))
    n = np.array([count.get(c, 0) for c in lab])
    w[ok] = s[ok] / (v[ok] * n[ok] * len(names))
    return w


def targets(
    sig: np.ndarray,
    stt: State,
    cfg: dict,
    labels,
    kind="trend",
    target_vol=None,
    cap=None,
    longonly=False,
):
    """Target weights by trade date, and the share of months the gross cap bound.

    kind "trend": the signal matrix; "nosignal": every eligible traded ETF long (s = +1).
    Signals of ETFs not eligible in a month are dropped. Then volatility scaling, the gross cap
    and (optionally) shorts set to cash.
    """
    tv = cfg["target_vol"] if target_vol is None else target_vol
    cap = cfg["gross_cap"] if cap is None else cap
    days = cfg["days_per_year"]
    out, bound = {}, []
    for m, td in enumerate(stt.trade):
        if pd.isna(td):
            continue
        e = stt.elig[m]
        s = np.where(e, 1.0, np.nan) if kind == "nosignal" else np.where(e, sig[m], np.nan)
        w = st.scale_to_vol(class_weights(s, stt.sigma[m], labels), stt.cov[m], tv, days)
        w, b = st.cap_gross(w, cap)
        bound.append(b)
        out[td] = st.long_only(w) if longonly else w
    return out, float(np.mean(bound)) if bound else np.nan


def permute_rows(sig: np.ndarray, rows, rng) -> np.ndarray:
    """Placebo 1: the signal rows permuted across the given months (one permutation for all ETFs)."""
    rows = np.asarray(rows)
    out = sig.copy()
    out[rows] = sig[rows[rng.permutation(len(rows))]]
    return out


def lag_rows(sig: np.ndarray, n=1) -> np.ndarray:
    """Placebo 3: the signal used n months late."""
    out = np.full_like(sig, np.nan)
    out[n:] = sig[:-n]
    return out
