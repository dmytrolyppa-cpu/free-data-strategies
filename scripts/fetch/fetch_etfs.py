#!/usr/bin/env python3
"""
Append daily ETF bars and dividend/split events from Yahoo (configs/universe.yaml).

Writes data/raw/prices/etf_daily/<TICKER>.csv (one file per ticker) and
data/raw/prices/etf_events.csv (append-only), and
regenerates data/MANIFEST.md.

- close is split-adjusted, not dividend-adjusted. Total returns are built later from close and
  the dividends, so a new dividend does not restate the stored history (Yahoo's adj_close would).
- A bar for today is stored only after 16:30 New York time, so no partial day is stored.
- If a split appears in the fetched window, that ticker's full history is fetched again: the
  split restates Yahoo's past closes, and the latest stored version must be consistent.

Usage (from the repo root):
  python3 scripts/fetch/fetch_etfs.py            # the last 45 days (daily refresh)
  python3 scripts/fetch/fetch_etfs.py --full     # all history from configs/universe.yaml

Exit code: 0 all fetched, 2 some failed (the rest are still appended), 3 more than 30% failed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from common import (
    ETF_COLUMNS,
    ETF_DIR,
    ETF_KEY,
    EVENT_COLUMNS,
    EVENT_FILE,
    EVENT_KEY,
    append_rows,
    http_get,
    now_utc,
    too_many_failures,
    write_manifest,
)

REPO = Path(__file__).resolve().parents[2]
NY = ZoneInfo("America/New_York")
CLOSE_DONE = dt.time(16, 30)
PAUSE_SECONDS = 0.5


def chart_url(symbol: str, start: dt.date) -> str:
    p1 = int(dt.datetime.combine(start, dt.time(), dt.timezone.utc).timestamp())
    p2 = int(dt.datetime.now(dt.timezone.utc).timestamp())
    q = urllib.parse.urlencode({"period1": p1, "period2": p2, "interval": "1d", "events": "div|split"})
    return f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{q}"


def parse_chart(payload: dict, symbol: str, now: dt.datetime | None = None):
    """Rows (bars) and events from one chart response. Pure; `now` is a timezone-aware time."""
    results = payload["chart"]["result"]
    if not results:
        raise ValueError("empty result (symbol may be wrong)")
    r = results[0]
    tz = ZoneInfo(r.get("meta", {}).get("exchangeTimezoneName") or "America/New_York")
    now_local = (now or dt.datetime.now(dt.timezone.utc)).astimezone(tz)
    q = r["indicators"]["quote"][0]

    def at(name, i):
        v = q.get(name) or []
        return v[i] if i < len(v) else None

    rows = []
    for i, ts in enumerate(r.get("timestamp") or []):
        close = at("close", i)
        if close is None:
            continue
        day = dt.datetime.fromtimestamp(ts, dt.timezone.utc).astimezone(tz).date()
        if day > now_local.date() or (day == now_local.date() and now_local.time() < CLOSE_DONE):
            continue  # today's bar before the close is final: not stored
        rows.append(
            {
                "date": day.isoformat(),
                "ticker": symbol,
                "open": at("open", i),
                "high": at("high", i),
                "low": at("low", i),
                "close": close,
                "volume": at("volume", i),
            }
        )
    events = []
    ev = r.get("events") or {}
    for d in (ev.get("dividends") or {}).values():
        day = dt.datetime.fromtimestamp(d["date"], dt.timezone.utc).astimezone(tz).date()
        events.append({"date": day.isoformat(), "ticker": symbol, "type": "div", "value": d["amount"]})
    for s in (ev.get("splits") or {}).values():
        day = dt.datetime.fromtimestamp(s["date"], dt.timezone.utc).astimezone(tz).date()
        events.append(
            {
                "date": day.isoformat(),
                "ticker": symbol,
                "type": "split",
                "value": s["numerator"] / s["denominator"],
            }
        )
    return rows, sorted(events, key=lambda e: (e["date"], e["type"]))


def fetch(symbol: str, start: dt.date):
    rows, events = parse_chart(json.loads(http_get(chart_url(symbol, start))), symbol)
    start_s = start.isoformat()
    return [x for x in rows if x["date"] >= start_s], [e for e in events if e["date"] >= start_s]


def main():
    ap = argparse.ArgumentParser(description="Append ETF bars and events from Yahoo.")
    ap.add_argument("--full", action="store_true", help="fetch all history from history_start")
    ap.add_argument("--days", type=int, default=45, help="days back for the daily refresh")
    a = ap.parse_args()
    cfg = yaml.safe_load((REPO / "configs" / "universe.yaml").read_text())
    tickers = list(cfg["etfs"])
    full_start = dt.date.fromisoformat(cfg["history_start"])
    start = full_start if a.full else dt.date.today() - dt.timedelta(days=a.days)

    retrieved_at = now_utc()
    failures = []
    for t in tickers:
        try:
            rows, events = fetch(t, start)
            note = ""
            if not a.full and any(e["type"] == "split" for e in events):
                rows, events = fetch(t, full_start)  # a split restates past closes
                note = "  (split: full history fetched again)"
            if not rows:
                raise ValueError("no closing prices returned")
            n = append_rows(ETF_DIR / f"{t}.csv", ETF_COLUMNS, ETF_KEY, rows, retrieved_at)
            m = append_rows(EVENT_FILE, EVENT_COLUMNS, EVENT_KEY, events, retrieved_at)
            print(
                f"ok    {t:5s} bars {len(rows):5d} new {n:5d}  events {len(events):4d} new {m:4d}"
                f"  {rows[0]['date']} to {rows[-1]['date']}{note}"
            )
        except Exception as e:  # noqa: BLE001  one ticker must not stop the others
            failures.append(t)
            print(f"FAIL  {t:5s} {type(e).__name__}: {e}", file=sys.stderr)
        time.sleep(PAUSE_SECONDS)

    write_manifest()
    if too_many_failures(len(failures), len(tickers)):
        print(
            f"{len(failures)} of {len(tickers)} failed, run treated as failed: {', '.join(failures)}",
            file=sys.stderr,
        )
        return 3
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
