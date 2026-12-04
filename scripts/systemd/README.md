# Daily refresh timer

`fds-refresh.timer` runs `scripts/refresh_daily.sh` on weekdays at 23:47 (laptop time), ten
minutes after the steel-share-price refresh. The script fetches ETF prices and events (Yahoo)
and FRED rates, runs `check_data`, opens a PR with the new raw data and merges it only if the
GitHub checks pass. It stops on a dirty working tree.

Install (once):
```bash
mkdir -p ~/.config/systemd/user
cp scripts/systemd/fds-refresh.service scripts/systemd/fds-refresh.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now fds-refresh.timer
loginctl enable-linger "$USER"   # run even when not logged in (already set for steel-refresh)
```
Check: `systemctl --user list-timers fds-refresh.timer`; last run: `journalctl --user -u fds-refresh.service --since today`.
