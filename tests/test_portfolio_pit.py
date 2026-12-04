"""Point in time for portfolio v1: signals recomputed from data cut at the signal date must equal
the signals computed from all the data (prereg section 3; RESEARCH_PROTOCOL rule 5).

The cut keeps closes and dividends up to the signal date, daily FRED values dated before it, and
monthly OECD values for months up to two months before. If any signal looked further ahead, the
full-data version would differ.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from lib import sleeves as sl
from lib.returns import tbill_daily

REPO = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((REPO / "configs" / "portfolio_v1.yaml").read_text())
UNIVERSE = yaml.safe_load((REPO / CFG["universe"]).read_text())
FRED = yaml.safe_load((REPO / "configs" / "fred.yaml").read_text())["series"]
DATES = ["2006-03-31", "2008-09-30", "2011-08-31", "2014-11-28"]

if not (REPO / "data" / "raw" / "prices" / "etf_daily" / "SPY.csv").exists():
    pytest.skip("raw data not present", allow_module_level=True)


@pytest.fixture(scope="module")
def full():
    data = sl.load(UNIVERSE)
    dates = pd.DatetimeIndex(DATES)
    stt = sl.state(data, dates)
    raw = {}
    return dates, stt, sl.signals(data, stt, UNIVERSE, CFG, raw), raw


def cut(t):
    data = sl.load(UNIVERSE, end=t)
    m = t.to_period("M")
    fred = {}
    for name, s in data.fred.items():
        if FRED[name]["freq"] == "daily":
            fred[name] = s[s.index < t]
        else:
            fred[name] = s[s.index.to_period("M") <= m - 2]
    data.fred = fred
    data.rf = tbill_daily(fred["DGS3MO"], data.returns.index)
    return data


@pytest.mark.parametrize("i", range(len(DATES)))
def test_signals_use_only_data_known_at_the_signal_date(full, i):
    dates, stt_full, sig_full, raw_full = full
    t = dates[i]
    data = cut(t)
    assert data.returns.index[-1] == t
    stt = sl.state(data, pd.DatetimeIndex([t]))
    raw = {}
    sig = sl.signals(data, stt, UNIVERSE, CFG, raw)
    np.testing.assert_array_equal(stt.elig[0], stt_full.elig[i])
    np.testing.assert_allclose(stt.sigma[0], stt_full.sigma[i], rtol=1e-12, equal_nan=True)
    np.testing.assert_allclose(stt.cov[0], stt_full.cov[i], rtol=1e-12, equal_nan=True)
    for name in sl.SIGNALS:
        np.testing.assert_array_equal(sig[name][0], sig_full[name][i], err_msg=name)
    # the continuous inputs too: rank and sign signals rarely change, so they can hide a lag error
    for name in raw_full:
        np.testing.assert_allclose(raw[name][0], raw_full[name][i], rtol=1e-12, equal_nan=True, err_msg=name)


def test_signals_are_not_empty(full):
    _, stt, sig, raw = full
    assert np.isfinite(sig["trend"]).sum(axis=1).min() >= 15
    assert (sig["mom"] == 1).sum(axis=1).min() >= 5
    assert np.isfinite(sig["dur"]).sum(axis=1).min() == 1
    assert (np.nan_to_num(sig["fx"]) != 0).sum(axis=1)[1:].min() == 4  # 4 legs once FX carry runs
    assert np.isfinite(raw["slope"]).all() and np.isfinite(raw["carry"][1:]).sum(axis=1).min() >= 4
