import numpy as np
import pandas as pd

from lib.pit import asof_daily, asof_monthly, with_fallback
from lib.returns import tbill_daily, total_returns, wealth


def _s(values, dates):
    return pd.Series(values, index=pd.to_datetime(dates))


def test_asof_daily_uses_the_previous_day():
    s = _s([1.0, 2.0, np.nan, 4.0], ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08"])
    out = asof_daily(s, pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-08", "2026-01-09"]))
    # on the 5th nothing is known yet; on the 8th the 7th is missing so the 6th is used
    assert np.isnan(out.iloc[0])
    assert list(out.iloc[1:]) == [1.0, 2.0, 4.0]


def test_asof_monthly_two_month_lag():
    s = _s([1.0, 2.0, 3.0], ["2026-01-01", "2026-02-01", "2026-03-01"])
    out = asof_monthly(s, pd.to_datetime(["2026-02-27", "2026-03-31", "2026-04-01", "2026-06-30"]), 2)
    assert np.isnan(out.iloc[0])  # in February, December is the latest usable month
    assert list(out.iloc[1:]) == [1.0, 2.0, 3.0]


def test_with_fallback_fills_only_missing_months():
    p = _s([1.0, np.nan], ["2026-01-01", "2026-02-01"])
    f = _s([9.0, 8.0, 7.0], ["2026-01-01", "2026-02-01", "2026-03-01"])
    assert list(with_fallback(p, f)) == [1.0, 8.0, 7.0]


def test_total_returns_with_dividend_and_missing_bar():
    cal = pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08"])
    close = pd.DataFrame({"A": [100.0, 99.0, np.nan, 101.0]}, index=cal)
    # a dividend of 2 going ex on the 6th; a dividend dated on a Sunday moves to the Monday
    divs = pd.DataFrame({"A": [2.0, 0.5]}, index=pd.to_datetime(["2026-01-06", "2026-01-04"]))
    r = total_returns(close, divs, cal)["A"]
    assert np.isnan(r.iloc[0])
    np.testing.assert_allclose(r.iloc[1:], [(99 + 2) / 100 - 1, 0.0, 101 / 99 - 1])


def test_wealth_starts_at_one_on_the_first_close():
    cal = pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-07"])
    r = pd.DataFrame({"A": [np.nan, np.nan, 0.1], "B": [np.nan, 0.1, -0.1]}, index=cal)
    w = wealth(r)
    assert np.isnan(w.loc["2026-01-05", "A"]) and w.loc["2026-01-06", "A"] == 1.0
    np.testing.assert_allclose(w["B"], [1.0, 1.1, 0.99])


def test_tbill_daily_known_before_the_day():
    y = _s([5.04, 2.52], ["2026-01-05", "2026-01-06"])
    out = tbill_daily(y, pd.to_datetime(["2026-01-06", "2026-01-07"]), days=252)
    np.testing.assert_allclose(out, [0.0504 / 252, 0.0252 / 252])
