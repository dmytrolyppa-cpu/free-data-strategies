#!/usr/bin/env python3
"""
Data checks for every raw CSV under data/raw/ (CI job "check_data").

For each file:
  1. it has `date` and `retrieved_at` columns, and every row has as many fields as the header;
  2. dates are YYYY-MM-DD and retrieved_at values are ISO times, never decreasing down the file
     (rows are only ever appended);
  3. no row appears twice;
  4. values: prices (open, high, low, close) and FRED values are numbers, prices are positive,
     high >= low; events have type div or split and a positive value. A row wrong at the source
     can be excused in configs/validation.yaml (file, date, key, reason);
  5. append-only against the base branch: the file on the base branch is an exact prefix of the
     file now (rows can be added, never edited, reordered or deleted). Skipped when the base
     branch is not available (for example a shallow clone).

Exit code 0 when all checks pass (also when there is no data yet), 1 otherwise.
Standard library and pyyaml (configs/validation.yaml).

Usage: python3 scripts/validate/check_data.py [--base origin/main]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw"
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALIDATION = REPO / "configs" / "validation.yaml"
PRICE_COLS = ("open", "high", "low", "close")


def excused() -> set:
    """(file, date, key) triples listed in configs/validation.yaml, each with a reason."""
    if not VALIDATION.exists():
        return set()
    items = (yaml.safe_load(VALIDATION.read_text()) or {}).get("excused") or []
    for it in items:
        if not it.get("reason"):
            raise ValueError(f"configs/validation.yaml: entry without a reason: {it}")
    return {(it["file"], str(it["date"]), str(it["key"])) for it in items}


def _num(x):
    try:
        return float(x)
    except ValueError:
        return None


def value_errors(rel: str, header: list, row: list, n: int) -> list[str]:
    """Value checks for the known column layouts; other files pass."""
    rec = dict(zip(header, row, strict=True))
    out = []
    for c in PRICE_COLS:
        if c in rec and rec[c] != "":
            v = _num(rec[c])
            if v is None or v <= 0:
                out.append(f"{rel}:{n}: {c} '{rec[c]}' is not a positive number")
    if "close" in rec and rec["close"] == "":
        out.append(f"{rel}:{n}: close is missing")
    hi, lo = _num(rec.get("high", "") or "x"), _num(rec.get("low", "") or "x")
    if hi is not None and lo is not None and hi < lo:
        out.append(f"{rel}:{n}: high {hi} below low {lo}")
    if "type" in rec:
        if rec["type"] not in ("div", "split"):
            out.append(f"{rel}:{n}: event type '{rec['type']}' is not div or split")
        v = _num(rec.get("value", ""))
        if v is None or v <= 0:
            out.append(f"{rel}:{n}: event value '{rec.get('value')}' is not a positive number")
    elif "series" in rec and "value" in rec and _num(rec["value"]) is None:
        out.append(f"{rel}:{n}: value '{rec['value']}' is not a number")
    return out


def base_version(rel: str, base: str):
    """The file's bytes on the base branch, or None if the branch or the file is not there."""
    try:
        return subprocess.run(
            ["git", "show", f"{base}:{rel}"], cwd=REPO, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def check_file(path: Path, base: str | None, skip: set | None = None) -> list[str]:
    rel = path.relative_to(REPO).as_posix()
    errors = []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    if not rows:
        return [f"{rel}: empty file (a raw file starts with its header)"]
    header, body = rows[0], rows[1:]
    for col in ("date", "retrieved_at"):
        if col not in header:
            errors.append(f"{rel}: no '{col}' column")
    if errors:
        return errors
    i_date, i_ret = header.index("date"), header.index("retrieved_at")
    key_col = next((c for c in ("ticker", "series") if c in header), None)
    file_rel = path.relative_to(RAW).as_posix() if path.is_relative_to(RAW) else rel
    skip = skip or set()
    seen, last_ret = set(), ""
    for n, r in enumerate(body, start=2):
        if len(r) != len(header):
            errors.append(f"{rel}:{n}: {len(r)} fields, header has {len(header)}")
            continue
        if not DATE.match(r[i_date]):
            errors.append(f"{rel}:{n}: date '{r[i_date]}' is not YYYY-MM-DD")
        try:
            dt.datetime.fromisoformat(r[i_ret])
        except ValueError:
            errors.append(f"{rel}:{n}: retrieved_at '{r[i_ret]}' is not an ISO time")
        if r[i_ret] < last_ret:
            errors.append(f"{rel}:{n}: retrieved_at goes backwards (rows must only be appended)")
        last_ret = max(last_ret, r[i_ret])
        t = tuple(r)
        if t in seen:
            errors.append(f"{rel}:{n}: duplicate row")
        seen.add(t)
        key = r[header.index(key_col)] if key_col else ""
        if (file_rel, r[i_date], key) not in skip:
            errors += value_errors(rel, header, r, n)
        if len(errors) > 20:
            errors.append(f"{rel}: more errors not shown")
            break
    if base:
        old = base_version(rel, base)
        if old is not None and not path.read_bytes().startswith(old):
            errors.append(f"{rel}: not append-only against {base} (existing rows were changed or removed)")
    return errors


def main():
    ap = argparse.ArgumentParser(description="Check the raw data files.")
    ap.add_argument("--base", default="origin/main", help="branch the append-only check compares with")
    a = ap.parse_args()
    files = sorted(RAW.rglob("*.csv"))
    errors, skip = [], excused()
    for p in files:
        errors += check_file(p, a.base, skip)
    for e in errors:
        print(e)
    print(f"check_data: {len(files)} raw file(s), {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
