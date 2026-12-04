#!/usr/bin/env python3
"""
Portfolio v1: trend, cross-asset momentum and carry sleeves on 34 ETFs against 60/40
(prereg/portfolio_v1.md, configs/portfolio_v1.yaml).

Default: the development period 2005-01 to 2014-12; all data after 2014-12-31 is cut before
anything is computed. `--test`: the test period 2015-01 to 2026-10, run once.

Outputs in data/processed/portfolio_v1/<period>/: summary.md, monthly.csv (net monthly returns
of every variant, the benchmark and the T-bill), weights.csv (primary target weights by trade
date), errors.txt. One row in experiments/trials.csv.

Usage: python3 scripts/analysis/portfolio_v1.py [--test]
"""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from lib import backtest as bt  # noqa: E402
from lib import sleeves as sl  # noqa: E402
from lib.stats import bh, deflated_sharpe, ols_alpha_nw  # noqa: E402
from lib.trials import TRIALS, log_trial  # noqa: E402

CFG_PATH = REPO / "configs" / "portfolio_v1.yaml"
TRACK = "portfolio_v1"


def fmt(df: pd.DataFrame, digits=3) -> str:
    """Markdown table without extra packages."""

    def cell(v):
        if isinstance(v, (float, np.floating)):
            return "" if not np.isfinite(v) else f"{v:.{digits}f}"
        return str(v)

    cols = [df.index.name or ""] + [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for idx, row in df.iterrows():
        lines.append("| " + " | ".join([str(idx)] + [cell(v) for v in row]) + " |")
    return "\n".join(lines)


def months_in(index: pd.PeriodIndex, first, last, drop_year=None):
    m = (index >= pd.Period(first, "M")) & (index <= pd.Period(last, "M"))
    if drop_year:
        m &= index.year != int(drop_year)
    return m


class Run:
    """Everything for one period: data, states, signals, simulations and their monthly results."""

    def __init__(self, cfg, universe, period):
        self.cfg, self.universe = cfg, universe
        self.first, self.last = cfg["periods"][period]["first"], cfg["periods"][period]["last"]
        self.end = pd.Period(self.last, "M").end_time.normalize()
        self.data = sl.load(universe, self.end, days=cfg["days_per_year"])
        self.dates = sl.signal_dates(self.data, cfg["first_signal"], self.last)
        self.stt = self.make_state(cfg["vol_days"])
        self.sig = sl.signals(self.data, self.stt, universe, cfg)
        start_sig = pd.Period(self.first, "M") - 1
        self.rows = np.flatnonzero(self.dates.to_period("M") >= start_sig)
        self.start = self.stt.trade[self.rows[0]]
        rf = self.data.rf.loc[self.start : self.end].fillna(0.0)
        self.rf_m = bt.monthly(rf)
        self.eval = months_in(self.rf_m.index, self.first, self.last)
        self.months = self.rf_m.index[self.eval]
        w = np.array([cfg["benchmark"].get(t, 0.0) for t in self.data.tickers])
        bench_t = {td: w for td in self.stt.trade if not pd.isna(td)}
        self.bench = self.simulate(bench_t)
        self.bench_ex = self.excess(self.bench)

    def make_state(self, vol_days):
        c = self.cfg
        return sl.state(
            self.data, self.dates, vol_days, c["cov_days"], c["eligibility_months"], c["days_per_year"]
        )

    def simulate(self, targets, cost=None, start=None):
        c = self.cfg
        return bt.simulate(
            targets,
            self.data.returns,
            self.data.rf,
            cost_bps=c["cost_bps"] if cost is None else cost,
            borrow_spread=c["borrow_spread"],
            short_fee=c["short_fee"],
            days=c["days_per_year"],
            start=start or self.start,
            end=self.end,
        )

    def net(self, daily):
        return bt.monthly(daily["ret"]).reindex(self.months)

    def excess(self, daily):
        return self.net(daily) - self.rf_m.reindex(self.months)

    def alpha(self, ex, mask=None):
        b = self.bench_ex
        if mask is not None:
            ex, b = ex[mask], b[mask]
        return ols_alpha_nw(ex.to_numpy(), b.to_numpy(), self.cfg["alpha_nw_lags"])

    def metrics(self, daily, ex=None, bound=np.nan):
        net = self.net(daily) if daily is not None else ex + self.rf_m.reindex(self.months)
        ex = self.excess(daily) if ex is None else ex
        a = self.alpha(ex)
        yrs = len(self.months) / 12
        row = {
            "ann_return": (1 + net).prod() ** (1 / yrs) - 1,
            "vol": ex.std(ddof=1) * np.sqrt(12),
            "sharpe": bt.sharpe(ex),
            "alpha_ann": a["alpha"] * 12,
            "alpha_t": a["t"],
            "alpha_p": a["p"],
            "beta": a["beta"],
            "max_dd": bt.max_drawdown(net),
            "worst_12m": bt.worst_12m(net),
        }
        if daily is not None:
            d = daily[daily.index.to_period("M").isin(self.months)]
            row.update(
                turnover_yr=d["turnover"].sum() / yrs,
                cost_yr=d["cost"].sum() / yrs,
                gross_avg=d["gross"].mean(),
                gross_max=d["gross"].max(),
                cap_binds=bound,
            )
        return row


def placebo_alphas(run: Run, make_sig, n, rng):
    out = []
    for _ in range(n):
        tg, _ = sl.targets(make_sig(rng), run.stt, run.cfg)
        out.append(run.alpha(run.excess(run.simulate(tg)))["alpha"] * 12)
    return np.array(out)


def inverse_vol_mix(run: Run, sleeve_daily: dict):
    """Exploratory: sleeves weighted by 1 / trailing realised volatility (equal until enough history)."""
    c = run.cfg["robustness"]["inverse_vol_sleeves"]
    rets = pd.DataFrame({s: sleeve_daily[s]["ret"] for s in sl.SLEEVES})
    mix = np.full((len(run.dates), len(sl.SLEEVES)), 1 / len(sl.SLEEVES))
    for m, t in enumerate(run.dates):
        win = rets.loc[:t].tail(c["window"])
        if len(win) >= c["min_days"]:
            inv = 1 / win.std(ddof=1).to_numpy()
            if np.isfinite(inv).all() and inv.sum() > 0:
                mix[m] = inv / inv.sum()
    return mix


def data_checks(run: Run) -> str:
    d = run.data
    r = d.returns
    lines = ["## Data checks", ""]
    lines.append(
        f"- Calendar: {len(r)} trading days, {r.index[0].date()} to {r.index[-1].date()} "
        f"(SPY's dates; data cut at {run.end.date()})."
    )
    big = (r.abs() > 0.25).sum()
    big = big[big > 0]
    lines.append(f"- Daily returns beyond ±25%: {dict(big) if len(big) else 'none'}.")
    spy = (1 + r["SPY"].loc["2008"]).prod() - 1
    agg = (1 + r["AGG"].loc["2008"]).prod() - 1
    lines.append(
        f"- Known years: SPY 2008 total return {spy:.1%} (published about -37%), "
        f"AGG 2008 {agg:.1%} (about +8%)."
    )
    gaps = {t: int(r[t].loc[d.first[t] :].iloc[1:].isna().sum()) for t in d.tickers}
    gaps = {t: g for t, g in gaps.items() if g}
    lines.append(f"- Missing returns after each ETF's first close: {gaps or 'none'}.")
    lines.append(
        f"- T-bill: daily rate known for {int(d.rf.loc[run.start :].notna().mean() * 100)}% of days; "
        f"mean yield {d.rf.loc[run.start :].mean() * 252:.2%} a year."
    )
    n_el = pd.Series(run.stt.elig.sum(axis=1), index=run.dates.year)
    per_year = n_el.groupby(level=0).agg(["min", "max"])
    lines.append(
        "- Eligible ETFs by year (min-max): "
        + ", ".join(f"{y} {a}-{b}" for y, (a, b) in per_year.iterrows())
        + "."
    )
    fx_rows = np.isfinite(run.sig["fx"]).any(axis=1) & (np.nansum(np.abs(run.sig["fx"]), axis=1) > 0)
    first_fx = run.dates[fx_rows][0].date() if fx_rows.any() else "never"
    lines.append(f"- First signal date with the FX carry part active: {first_fx}.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Portfolio v1 backtest.")
    ap.add_argument("--test", action="store_true", help="run the test period 2015-01 to 2026-10 (once)")
    a = ap.parse_args()
    period = "test" if a.test else "development"
    cfg_text = CFG_PATH.read_text()
    cfg = yaml.safe_load(cfg_text)
    universe = yaml.safe_load((REPO / cfg["universe"]).read_text())
    out_dir = REPO / "data" / "processed" / TRACK / period
    out_dir.mkdir(parents=True, exist_ok=True)
    errors = []

    run = Run(cfg, universe, period)
    assert run.end <= pd.Timestamp("2014-12-31") or a.test, "development must not read test-period data"
    assert run.data.returns.index[-1] <= run.end

    results, monthly_out, n_variants = {}, {}, 0

    def record(name, daily=None, ex=None, bound=np.nan):
        nonlocal n_variants
        results[name] = run.metrics(daily, ex, bound)
        ex = run.excess(daily) if ex is None else ex
        monthly_out[name] = ex + run.rf_m.reindex(run.months)
        n_variants += 1
        return ex

    # primary
    tg, bound = sl.targets(run.sig, run.stt, cfg)
    primary_daily = run.simulate(tg)
    primary_ex = record("portfolio", primary_daily, bound=bound)
    results["60/40"] = run.metrics(run.bench)
    monthly_out["60/40"] = run.net(run.bench)
    pd.DataFrame({td.date(): w for td, w in tg.items()}, index=run.data.tickers).T.to_csv(
        out_dir / "weights.csv", float_format="%.5f"
    )

    # baselines, sleeves, secondary and exploratory variants; one failure must not stop the rest
    sleeve_daily = {}

    def section(name, fn):
        try:
            fn()
        except Exception:  # noqa: BLE001
            errors.append(f"{name}:\n{traceback.format_exc()}")

    def nosignal():
        t, b = sl.targets(run.sig, run.stt, cfg, kind="nosignal")
        record("no-signal equal risk", run.simulate(t), bound=b)

    def sleeves():
        for s in sl.SLEEVES:
            t, b = sl.targets(run.sig, run.stt, cfg, kind=s)
            sleeve_daily[s] = run.simulate(t, start=run.stt.trade[0])
            record(f"sleeve {s}", run.simulate(t), bound=b)

    def secondary():
        for c in cfg["cost_bps_reported"]:
            record(f"portfolio, {c} bps", run.simulate(tg, cost=c), bound=bound)
        t, b = sl.targets(run.sig, run.stt, cfg, cap=1.0)
        record("unlevered (cap 1.0)", run.simulate(t), bound=b)
        t, b = sl.targets(run.sig, run.stt, cfg, longonly=True)
        record("long-only (shorts to cash)", run.simulate(t), bound=b)
        record("60/40 + 0.5 x portfolio", ex=run.bench_ex + 0.5 * primary_ex)

    def exploratory():
        c2 = {**cfg, "trend": {"horizons": cfg["robustness"]["trend_horizons"]}}
        sig12 = sl.signals(run.data, run.stt, universe, c2)
        t, b = sl.targets(sig12, run.stt, cfg)
        record("expl: trend 12 months only", run.simulate(t), bound=b)
        if len(sleeve_daily) == len(sl.SLEEVES):
            t, b = sl.targets(run.sig, run.stt, cfg, mix=inverse_vol_mix(run, sleeve_daily))
            record("expl: sleeves by inverse volatility", run.simulate(t), bound=b)
        for v in cfg["robustness"]["vol_days"]:
            stt_v = run.make_state(v)
            t, b = sl.targets(run.sig, stt_v, cfg)
            record(f"expl: volatility window {v} days", run.simulate(t), bound=b)

    for name, fn in [
        ("no-signal", nosignal),
        ("sleeves", sleeves),
        ("secondary", secondary),
        ("exploratory", exploratory),
    ]:
        section(name, fn)

    table = pd.DataFrame(results).T
    table.index.name = "variant"

    # placebos
    placebo_lines = []
    real_alpha = results["portfolio"]["alpha_ann"]

    def placebos():
        p = cfg["placebo"]
        rng = np.random.default_rng(p["seed"])
        a1 = placebo_alphas(run, lambda g: sl.permute_rows(run.sig, run.rows, g), p["n"], rng)
        q1 = np.quantile(a1, p["quantile"])
        placebo_lines.append(
            f"- **Placebo 1, shuffled signals** ({p['n']} permutations): 95th percentile of alpha "
            f"{q1:.2%} a year; real {real_alpha:.2%}; real beats {np.mean(a1 < real_alpha):.0%} of them. "
            f"{'Passed' if real_alpha > q1 else 'Failed'}."
        )
        t3, _ = sl.targets(sl.lag_rows(run.sig), run.stt, cfg)
        r3 = run.metrics(run.simulate(t3))
        placebo_lines.append(
            f"- **Placebo 3, signals one month late:** alpha {r3['alpha_ann']:.2%} a year "
            f"(t {r3['alpha_t']:.2f}), Sharpe {r3['sharpe']:.2f}; on time: {real_alpha:.2%}, "
            f"Sharpe {results['portfolio']['sharpe']:.2f}."
        )
        a4 = placebo_alphas(run, lambda g: {k: sl.random_like(v, g) for k, v in run.sig.items()}, p["n"], rng)
        q4 = np.quantile(a4, p["quantile"])
        rates = ", ".join(f"{k} {sl.change_rate(v):.0%}" for k, v in run.sig.items())
        placebo_lines.append(
            f"- **Placebo 4, random signals with the same turnover** ({p['n']} draws; monthly signal change "
            f"rates {rates}): 95th percentile of alpha {q4:.2%}; real beats {np.mean(a4 < real_alpha):.0%}. "
            f"{'Passed' if real_alpha > q4 else 'Failed'}."
        )

    section("placebos", placebos)

    # sleeves: Benjamini-Hochberg, correlations
    sleeve_lines = []

    def sleeve_stats():
        names = [f"sleeve {s}" for s in sl.SLEEVES if f"sleeve {s}" in results]
        q = bh([results[n]["alpha_p"] for n in names])
        for n, qq in zip(names, q, strict=True):
            sleeve_lines.append(
                f"- {n}: alpha {results[n]['alpha_ann']:.2%} a year, "
                f"one-sided p {results[n]['alpha_p']:.3f}, BH q {qq:.3f}."
            )
        ex = pd.DataFrame({n: monthly_out[n] - run.rf_m.reindex(run.months) for n in names})
        ex["60/40"] = run.bench_ex
        corr = ex.corr()
        corr.index.name = "monthly excess returns"
        sleeve_lines.append("")
        sleeve_lines.append(fmt(corr, 2))

    section("sleeve stats", sleeve_stats)

    # subperiods
    sub_lines = []

    def subperiods():
        rows = {}
        for label, spec in cfg["subperiods"][period].items():
            mask = months_in(run.months, spec[0], spec[1], spec[2] if len(spec) > 2 else None)
            r = {}
            for name in ("portfolio", "no-signal equal risk"):
                ex = monthly_out[name][mask] - run.rf_m.reindex(run.months)[mask]
                al = run.alpha(monthly_out[name] - run.rf_m.reindex(run.months), mask)
                r[f"{name}: alpha"] = al["alpha"] * 12
                r[f"{name}: t"] = al["t"]
                r[f"{name}: Sharpe"] = bt.sharpe(ex)
            r["60/40: Sharpe"] = bt.sharpe(run.bench_ex[mask])
            r["months"] = int(mask.sum())
            rows[label] = r
        df = pd.DataFrame(rows).T
        df.index.name = "subperiod"
        sub_lines.append(fmt(df, 3))

    section("subperiods", subperiods)

    # multiple testing over variants: deflated Sharpe ratio and Hansen's SPA
    mt_lines = []

    def multiple_testing():
        variants = [n for n in monthly_out if n != "60/40"]
        ex = pd.DataFrame({n: monthly_out[n] - run.rf_m.reindex(run.months) for n in variants})
        srs = ex.mean() / ex.std(ddof=1)
        prior = 0
        if TRIALS.exists():
            tr = pd.read_csv(TRIALS)
            prior = int(tr.loc[tr["track"] == TRACK, "n_variants"].sum())
        n_trials = prior + len(variants)
        dsr = deflated_sharpe(primary_ex.to_numpy(), n_trials, float(srs.var(ddof=1)))
        mt_lines.append(
            f"- Deflated Sharpe ratio of the portfolio: {dsr:.2f} (probability that its true Sharpe ratio "
            f"beats the best of {n_trials} trials of luck; variants logged before this run: {prior})."
        )
        from arch.bootstrap import SPA

        s = cfg["spa"]
        spa = SPA(
            -run.bench_ex.to_numpy(),
            -ex.to_numpy(),
            block_size=s["block_size"],
            reps=s["reps"],
            seed=s["seed"],
        )
        spa.compute()
        pv = spa.pvalues
        mt_lines.append(
            f"- Hansen's SPA test, {len(variants)} variants against 60/40 "
            "(loss = minus monthly excess return): "
            f"p consistent {pv['consistent']:.3f} (lower {pv['lower']:.3f}, upper {pv['upper']:.3f})."
        )

    section("multiple testing", multiple_testing)

    # decision rule (prereg section 5)
    p, b, ns = results["portfolio"], results["60/40"], results.get("no-signal equal risk", {})
    conds = {
        "alpha > 0 with one-sided p < 0.05": p["alpha_ann"] > 0 and p["alpha_p"] < 0.05,
        "max drawdown no deeper than 60/40's": p["max_dd"] >= b["max_dd"],
        "Sharpe above the no-signal portfolio": p["sharpe"] > ns.get("sharpe", np.inf),
    }
    if p["alpha_ann"] <= 0:
        verdict = "not supported"
    elif all(conds.values()):
        verdict = "supported"
    else:
        verdict = "consistent but unproven"

    pd.DataFrame(monthly_out).assign(tbill=run.rf_m.reindex(run.months)).to_csv(
        out_dir / "monthly.csv", float_format="%.6f"
    )
    (out_dir / "errors.txt").write_text("\n".join(errors) if errors else "no errors\n")

    log_trial(
        TRACK,
        "scripts/analysis/portfolio_v1.py",
        period,
        cfg_text,
        n_variants,
        "alpha_ann",
        round(p["alpha_ann"], 5),
        notes=(
            f"{run.first} to {run.last}; t {p['alpha_t']:.2f}, p {p['alpha_p']:.3f}; "
            f"Sharpe {p['sharpe']:.2f} "
            f"vs 60/40 {b['sharpe']:.2f}; max DD {p['max_dd']:.1%} vs {b['max_dd']:.1%}; {verdict}"
        ),
    )

    cols_main = [
        "ann_return",
        "vol",
        "sharpe",
        "alpha_ann",
        "alpha_t",
        "alpha_p",
        "beta",
        "max_dd",
        "worst_12m",
    ]
    cols_cost = ["turnover_yr", "cost_yr", "gross_avg", "gross_max", "cap_binds"]
    label = "TEST PERIOD (run once)" if a.test else "development period"
    md = [
        f"# Portfolio v1: {label}, {run.first} to {run.last}",
        "",
        f"Months: {len(run.months)}. "
        f"Generated by `scripts/analysis/portfolio_v1.py{' --test' if a.test else ''}`. "
        "Net of 10 bps per side, financing and short fees unless stated. Excess = over the T-bill. "
        "Alpha: regression of monthly excess returns on the 60/40's, Newey-West 3 lags, one-sided p.",
        "",
        f"**Decision rule (prereg section 5): {verdict}.**"
        + ("" if a.test else " (Development: informative only.)"),
        "",
    ]
    md += [f"- {k}: {'yes' if v else 'no'}" for k, v in conds.items()]
    md += ["", "## Results", "", fmt(table[cols_main]), "", "## Costs and exposure", ""]
    md += [fmt(table[[c for c in cols_cost if c in table]].dropna(how="all")), ""]
    md += ["## Sleeves", ""] + sleeve_lines + ["", "## Placebos", ""] + placebo_lines
    md += ["", "## Subperiods", ""] + sub_lines + ["", "## Multiple testing", ""] + mt_lines
    md += ["", data_checks(run), ""]
    if errors:
        md += ["## Errors", "", f"{len(errors)} section(s) failed; see errors.txt.", ""]
    (out_dir / "summary.md").write_text("\n".join(md))
    print("\n".join(md))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
