"""Daily backtest of target weights with costs and financing, and monthly summaries.

Accounting (prereg/portfolio_v1.md, "Costs and financing"):
- weights are fractions of NAV; between rebalances they drift with the assets' returns;
- on a trade date the day's return is earned by the old positions, then the book moves to the
  target at that day's close, paying cost_bps per side on sum |w_new - w_drifted|;
- cash 1 - (sum of longs) earns the T-bill; if negative it is borrowed at T-bill + borrow_spread;
- short proceeds earn nothing, and shorts pay short_fee a year on their absolute weight.

Optional no-trade band (portfolio v2): on a trade date an asset whose target is non-zero and
within `band` of its drifted weight keeps the drifted weight (no trade); a zero target always
closes the position. band=0 (the default, used by v1) trades every asset to its target.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def simulate(
    targets: dict,
    returns: pd.DataFrame,
    rf: pd.Series,
    cost_bps=10.0,
    borrow_spread=0.015,
    short_fee=0.01,
    days=252,
    start=None,
    end=None,
    band=0.0,
    asset_pnl=False,
) -> pd.DataFrame:
    """Daily net returns of a book that trades to `targets` {trade date: weight array} at the close.

    `returns` columns fix the asset order of the weight arrays. Returns per day: ret (net), cost,
    turnover (on trade days), gross, long and short exposure after the day's trade. With
    `asset_pnl`, also one column per asset: its gross P&L that day (weight x return, as a
    fraction of NAV), for return contributions.
    """
    r_all = returns.loc[start:end]
    dates = r_all.index
    R = np.nan_to_num(r_all.to_numpy(dtype=float))
    RF = rf.reindex(dates).ffill().fillna(0.0).to_numpy()
    k = R.shape[1]
    w = np.zeros(k)
    out = np.zeros((len(dates), 6))
    pnl = np.zeros((len(dates), k)) if asset_pnl else None
    tgt = {pd.Timestamp(d): np.asarray(v, dtype=float) for d, v in targets.items()}
    for i, day in enumerate(dates):
        r = R[i]
        long_ = w[w > 0].sum()
        short = -w[w < 0].sum()
        cash = 1.0 - long_
        fin = RF[i] * cash if cash >= 0 else (RF[i] + borrow_spread / days) * cash
        port = float(w @ r) + fin - short * short_fee / days
        if asset_pnl:
            pnl[i] = w * r
        if 1 + port <= 0:
            raise ValueError(f"NAV wiped out on {day.date()}")
        w = w * (1 + r) / (1 + port)
        cost = turnover = 0.0
        if day in tgt:
            new = tgt[day]
            if new.shape != (k,) or not np.isfinite(new).all():
                raise ValueError(f"bad target weights on {day.date()}")
            if band > 0:
                new = np.where((new != 0) & (np.abs(new - w) < band), w, new)
            turnover = float(np.abs(new - w).sum())
            cost = turnover * cost_bps / 1e4
            w = new.copy()
        out[i] = [
            (1 + port) * (1 - cost) - 1,
            cost,
            turnover,
            np.abs(w).sum(),
            w[w > 0].sum(),
            -w[w < 0].sum(),
        ]
    df = pd.DataFrame(out, index=dates, columns=["ret", "cost", "turnover", "gross", "long", "short"])
    if asset_pnl:
        df = df.join(pd.DataFrame(pnl, index=dates, columns=[f"pnl_{c}" for c in r_all.columns]))
    return df


def monthly(daily: pd.Series) -> pd.Series:
    """Compound daily returns to calendar months (PeriodIndex)."""
    return (1 + daily).groupby(daily.index.to_period("M")).prod() - 1


def sharpe(excess_monthly) -> float:
    """Annualised Sharpe ratio of monthly excess returns."""
    x = np.asarray(excess_monthly, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 2 or np.std(x, ddof=1) == 0:
        return np.nan
    return float(np.mean(x) / np.std(x, ddof=1) * np.sqrt(12))


def max_drawdown(monthly_returns) -> float:
    """Deepest fall of month-end NAV from its running peak (the start, 1.0, counts as a peak)."""
    r = np.nan_to_num(np.asarray(monthly_returns, dtype=float))
    nav = np.concatenate([[1.0], np.cumprod(1 + r)])
    return float((nav / np.maximum.accumulate(nav) - 1).min())


def worst_12m(monthly_returns) -> float:
    """Worst compounded return over any 12 consecutive months."""
    r = pd.Series(np.asarray(monthly_returns, dtype=float))
    if len(r) < 12:
        return np.nan
    return float(((1 + r).rolling(12).apply(np.prod, raw=True) - 1).min())
