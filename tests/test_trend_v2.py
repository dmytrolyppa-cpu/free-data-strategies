"""Portfolio v2 (prereg/portfolio_v2.md): settings, class weights, no-trade band, placebos, the
run-once guard, and point in time on the real data. No test computes a strategy return on real data."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from lib import backtest as bt
from lib import sleeves as sl
from lib import strategies as st
from lib import trend_v2 as tv
from lib.returns import tbill_daily

REPO = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((REPO / "configs" / "portfolio_v2.yaml").read_text())
UNIVERSE = yaml.safe_load((REPO / CFG["universe"]).read_text())
FRED = yaml.safe_load((REPO / "configs" / "fred.yaml").read_text())["series"]
HAS_DATA = (REPO / "data" / "raw" / "prices" / "etf_daily" / "SPY.csv").exists()


# --- settings fixed by the pre-registration -------------------------------------------------


def test_config_matches_prereg():
    assert CFG["target_vol"] == 0.08 and CFG["gross_cap"] == 1.5 and CFG["band"] == 0.0025
    assert CFG["vol_days"] == 126 and CFG["cov_days"] == 252 and CFG["eligibility_months"] == 13
    assert CFG["trend"]["horizons"] == [12]
    assert CFG["periods"]["development"] == {"first": "2005-01", "last": "2014-12"}
    assert CFG["periods"]["test"] == {"first": "2015-01", "last": "2026-11"}
    assert CFG["cost_bps"] == 10 and CFG["cost_bps_reported"] == [0, 25]
    assert CFG["benchmark"] == {"SPY": 0.6, "AGG": 0.4}
    assert CFG["placebo"]["seed"] == 20261207 and CFG["placebo"]["n"] == 200


def test_six_classes_of_32_etfs_without_shy_and_agg():
    cls = CFG["classes"]
    members = [t for ts in cls.values() for t in ts]
    assert len(cls) == 6 and len(members) == 32 and len(set(members)) == 32
    assert set(members) == set(UNIVERSE["etfs"]) - {"SHY", "AGG"}
    assert cls["treasury"] == ["IEF", "TLT", "TIP"] and cls["credit"] == ["LQD", "HYG", "EMB"]
    assert set(cls["us_equity"]) == {"SPY", "IWM"} | {f"XL{c}" for c in "BEFIKPUVY"}


def test_class_labels_and_override():
    tickers = ["SPY", "XLK", "SHY", "IEF"]
    lab = tv.class_labels(tickers, {"eq": ["SPY", "XLK"], "tsy": ["IEF"]})
    assert list(lab) == ["eq", "eq", "", "tsy"]
    lab7 = tv.class_labels(tickers, {"eq": ["SPY", "XLK"], "tsy": ["IEF"]}, {"sector": ["XLK"]})
    assert list(lab7) == ["eq", "sector", "", "tsy"]
    with pytest.raises(ValueError):
        tv.class_labels(tickers, {"eq": ["QQQ"]})


# --- weights ----------------------------------------------------------------------------------


def test_class_weights_formula_and_equal_risk_per_class():
    lab = np.array(["a", "a", "a", "b", "", "c"], dtype=object)
    s = np.array([1.0, -1.0, 1.0, 1.0, 1.0, -1.0])
    v = np.array([0.10, 0.20, 0.40, 0.05, 0.02, 0.08])
    w = tv.class_weights(s, v, lab)
    assert w[4] == 0  # not traded
    np.testing.assert_allclose(w[0], 1 / (0.10 * 3 * 3))
    np.testing.assert_allclose(w[5], -1 / (0.08 * 1 * 3))
    risk = {c: np.sum(np.abs(w[lab == c]) * v[lab == c]) for c in "abc"}
    np.testing.assert_allclose(list(risk.values()), [1 / 3] * 3)  # equal stand-alone risk


def test_class_weights_counts_zero_signals_and_skips_missing():
    lab = np.array(["a", "a", "b", "b"], dtype=object)
    s = np.array([1.0, 0.0, np.nan, 1.0])
    v = np.array([0.1, 0.1, 0.1, np.nan])
    w = tv.class_weights(s, v, lab)
    # class a: two ETFs (a zero signal counts in n_c); class b: none usable, so C = 1
    np.testing.assert_allclose(w, [1 / (0.1 * 2 * 1), 0, 0, 0])
    assert not tv.class_weights([np.nan] * 2, [0.1] * 2, ["a", "a"]).any()


def _stt(sig_rows, sigma, cov, elig=None):
    M, k = len(sig_rows), len(sigma)
    dates = pd.bdate_range("2010-01-29", periods=M, freq="BME")
    return sl.State(
        dates,
        dates + pd.offsets.BDay(1),
        np.ones((M, k), bool) if elig is None else elig,
        np.tile(sigma, (M, 1)),
        np.tile(cov, (M, 1, 1)),
    )


def test_targets_scale_cap_nosignal_and_eligibility():
    sigma = np.array([0.16, 0.16, 0.08, 0.08])
    cov = np.diag((sigma**2) / 252)
    lab = np.array(["eq", "eq", "tsy", "tsy"], dtype=object)
    sig = np.array([[1.0, -1.0, 1.0, 1.0], [1.0, 1.0, -1.0, 1.0]])
    elig = np.array([[True] * 4, [True, True, True, False]])
    cfg = {"target_vol": 0.08, "gross_cap": 1.5, "days_per_year": 252}
    tg, bound = tv.targets(sig, _stt(sig, sigma, cov, elig), cfg, lab)
    w0, w1 = list(tg.values())
    assert np.abs(w0).sum() <= 1.5 + 1e-12 and np.abs(w1).sum() <= 1.5 + 1e-12
    if np.abs(w0).sum() < 1.5 - 1e-9:
        np.testing.assert_allclose(st.ex_ante_vol(w0, cov), 0.08)
    assert w1[3] == 0  # not eligible: dropped
    big, b2 = tv.targets(sig, _stt(sig, sigma, cov), {**cfg, "target_vol": 0.5}, lab)
    assert b2 == 1.0 and all(np.isclose(np.abs(w).sum(), 1.5) for w in big.values())
    ns, _ = tv.targets(sig, _stt(sig, sigma, cov), cfg, lab, kind="nosignal")
    assert all((w > 0).all() for w in ns.values())
    lo, _ = tv.targets(sig, _stt(sig, sigma, cov), cfg, lab, longonly=True)
    assert all((w >= 0).all() for w in lo.values())
    assert np.isfinite(bound)


# --- no-trade band and per-asset P&L in the backtest -----------------------------------------


def _returns():
    idx = pd.bdate_range("2020-01-01", periods=6)
    r = pd.DataFrame({"A": [0.0, 0.01, 0.0, -0.02, 0.0, 0.0], "B": [0.0, -0.01, 0.0, 0.03, 0.0, 0.0]}, idx)
    return r, pd.Series(0.0, idx)


def test_band_keeps_small_changes_and_closes_zero_targets():
    r, rf = _returns()
    d = r.index
    tg = {d[0]: np.array([0.5, 0.3]), d[2]: np.array([0.502, 0.0]), d[4]: np.array([0.6, 0.0])}
    out = bt.simulate(tg, r, rf, cost_bps=0, band=0.0025)
    # day 2: A's change is inside the band (kept); B's zero target closes it
    after_day1 = 0.5 * 1.01 / (1 + 0.5 * 0.01 - 0.3 * 0.01)
    np.testing.assert_allclose(out["turnover"].iloc[2], 0.3 * 0.99 / (1 + 0.5 * 0.01 - 0.3 * 0.01))
    np.testing.assert_allclose(out["long"].iloc[2], after_day1)
    assert out["turnover"].iloc[4] > 0.05  # outside the band: trades


def test_band_zero_is_v1_behaviour():
    r, rf = _returns()
    d = r.index
    tg = {d[0]: np.array([0.5, -0.3]), d[3]: np.array([0.501, -0.3])}
    a = bt.simulate(tg, r, rf)
    b = bt.simulate(tg, r, rf, band=0.0)
    pd.testing.assert_frame_equal(a, b)
    assert a["turnover"].iloc[3] > 0


def test_asset_pnl_adds_up():
    r, rf = _returns()
    d = r.index
    out = bt.simulate(
        {d[0]: np.array([0.7, 0.6])}, r, rf, cost_bps=0, short_fee=0, borrow_spread=0, asset_pnl=True
    )
    np.testing.assert_allclose(out[["pnl_A", "pnl_B"]].sum(axis=1), out["ret"], atol=1e-15)


# --- placebos ---------------------------------------------------------------------------------


def test_permute_and_lag_rows():
    rng = np.random.default_rng(0)
    a = rng.choice([-1.0, 1.0], size=(30, 4))
    a[:2, 1] = np.nan
    rows = np.arange(5, 30)
    p = tv.permute_rows(a, rows, np.random.default_rng(1))
    assert np.array_equal(p[:5], a[:5], equal_nan=True)
    assert all(any(np.array_equal(p[i], a[j], equal_nan=True) for j in rows) for i in rows)
    lag = tv.lag_rows(a)
    assert np.isnan(lag[0]).all() and np.array_equal(lag[1:], a[:-1], equal_nan=True)


# --- the run-once guard -----------------------------------------------------------------------


def _script():
    spec = importlib.util.spec_from_file_location("pv2", REPO / "scripts" / "analysis" / "portfolio_v2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_test_period_runs_once(tmp_path):
    mod = _script()
    f = tmp_path / "trials.csv"
    assert not mod.already_tested(f)
    pd.DataFrame({"track": ["portfolio_v1", "portfolio_v2"], "run": ["development", "development"]}).to_csv(
        f, index=False
    )
    assert not mod.already_tested(f)
    pd.DataFrame({"track": ["portfolio_v2"], "run": ["test"]}).to_csv(f, index=False)
    assert mod.already_tested(f)


# --- real data: point in time and the shape of the book (no returns computed) -----------------

DATES = ["2006-03-31", "2008-09-30", "2011-08-31", "2014-11-28"]


def _cut(t):
    data = sl.load(UNIVERSE, end=t)
    m = t.to_period("M")
    fred = {}
    for name, s in data.fred.items():
        fred[name] = s[s.index < t] if FRED[name]["freq"] == "daily" else s[s.index.to_period("M") <= m - 2]
    data.fred = fred
    data.rf = tbill_daily(fred["DGS3MO"], data.returns.index)
    return data


def _state(data, dates):
    c = CFG
    return sl.state(data, dates, c["vol_days"], c["cov_days"], c["eligibility_months"], c["days_per_year"])


@pytest.fixture(scope="module")
def full():
    if not HAS_DATA:
        pytest.skip("raw data not present")
    data = sl.load(UNIVERSE, end="2014-12-31")
    dates = pd.DatetimeIndex(DATES)
    stt = _state(data, dates)
    raw = {}
    return data, stt, tv.trend_signals(data, stt, CFG["trend"]["horizons"], raw), raw


@pytest.mark.parametrize("i", range(len(DATES)))
def test_v2_signals_use_only_data_known_at_the_signal_date(full, i):
    _, stt_full, sig_full, raw_full = full
    t = pd.Timestamp(DATES[i])
    data = _cut(t)
    assert data.returns.index[-1] == t
    stt = _state(data, pd.DatetimeIndex([t]))
    raw = {}
    sig = tv.trend_signals(data, stt, CFG["trend"]["horizons"], raw)
    np.testing.assert_array_equal(stt.elig[0], stt_full.elig[i])
    np.testing.assert_allclose(stt.sigma[0], stt_full.sigma[i], rtol=1e-12, equal_nan=True)
    np.testing.assert_allclose(stt.cov[0], stt_full.cov[i], rtol=1e-12, equal_nan=True)
    np.testing.assert_array_equal(sig[0], sig_full[i])
    np.testing.assert_allclose(raw["excess_12m"][0], raw_full["excess_12m"][i], rtol=1e-12, equal_nan=True)


def test_development_book_shape(full):
    data, _, _, _ = full
    dates = sl.signal_dates(data, CFG["first_signal"], "2014-11")
    stt = _state(data, dates)
    sig = tv.trend_signals(data, stt, CFG["trend"]["horizons"])
    lab = tv.class_labels(data.tickers, CFG["classes"])
    tg, _ = tv.targets(sig, stt, CFG, lab)
    W = np.array(list(tg.values()))
    assert len(tg) == len(dates)
    assert (np.abs(W).sum(axis=1) <= CFG["gross_cap"] + 1e-12).all()
    i_shy, i_agg = data.tickers.index("SHY"), data.tickers.index("AGG")
    assert not W[:, [i_shy, i_agg]].any()
    traded = lab != ""
    n_cls = [len(set(lab[stt.elig[m] & traded])) for m in range(len(dates))]
    assert min(n_cls) >= 4 and n_cls[-1] == 6
    assert set(np.unique(sig[np.isfinite(sig)])) <= {-1.0, 0.0, 1.0}
