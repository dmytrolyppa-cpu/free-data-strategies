"""Checks that the repository's working rules are still in place."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def test_env_is_git_ignored():
    lines = (REPO / ".gitignore").read_text().splitlines()
    assert ".env" in lines


def test_claude_md_stays_short():
    # Claude Code's docs advise keeping a CLAUDE.md under about 200 lines.
    assert len((REPO / "CLAUDE.md").read_text().splitlines()) < 200


def test_refresh_waits_before_watching_checks():
    # Without the pause, `gh pr checks --watch` can find no check yet and the merge is skipped.
    script = REPO / "scripts" / "refresh_daily.sh"
    if not script.exists():
        return
    text = script.read_text()
    assert "sleep 30" in text[: text.index("gh pr checks")]


def test_raw_data_is_protected_from_claude():
    settings = (REPO / ".claude" / "settings.json").read_text()
    assert "Edit(/data/raw/**)" in settings and "Read(/.env)" in settings
