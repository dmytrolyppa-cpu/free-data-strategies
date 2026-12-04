import numpy as np
import pandas as pd
import pytest

from lib import backtest as bt

DAYS = pd.bdate_range("2026-01-05", periods=4)


def _run(weights, r, rf=0.0, **kw):
    returns = pd.DataFrame({"A": r}, index=DAYS)
    rfs = pd.Series(rf, index=DAYS)
    return bt.simulate({DAYS[0]: np.array([weights])}, returns, rfs, days=252, **kw)


def test_trade_at_close_then_earn_and_pay_costs():
    d = _run(1.0, [0.05, 0.01, 0.01, -0.02], cost_bps=10)
    # day 0: no position yet (the 5% is missed), cost 10 bps on turnover 1
    assert d["ret"].iloc[0] == pytest.approx(-0.001) and d["turnover"].iloc[0] == pytest.approx(1)
    np.testing.assert_allclose(d["ret"].iloc[1:], [0.01, 0.01, -0.02])


def test_borrowing_cost_on_leverage():
    rf = 0.0504 / 252
    d = _run(1.5, [0.0, 0.01, 0.0, 0.0], rf=rf, cost_bps=0, borrow_spread=0.0252)
    exp = 1.5 * 0.01 - 0.5 * (rf + 0.0252 / 252)
    assert d["ret"].iloc[1] == pytest.approx(exp)


def test_short_pays_fee_and_cash_earns_tbill():
    rf = 0.0252 / 252
    d = _run(-1.0, [0.0, 0.01, 0.0, 0.0], rf=rf, cost_bps=0, short_fee=0.0252)
    assert d["ret"].iloc[1] == pytest.approx(-0.01 + rf - 0.0252 / 252)
    port = -0.01 + rf - 0.0252 / 252
    assert d["short"].iloc[1] == pytest.approx(1.01 / (1 + port))  # the short grows with the price


def test_weights_drift_between_rebalances():
    returns = pd.DataFrame({"A": [0.0, 0.10, 0.0, 0.0], "B": [0.0, 0.0, 0.0, 0.0]}, index=DAYS)
    d = bt.simulate({DAYS[0]: np.array([0.5, 0.5])}, returns, pd.Series(0.0, index=DAYS), cost_bps=0)
    assert d["long"].iloc[1] == pytest.approx(1.0)
    # rebalancing back to 50/50 on day 2 trades |0.55/1.05 - 0.5| + |0.5/1.05 - 0.5|
    d2 = bt.simulate(
        {DAYS[0]: np.array([0.5, 0.5]), DAYS[2]: np.array([0.5, 0.5])},
        returns,
        pd.Series(0.0, index=DAYS),
        cost_bps=0,
    )
    assert d2["turnover"].iloc[2] == pytest.approx(2 * (0.55 / 1.05 - 0.5))


def test_monthly_sharpe_drawdown_worst12():
    daily = pd.Series([0.01, 0.01, -0.02], index=pd.to_datetime(["2026-01-30", "2026-02-02", "2026-02-03"]))
    m = bt.monthly(daily)
    np.testing.assert_allclose(m, [0.01, 1.01 * 0.98 - 1])
    assert bt.max_drawdown([0.1, -0.5, 0.2]) == pytest.approx(-0.5)
    assert bt.max_drawdown([-0.1]) == pytest.approx(-0.1)
    assert bt.sharpe([0.01, 0.03]) == pytest.approx(0.02 / np.std([0.01, 0.03], ddof=1) * np.sqrt(12))
    assert bt.worst_12m([0.0] * 11 + [-0.1, 0.05]) == pytest.approx(-0.1)
