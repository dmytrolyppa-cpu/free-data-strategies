import numpy as np
import pytest

from lib import strategies as st

N = np.nan


def test_trend_signal_values_and_missing():
    e = [[0.01, -0.02, 0.03, N], [0.02, -0.01, -0.01, 0.1], [0.05, 0.01, -0.02, 0.1]]
    np.testing.assert_allclose(st.trend_signal(e), [1, -1 / 3, -1 / 3, N])


def test_trend_weights_divide_by_count_and_sigma():
    w = st.trend_weights([1, -1 / 3, N, 1], [0.1, 0.2, 0.1, N])
    np.testing.assert_allclose(w, [1 / 0.1 / 2, -1 / 3 / 0.2 / 2, 0, 0])


def test_rank_legs_thirds_and_ties():
    s = st.rank_legs([5, 1, 3, N, 4, 2, 0])
    # 6 scores, k = 2: top 5 and 4, bottom 1 and 0
    assert list(np.nan_to_num(s, nan=9)) == [1, -1, 0, 9, 1, 0, -1]
    tie = st.rank_legs([1.0, 1.0, 1.0], k=1)
    assert list(tie) == [1, 0, -1]  # stable order breaks ties


def test_rank_legs_too_few_assets():
    out = st.rank_legs([0.1, 0.2, 0.3], k=2, min_assets=4)
    assert list(out) == [0, 0, 0]
    one = st.rank_legs([0.1, N], frac=1 / 3)
    assert one[0] == 0 and np.isnan(one[1])


def test_leg_weights_each_leg_sums_to_one():
    w = st.leg_weights([1, 1, -1, 0, N], [0.1, 0.2, 0.3, 0.1, 0.1])
    assert w[:2].sum() == pytest.approx(1) and w[2] == pytest.approx(-1)
    assert w[0] == pytest.approx(2 * w[1]) and w[3] == 0 and w[4] == 0


def test_scale_to_vol_and_zero_book():
    cov = np.diag([0.01**2, 0.02**2])  # daily
    w = st.scale_to_vol([1.0, 0.0], cov, 0.10, days=252)
    assert st.ex_ante_vol(w, cov, 252) == pytest.approx(0.10)
    assert w[0] == pytest.approx(0.10 / (0.01 * np.sqrt(252)))
    assert not st.scale_to_vol([0.0, 0.0], cov, 0.1).any()


def test_cap_gross_and_long_only():
    w, bound = st.cap_gross([1.0, -1.0, 0.5], 1.5)
    assert bound and np.abs(w).sum() == pytest.approx(1.5) and w[0] == pytest.approx(0.6)
    w2, b2 = st.cap_gross([0.5, -0.5], 1.5)
    assert not b2 and list(w2) == [0.5, -0.5]
    assert list(st.long_only([0.3, -0.2])) == [0.3, 0.0]
