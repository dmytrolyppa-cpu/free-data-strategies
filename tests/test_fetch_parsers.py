"""Offline tests of the fetch parsers (no network)."""

import datetime as dt
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "fetch"))

import fetch_etfs  # noqa: E402
import fetch_fred  # noqa: E402

UTC = dt.timezone.utc


def _ts(y, m, d, hh=14, mm=30):
    return int(dt.datetime(y, m, d, hh, mm, tzinfo=UTC).timestamp())


def _payload():
    return {
        "chart": {
            "result": [
                {
                    "meta": {"exchangeTimezoneName": "America/New_York"},
                    "timestamp": [_ts(2026, 12, 1), _ts(2026, 12, 2), _ts(2026, 12, 3)],
                    "indicators": {
                        "quote": [
                            {
                                "open": [100.0, None, 102.0],
                                "high": [101.0, 103.0, 103.0],
                                "low": [99.0, 100.0, 101.0],
                                "close": [100.5, None, 102.5],
                                "volume": [10, 20, 30],
                            }
                        ]
                    },
                    "events": {
                        "dividends": {"1": {"amount": 1.25, "date": _ts(2026, 12, 1)}},
                        "splits": {"2": {"numerator": 2, "denominator": 1, "date": _ts(2026, 12, 3)}},
                    },
                }
            ]
        }
    }


def test_parse_chart_rows_and_events():
    now = dt.datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    rows, events = fetch_etfs.parse_chart(_payload(), "SPY", now)
    assert [r["date"] for r in rows] == ["2026-12-01", "2026-12-03"]  # missing close skipped
    assert rows[0]["close"] == 100.5 and rows[0]["ticker"] == "SPY"
    assert events == [
        {"date": "2026-12-01", "ticker": "SPY", "type": "div", "value": 1.25},
        {"date": "2026-12-03", "ticker": "SPY", "type": "split", "value": 2.0},
    ]


def test_parse_chart_skips_todays_bar_before_the_close():
    # 2026-12-03 15:00 New York = 20:00 UTC: the day's bar is not final yet
    now = dt.datetime(2026, 12, 3, 20, 0, tzinfo=UTC)
    rows, _ = fetch_etfs.parse_chart(_payload(), "SPY", now)
    assert [r["date"] for r in rows] == ["2026-12-01"]
    # after 16:30 New York it is stored
    later = dt.datetime(2026, 12, 3, 21, 45, tzinfo=UTC)
    rows, _ = fetch_etfs.parse_chart(_payload(), "SPY", later)
    assert rows[-1]["date"] == "2026-12-03"


def test_parse_chart_empty_result():
    with pytest.raises(ValueError):
        fetch_etfs.parse_chart({"chart": {"result": []}}, "XXX")


def test_parse_fred_csv():
    text = "observation_date,DGS10\n2026-11-27,4.10\n2026-11-28,.\n2026-12-01,4.12\n"
    rows = fetch_fred.parse_csv(text, "DGS10")
    assert rows == [
        {"date": "2026-11-27", "series": "DGS10", "value": "4.10"},
        {"date": "2026-12-01", "series": "DGS10", "value": "4.12"},
    ]


def test_parse_fred_rejects_bad_values():
    with pytest.raises(ValueError):
        fetch_fred.parse_csv("DATE,X\n2026-01-01,abc\n", "X")
    with pytest.raises(ValueError):
        fetch_fred.parse_csv("<html>error</html>", "X")
