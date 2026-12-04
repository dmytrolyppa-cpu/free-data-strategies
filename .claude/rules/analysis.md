---
paths:
  - "scripts/analysis/**"
  - "scripts/features/**"
  - "lib/**"
---

# Analysis code

- Check `prereg/` first: if the analysis has a pre-registration, follow its primary specification exactly; anything else is labelled exploratory.
- Signals use only data known at the signal date: prices up to that day's close; FRED and other macro series after their publication lag (set per series in `configs/`); the trade happens after the signal (next close by default). Write a test that recomputes signals from data cut at the as-of date.
- Walk forward: expanding or rolling windows, refit in time order, gap equal to the horizon, scaling and tuning on the training window only. Assert it in the code.
- Compare against strong baselines: the 60/40 benchmark, an equal-risk portfolio of the same assets without signals, and each sleeve on its own.
- Use `lib.stats` (bh, nw_t, dm_test, dm_loss, clark_west, oos_r2, qlike, mse_log) and `lib.vol` instead of new copies; add a test in `tests/` for any new helper.
- Call `lib.trials.log_trial` once per run with the number of variants compared.
- A test period marked "run once" is computed only behind an explicit flag (`--test`), never by default.
- Settings go in `configs/<name>.yaml`, not in the script. Outputs go to `data/processed/<name>/` with a `summary.md` and an `errors.txt`; one failing analysis must not stop the others.
- Costs on every trade (10 bps per side by default, 0 and 25 reported), financing cost on leverage, turnover, maximum drawdown and exposure in every strategy result.
