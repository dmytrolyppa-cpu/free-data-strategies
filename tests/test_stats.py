import numpy as np
import pandas as pd
import pytest

from lib.data import latest
from lib.stats import bh, clark_west, dm_test, mse_log, nw_lags, nw_t, oos_r2, qlike


def test_bh_known_values():
    # Benjamini and Hochberg's procedure by hand: p * m / rank, then running minimum from the top.
    p = [0.01, 0.04, 0.03, 0.20]
    expected = [0.04, 0.0533333, 0.0533333, 0.20]
    np.testing.assert_allclose(bh(p), expected, rtol=1e-6)


def test_bh_keeps_missing_and_caps_at_one():
    out = bh([np.nan, 0.9, 0.95])
    assert np.isnan(out[0])
    assert np.all(out[1:] <= 1)


def test_bh_empty():
    assert len(bh([])) == 0


def test_nw_lags_rule_of_thumb():
    assert nw_lags(100) == 4
    assert nw_lags(142) == 4
    assert nw_lags(520) == 5


def test_nw_t_with_no_lags_is_plain_t():
    rng = np.random.default_rng(0)
    x = rng.normal(0.1, 1.0, 200)
    t, n = nw_t(x, 0)
    plain = x.mean() / (x.std(ddof=0) / np.sqrt(len(x)))
    assert n == 200
    assert t == pytest.approx(plain)


def test_nw_t_short_series_is_nan():
    t, n = nw_t([1.0, 2.0, 3.0], 1)
    assert np.isnan(t) and n == 3


def test_dm_better_model_gives_small_p():
    rng = np.random.default_rng(1)
    e_bench = rng.normal(0, 2.0, 300)
    e_model = rng.normal(0, 1.0, 300)
    stat, p = dm_test(e_model, e_bench)
    assert stat < 0 and p < 0.01


def test_clark_west_detects_real_predictor():
    rng = np.random.default_rng(2)
    x = rng.normal(size=400)
    y = 0.3 * x + rng.normal(size=400)
    t, p = clark_west(y, 0.3 * x, np.zeros_like(y))
    assert t > 2 and p < 0.05


def test_oos_r2_perfect_and_benchmark():
    y = np.array([1.0, -1.0, 2.0])
    assert oos_r2(y, y, np.zeros(3)) == pytest.approx(1.0)
    assert oos_r2(y, np.zeros(3), np.zeros(3)) == pytest.approx(0.0)


def test_qlike_zero_at_truth_and_positive_elsewhere():
    v = np.array([0.04, 0.09])
    np.testing.assert_allclose(qlike(v, v), 0.0, atol=1e-12)
    assert np.all(qlike(v, v * 1.5) > 0)
    assert np.all(qlike(v, v / 1.5) > 0)


def test_mse_log():
    assert mse_log(0.2, 0.2) == pytest.approx(0.0)
    assert mse_log(0.2, 0.1) == pytest.approx(np.log(2) ** 2)


def test_latest_keeps_newest_version():
    df = pd.DataFrame(
        {
            "date": ["2026-01-02", "2026-01-02", "2026-01-05"],
            "ticker": ["NUE", "NUE", "NUE"],
            "adj_close": ["100", "99", "101"],
            "retrieved_at": ["2026-01-02T23:40:00Z", "2026-02-10T23:40:00Z", "2026-01-05T23:40:00Z"],
        }
    )
    out = latest(df, ["date", "ticker"]).set_index("date")
    assert out.loc["2026-01-02", "adj_close"] == "99"
    assert len(out) == 2


def test_ols_alpha_nw_matches_hand_computation():
    from lib.stats import ols_alpha_nw

    rng = np.random.default_rng(0)
    x = rng.normal(0, 0.04, 120)
    y = 0.002 + 0.5 * x + rng.normal(0, 0.01, 120)
    r = ols_alpha_nw(y, x, lags=0)
    b = np.polyfit(x, y, 1)
    assert r["alpha"] == pytest.approx(b[1]) and r["beta"] == pytest.approx(b[0])
    # lags = 0 is White's HC0 covariance
    X = np.column_stack([np.ones(120), x])
    e = y - X @ np.array([b[1], b[0]])
    inv = np.linalg.inv(X.T @ X)
    v = inv @ (X.T * e**2) @ X @ inv
    assert r["se"] == pytest.approx(np.sqrt(v[0, 0]))
    assert r["p"] == pytest.approx(1 - __import__("scipy").stats.norm.cdf(r["t"]))
    r3 = ols_alpha_nw(y, x, lags=3)
    assert r3["alpha"] == pytest.approx(r["alpha"]) and r3["se"] != r["se"]


def test_deflated_sharpe_falls_with_more_trials():
    from lib.stats import deflated_sharpe

    rng = np.random.default_rng(1)
    r = rng.normal(0.01, 0.03, 144)
    one = deflated_sharpe(r, 1, 0.0)
    many = deflated_sharpe(r, 50, 0.01)
    assert 0.5 < one <= 1 and many < one
