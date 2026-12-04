---
paths:
  - "scripts/fetch/**"
  - "scripts/validate/**"
  - "scripts/refresh_daily.sh"
  - "configs/validation.yaml"
---

# Fetchers, validation and the refresh

- Write raw data only through `append_rows` in `scripts/fetch/common.py`: a row is appended when its key is new or its values changed, with `retrieved_at`. Never rewrite or sort a raw file.
- Use `http_get` from `common.py` (retries with backoff for HTTP 429, 5xx and network errors). Exit codes: 0 all fetched, 2 some failed (the rest still appended), 3 more than 30% failed.
- Never print, log or store keys, cookies, crumbs or URLs that contain them. Error messages show the series name and the status code only.
- Do not imitate a browser to get past a site's bot detection or consent page. If a source refuses scripted access, report it and stop using it.
- Date each value by when it became known in the source's own time zone; record publication lags in `configs/`.
- A new raw file gets a description in `SOURCE_NOTES` (common.py) and checks in `scripts/validate/check_data.py` in the same PR.
- A refresh script must stay safe to run unattended: it stops on a dirty tree, never force-pushes, waits `sleep 30` before `gh pr checks --watch`, and merges only when the checks pass.
