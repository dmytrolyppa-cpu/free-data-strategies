"""
Shared helpers for the fetch scripts.

Raw files are append-only. append_rows() adds a row only when its key is new or
its values differ from the latest stored version. Every appended row carries the
retrieved_at time, so a restated value (for example a new adj_close after a
dividend) is stored as a new version rather than overwriting the old one. Readers
take the latest retrieved_at per key.

Standard library only.
"""

import csv
import datetime as dt
import hashlib
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (free-data-strategies/0.1)"
TIMEOUT = 40

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw"
MANIFEST = REPO / "data" / "MANIFEST.md"
ENV_FILE = REPO / ".env"


def load_env_file(path=ENV_FILE):
    """
    Read KEY=VALUE lines from the git-ignored .env file into os.environ.
    A variable that is already set in the environment keeps its value.
    Values are never printed.
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_env_file()

RETRIES = 3  # extra attempts after the first, for transient errors only
BACKOFF_SECONDS = 2  # waits 2s, 4s, 8s between attempts

# A run where more than 30% of a source's series fail is treated as failed.
MIN_SUCCESS_SHARE = 0.7


def _is_transient(exc):
    """Rate limits (429), server errors (5xx) and network errors are retried. Other 4xx are not."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError))


def http_get(url, headers=None):
    """GET with retries. headers replaces the default User-Agent (the SEC needs its own)."""
    if headers is None:
        headers = {} if "stlouisfed.org" in url else {"User-Agent": UA}
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.read()
        except Exception as exc:
            if attempt == RETRIES or not _is_transient(exc):
                raise
            wait = BACKOFF_SECONDS * 2**attempt
            print(
                f"  retry {attempt + 1}/{RETRIES} in {wait}s after {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
            time.sleep(wait)


def too_many_failures(failed, total):
    """True when so many series failed that the run should count as failed."""
    return total > 0 and failed / total > 1 - MIN_SUCCESS_SHARE


def now_utc():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def append_rows(path, columns, key, rows, retrieved_at, ignore=()):
    """
    Append rows that are new or changed since their latest stored version.

    rows: iterable of dicts that hold every column except retrieved_at.
    ignore: columns stored but not compared (for example the snapshot date of a value that
    is saved only when it changes).
    Returns the number of rows appended.
    """
    value_cols = [c for c in columns if c not in key and c != "retrieved_at"]
    compare_cols = [c for c in value_cols if c not in ignore]

    latest = {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                k = tuple(r[c] for c in key)
                prev = latest.get(k)
                if prev is None or r["retrieved_at"] >= prev["retrieved_at"]:
                    latest[k] = r

    to_write = []
    for r in rows:
        k = tuple(str(r[c]) for c in key)
        vals = {c: ("" if r.get(c) is None else str(r[c])) for c in value_cols}
        prev = latest.get(k)
        if prev is not None and all(prev[c] == vals[c] for c in compare_cols):
            continue
        out = {**vals, **{c: str(r[c]) for c in key}, "retrieved_at": retrieved_at}
        to_write.append(out)
        latest[k] = out

    new_file = not path.exists()
    if not to_write and not new_file:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        if new_file:
            w.writeheader()
        w.writerows(to_write)
    return len(to_write)


# Raw files and their keys.
ETF_DIR = RAW / "prices" / "etf_daily"  # one file per ticker: etf_daily/<TICKER>.csv
ETF_COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume", "retrieved_at"]
ETF_KEY = ["date", "ticker"]
EVENT_FILE = RAW / "prices" / "etf_events.csv"
EVENT_COLUMNS = ["date", "ticker", "type", "value", "retrieved_at"]
EVENT_KEY = ["date", "ticker", "type"]
FRED_FILE = RAW / "rates" / "fred.csv"
FRED_COLUMNS = ["date", "series", "value", "retrieved_at"]
FRED_KEY = ["date", "series"]

# One line per raw file: source, terms, and what "date" means. Add one with each new file.
SOURCE_NOTES = {
    "prices/etf_daily/<TICKER>.csv": (
        "Yahoo Finance chart endpoint (unofficial, no key). Daily open, high, low, close and volume "
        "for the ETFs in configs/universe.yaml. close is split-adjusted, not dividend-adjusted; "
        "total returns combine it with etf_events.csv. date = trading day in New York; a bar is "
        "stored only after 16:30 New York time on its day."
    ),
    "prices/etf_events.csv": (
        "Yahoo Finance chart endpoint, events=div|split. type 'div': cash dividend per share "
        "(split-adjusted) on its ex-date; type 'split': ratio of new to old shares on its date. "
        "When a split appears, the ticker's full price history is fetched again, so its latest "
        "stored version is adjusted consistently."
    ),
    "rates/fred.csv": (
        "FRED CSV endpoint (no key): series in configs/fred.yaml. date = observation date; when "
        "each value may be used is set by the lag in configs/fred.yaml. Revisions are stored as "
        "new versions."
    ),
}


def _file_stats(path):
    """Row count, date range, last retrieval and SHA-256 of one raw CSV, plus per-key coverage."""
    per_key, dates, last_retrieved, rows = {}, [], "", 0
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        key_col = next((c for c in ("ticker", "series", "symbol") if c in cols), None)
        for r in reader:
            rows += 1
            d = r.get("date", "")
            dates.append(d)
            last_retrieved = max(last_retrieved, r.get("retrieved_at", ""))
            if key_col:
                info = per_key.setdefault(r[key_col], {"rows": 0, "first": d, "last": d})
                info["rows"] += 1
                info["first"] = min(info["first"], d)
                info["last"] = max(info["last"], d)
    return {
        "rows": rows,
        "first": min(dates) if dates else "",
        "last": max(dates) if dates else "",
        "last_retrieved": last_retrieved,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "key_col": key_col,
        "per_key": per_key,
    }


def write_manifest():
    """Regenerate data/MANIFEST.md from every CSV under data/raw/."""
    out = [
        "# Data manifest",
        "",
        f"Generated {now_utc()} by `scripts/fetch/`. Do not edit by hand.",
        "",
        "## Files",
        "",
        "| File | Rows | Date range | Last retrieved (UTC) | SHA-256 |",
        "|---|---|---|---|---|",
    ]
    details = []
    for path in sorted(RAW.rglob("*.csv")):
        rel = path.relative_to(RAW).as_posix()
        st = _file_stats(path)
        out.append(
            f"| {rel} | {st['rows']} | {st['first']} to {st['last']} | "
            f"{st['last_retrieved'] or '-'} | `{st['sha256'][:16]}...` |"
        )
        details.append((rel, st))
    out += ["", "## Sources", ""]
    out += [f"- **{rel}**: {desc}" for rel, desc in SOURCE_NOTES.items()] or ["- (none yet)"]
    for rel, st in details:
        if not st["per_key"]:
            continue
        k = st["key_col"]
        out += ["", f"## Coverage: {rel}", "", f"| {k} | Rows | First | Last |", "|---|---|---|---|"]
        for key in sorted(st["per_key"]):
            i = st["per_key"][key]
            out.append(f"| {key} | {i['rows']} | {i['first']} | {i['last']} |")
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text("\n".join(out) + "\n", encoding="utf-8")
