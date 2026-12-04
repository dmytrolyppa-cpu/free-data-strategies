import numpy as np
import pandas as pd

from lib import sleeves as sl


def test_month_ends():
    cal = pd.to_datetime(["2026-01-29", "2026-01-30", "2026-02-02", "2026-02-27", "2026-03-02"])
    assert list(sl.month_ends(cal).strftime("%m-%d")) == ["01-30", "02-27", "03-02"]


def _sig():
    rng = np.random.default_rng(0)
    a = rng.choice([-1.0, 0.0, 1.0], size=(40, 5))
    a[:3, 0] = np.nan
    return {"trend": a, "mom": a.copy(), "dur": a.copy(), "fx": a.copy()}


def test_permute_rows_same_permutation_for_a_sleeve():
    sig = _sig()
    rows = np.arange(5, 40)
    out = sl.permute_rows(sig, rows, np.random.default_rng(1))
    assert np.array_equal(out["trend"][:5], sig["trend"][:5], equal_nan=True)  # rows outside untouched
    # whole rows move together, and duration and FX carry share the carry permutation
    src = [
        next(j for j in rows if np.array_equal(out["dur"][i], sig["dur"][j], equal_nan=True)) for i in rows
    ]
    assert all(
        np.array_equal(out["fx"][i], sig["fx"][j], equal_nan=True) for i, j in zip(rows, src, strict=True)
    )


def test_lag_rows():
    sig = _sig()
    out = sl.lag_rows(sig)
    assert np.isnan(out["mom"][0]).all()
    assert np.array_equal(out["mom"][1:], sig["mom"][:-1], equal_nan=True)


def test_random_like_matches_change_rate_and_values():
    rng = np.random.default_rng(2)
    a = np.where(rng.random((600, 20)) < 0.8, 1.0, -1.0)
    for m in range(1, 600):  # persistent signal: changes about 10% of the time
        keep = rng.random(20) < 0.9
        a[m] = np.where(keep, a[m - 1], a[m])
    a[:10, 3] = np.nan
    r = sl.random_like(a, np.random.default_rng(3))
    assert abs(sl.change_rate(r) - sl.change_rate(a)) < 0.02
    assert set(np.unique(r[np.isfinite(r)])) <= {-1.0, 1.0}
    assert np.isnan(r[:10, 3]).all() and np.isfinite(r[10:, 3]).all()
