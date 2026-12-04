#!/usr/bin/env bash
# Daily refresh: fetch, validate, then open a PR with the new raw data and merge it if the
# GitHub checks (check_data, tests) pass.
# Usage: bash scripts/refresh_daily.sh (run by the systemd user timer fds-refresh.timer;
# see scripts/systemd/README.md)
set -euo pipefail

REPO="/home/dmytro/free-data-strategies"
cd "$REPO"
source .venv/bin/activate

if [[ -n "$(git status --porcelain)" ]]; then
  echo "STOP: working tree not clean; commit or stash first" >&2
  exit 1
fi

git checkout main
git pull --ff-only origin main
BRANCH="refresh/$(date +%F)"
git checkout -B "$BRANCH" main

# Stops the run. The branch is left as it is so you can inspect it.
fail() {
  echo "STOP: $1" >&2
  echo "Branch $BRANCH left in place. Discard with: git checkout main && git branch -D $BRANCH" >&2
  exit 1
}

# Exit 0 ok, 2 partial (continue), 3 too many failures (stop).
run_fetch() {
  local name="$1"; shift
  local rc=0
  set +e
  "$@"
  rc=$?
  set -e
  if [[ $rc -eq 3 ]]; then fail "$name: more than 30% failed"; fi
  if [[ $rc -eq 2 ]]; then echo "WARN: $name partial failure (exit 2), continuing"; fi
}

run_fetch fetch_etfs python3 scripts/fetch/fetch_etfs.py
run_fetch fetch_fred python3 scripts/fetch/fetch_fred.py

python3 scripts/validate/check_data.py || fail "check_data failed (see the lines above)"

# Only new raw rows count. The manifest is regenerated on every run (its timestamp changes),
# so a manifest-only change is discarded rather than committed.
if git diff --quiet -- data/raw && \
   [[ -z "$(git ls-files --others --exclude-standard data/raw)" ]]; then
  echo "No new data. Nothing to commit."
  git checkout -q -- data/MANIFEST.md
  git checkout -q main
  git branch -D "$BRANCH"
  exit 0
fi

git add data/raw data/MANIFEST.md
git commit -m "Refresh data $(date +%F)"
git push -u origin "$BRANCH"

gh pr create --base main --head "$BRANCH" \
  --title "Refresh data $(date +%F)" \
  --body "Automated daily refresh (ETF prices and events from Yahoo, FRED rates). check_data passed locally."

# Merge only if GitHub reports the checks as passing. If none are reported, do not merge.
# Wait first: right after the PR opens no check has started, and --watch would return at once.
sleep 30
if gh pr checks "$BRANCH" --watch --fail-fast; then
  gh pr merge "$BRANCH" --squash --delete-branch
  git checkout -q main
  git pull --ff-only origin main
  echo "Merged refresh for $(date +%F)."
else
  echo "PR left open: checks failed or none reported. Review it on GitHub." >&2
  git checkout -q main
  exit 1
fi
