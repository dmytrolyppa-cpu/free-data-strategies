import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_data", REPO / "scripts" / "validate" / "check_data.py")
check_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_data)

HEADER = "date,ticker,close,retrieved_at\n"


def _write(tmp_path, text, monkeypatch):
    monkeypatch.setattr(check_data, "REPO", tmp_path)
    p = tmp_path / "data" / "raw" / "x.csv"
    p.parent.mkdir(parents=True)
    p.write_text(text)
    return p


def test_good_file_passes(tmp_path, monkeypatch):
    p = _write(
        tmp_path,
        HEADER
        + "2026-01-02,SPY,500,2026-01-03T00:00:00+00:00\n"
        + "2026-01-05,SPY,501,2026-01-06T00:00:00+00:00\n",
        monkeypatch,
    )
    assert check_data.check_file(p, None) == []


def test_bad_rows_are_reported(tmp_path, monkeypatch):
    row = "2026-01-02,SPY,500,2026-01-03T00:00:00+00:00\n"
    p = _write(tmp_path, HEADER + row + row + "02/01/2026,SPY,1,2026-01-01T00:00:00+00:00\n", monkeypatch)
    errs = " ".join(check_data.check_file(p, None))
    assert "duplicate row" in errs
    assert "not YYYY-MM-DD" in errs
    assert "goes backwards" in errs


def test_missing_columns(tmp_path, monkeypatch):
    p = _write(tmp_path, "ticker,close\nSPY,1\n", monkeypatch)
    assert len(check_data.check_file(p, None)) == 2


def test_append_only_against_base(tmp_path, monkeypatch):
    old = HEADER + "2026-01-02,SPY,500,2026-01-03T00:00:00+00:00\n"
    p = _write(tmp_path, old + "2026-01-05,SPY,501,2026-01-06T00:00:00+00:00\n", monkeypatch)
    monkeypatch.setattr(check_data, "base_version", lambda rel, base: old.encode())
    assert check_data.check_file(p, "origin/main") == []
    p.write_text(old.replace("500", "499") + "2026-01-05,SPY,501,2026-01-06T00:00:00+00:00\n")
    assert any("not append-only" in e for e in check_data.check_file(p, "origin/main"))
