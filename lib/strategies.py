"""Sleeve rules of portfolio v1 (prereg/portfolio_v1.md, section 3), as pure functions.

Arrays are aligned to one fixed ticker order. NaN means "not in the sleeve this month" (not
eligible, or no signal); weights are 0 there. A signal is a number per asset:
- trend: (sign(e_1) + sign(e_3) + sign(e_12)) / 3, one of -1, -1/3, 1/3, 1;
- legs (momentum, currency carry): +1 long leg, -1 short leg, 0 neither;
- duration: +1 or -1 on IEF.
Weights are fractions of net asset value (NAV); positive long, negative short.
"""

from __future__ import annotations

import numpy as np


def trend_signal(excess) -> np.ndarray:
    """Mean of the signs of excess returns over several horizons (rows: horizons, cols: assets).

    NaN where any horizon is missing.
    """
    e = np.atleast_2d(np.asarray(excess, dtype=float))
    s = np.sign(e).mean(axis=0)
    s[np.isnan(e).any(axis=0)] = np.nan
    return s


def trend_weights(signal, sigma) -> np.ndarray:
    """w_i = s_i / sigma_i / N, N = number of assets with a signal and a volatility."""
    s, v = np.asarray(signal, dtype=float), np.asarray(sigma, dtype=float)
    ok = np.isfinite(s) & np.isfinite(v) & (v > 0)
    w = np.zeros(len(s))
    if ok.any():
        w[ok] = s[ok] / v[ok] / ok.sum()
    return w


def rank_legs(score, frac=1 / 3, k=None, min_assets=3) -> np.ndarray:
    """+1 for the top k scores, -1 for the bottom k, 0 for the rest, NaN where no score.

    k = floor(n * frac) unless given; with fewer than `min_assets` scores (or k < 1) every
    score gets 0. Ties are broken by ticker order (stable sort).
    """
    x = np.asarray(score, dtype=float)
    out = np.full(len(x), np.nan)
    ok = np.flatnonzero(np.isfinite(x))
    n = len(ok)
    out[ok] = 0.0
    k = int(np.floor(n * frac)) if k is None else min(int(k), n // 2)
    if n < min_assets or k < 1:
        return out
    order = ok[np.argsort(-x[ok], kind="stable")]
    out[order[:k]] = 1.0
    out[order[-k:]] = -1.0
    return out


def leg_weights(signal, sigma) -> np.ndarray:
    """Inside each leg, weights proportional to 1/sigma; the long leg sums to +1, the short to -1."""
    s, v = np.asarray(signal, dtype=float), np.asarray(sigma, dtype=float)
    ok = np.isfinite(s) & np.isfinite(v) & (v > 0)
    w = np.zeros(len(s))
    for side in (1.0, -1.0):
        m = ok & (s == side)
        if m.any():
            inv = 1.0 / v[m]
            w[m] = side * inv / inv.sum()
    return w


def signed_inverse_vol(signal, sigma) -> np.ndarray:
    """w_i = sign_i / sigma_i (duration part of the carry sleeve; no-signal baseline with s = 1)."""
    s, v = np.asarray(signal, dtype=float), np.asarray(sigma, dtype=float)
    ok = np.isfinite(s) & np.isfinite(v) & (v > 0)
    w = np.zeros(len(s))
    w[ok] = s[ok] / v[ok]
    return w


def ex_ante_vol(w, cov, days=252) -> float:
    """Annualised volatility of weights w under a daily covariance matrix (NaN entries ignored)."""
    w = np.asarray(w, dtype=float)
    m = w != 0
    if not m.any():
        return 0.0
    c = np.nan_to_num(np.asarray(cov, dtype=float)[np.ix_(m, m)])
    v = float(w[m] @ c @ w[m]) * days
    return float(np.sqrt(v)) if v > 0 else 0.0


def scale_to_vol(w, cov, target, days=252) -> np.ndarray:
    """Weights scaled so their ex-ante annual volatility equals `target` (zeros stay zeros)."""
    w = np.asarray(w, dtype=float)
    vol = ex_ante_vol(w, cov, days)
    return w * (target / vol) if vol > 0 else np.zeros(len(w))


def cap_gross(w, cap) -> tuple[np.ndarray, bool]:
    """Shrink all weights in proportion if gross exposure (sum of |w|) exceeds `cap`."""
    w = np.asarray(w, dtype=float)
    g = np.abs(w).sum()
    if g > cap:
        return w * (cap / g), True
    return w.copy(), False


def long_only(w) -> np.ndarray:
    """Every short becomes cash."""
    return np.clip(np.asarray(w, dtype=float), 0.0, None)
