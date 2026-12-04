#!/usr/bin/env python3
"""
Data checks for every raw CSV under data/raw/ (CI job "check_data").

For each file:
  1. it has `date` and `retrieved_at` columns, and every row has as many fields as the header;
  2. dates are YYYY-MM-DD and retrieved_at values are ISO times, never decreasing down the file
     (rows are only ever appended);
  3. no row appears twice;
  4. append-only against the base branch: the file on the base branch is an exact prefix of the
     file now (rows can be added, never edited, reordered or deleted). Skipped when the base
     branch is not available (for example a shallow clone).

Exit code 0 when all checks pass (also when there is no data yet), 1 otherwise.
Standard library only.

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

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw"
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def base_version(rel: str, base: str):
    """The file's bytes on the base branch, or None if the branch or the file is not there."""
    try:
        return subprocess.run(
            ["git", "show", f"{base}:{rel}"], cwd=REPO, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def check_file(path: Path, base: str | None) -> list[str]:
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
    errors = []
    for p in files:
        errors += check_file(p, a.base)
    for e in errors:
        print(e)
    print(f"check_data: {len(files)} raw file(s), {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
