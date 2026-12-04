#!/usr/bin/env python3
"""
Append FRED series (configs/fred.yaml) to data/raw/rates/fred.csv (append-only).

Each series is fetched in full from FRED's CSV endpoint (no key); append_rows stores only new
observations and revised values. date = observation date. When a value may be used is set by
the lag in configs/fred.yaml, applied in the analysis, not here.

Usage (from the repo root): python3 scripts/fetch/fetch_fred.py
Exit code: 0 all fetched, 2 some failed (the rest are still appended), 3 more than 30% failed.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import yaml
from common import (
    FRED_COLUMNS,
    FRED_FILE,
    FRED_KEY,
    append_rows,
    http_get,
    now_utc,
    too_many_failures,
    write_manifest,
)

REPO = Path(__file__).resolve().parents[2]
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def parse_csv(text: str, series: str):
    """Rows from FRED's CSV (header: date column, then the series). Missing values ('.') are skipped."""
    lines = [x for x in text.splitlines() if x.strip()]
    if not lines or "," not in lines[0]:
        raise ValueError("unexpected response (no CSV header)")
    rows = []
    for line in lines[1:]:
        day, value = line.split(",", 1)
        value = value.strip()
        if value in ("", "."):
            continue
        float(value)  # raises on anything that is not a number
        rows.append({"date": day.strip(), "series": series, "value": value})
    if not rows:
        raise ValueError("no observations")
    return rows


def main():
    cfg = yaml.safe_load((REPO / "configs" / "fred.yaml").read_text())
    names = list(cfg["series"])
    retrieved_at = now_utc()
    failures = []
    for s in names:
        try:
            rows = parse_csv(http_get(URL.format(s)).decode("utf-8"), s)
            n = append_rows(FRED_FILE, FRED_COLUMNS, FRED_KEY, rows, retrieved_at)
            print(f"ok    {s:18s} {len(rows):6d} obs  new {n:6d}  {rows[0]['date']} to {rows[-1]['date']}")
        except Exception as e:  # noqa: BLE001  one series must not stop the others
            failures.append(s)
            print(f"FAIL  {s:18s} {type(e).__name__}", file=sys.stderr)
        time.sleep(0.5)
    write_manifest()
    if too_many_failures(len(failures), len(names)):
        print(f"{len(failures)} of {len(names)} failed: {', '.join(failures)}", file=sys.stderr)
        return 3
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
