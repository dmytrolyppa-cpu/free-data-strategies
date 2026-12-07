#!/usr/bin/env python3
"""
Portfolio v2: one slow trend book (12-month sign) on 32 ETFs with equal risk per asset class,
against 60/40 (prereg/portfolio_v2.md, configs/portfolio_v2.yaml).

Default: the development period 2005-01 to 2014-12; all data after 2014-12-31 is cut before
anything is computed. `--test`: the test period 2015-01 to 2026-11, run once. The script refuses
a second test run once experiments/trials.csv holds one for this track.

Outputs in data/processed/portfolio_v2/<period>/: summary.md, monthly.csv (net monthly returns
of every variant, the benchmark and the T-bill), weights.csv (primary target weights by trade
date, before the no-trade band), errors.txt. One row in experiments/trials.csv.

Usage: python3 scripts/analysis/portfolio_v2.py [--test]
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
from lib import trend_v2 as tv  # noqa: E402
from lib.stats import deflated_sharpe, ols_alpha_nw  # noqa: E402
from lib.trials import TRIALS, log_trial  # noqa: E402

CFG_PATH = REPO / "configs" / "portfolio_v2.yaml"
TRACK = "portfolio_v2"
SCRIPT = "scripts/analysis/portfolio_v2.py"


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


def already_tested(trials=TRIALS) -> bool:
    """True if the trial log already holds a test-period run of this track."""
    if not Path(trials).exists():
        return False
    tr = pd.read_csv(trials)
    return bool(((tr["track"] == TRACK) & (tr["run"] == "test")).any())


class Run:
    """Everything for one period: data, state, signals, simulations and their monthly results."""

    def __init__(self, cfg, universe, period):
        self.cfg, self.universe = cfg, universe
        self.first, self.last = cfg["periods"][period]["first"], cfg["periods"][period]["last"]
        self.end = pd.Period(self.last, "M").end_time.normalize()
        self.data = sl.load(universe, self.end, days=cfg["days_per_year"])
        self.labels = tv.class_labels(self.data.tickers, cfg["classes"])
        self.dates = sl.signal_dates(self.data, cfg["first_signal"], self.last)
        c = cfg
        self.stt = sl.state(
            self.data, self.dates, c["vol_days"], c["cov_days"], c["eligibility_months"], c["days_per_year"]
        )
        self.sig = tv.trend_signals(self.data, self.stt, cfg["trend"]["horizons"])
        start_sig = pd.Period(self.first, "M") - 1
        self.rows = np.flatnonzero(self.dates.to_period("M") >= start_sig)
        self.start = self.stt.trade[self.rows[0]]
        rf = self.data.rf.loc[self.start : self.end].fillna(0.0)
        self.rf_m = bt.monthly(rf)
        self.eval = months_in(self.rf_m.index, self.first, self.last)
        self.months = self.rf_m.index[self.eval]
        w = np.array([cfg["benchmark"].get(t, 0.0) for t in self.data.tickers])
        bench_t = {td: w for td in self.stt.trade if not pd.isna(td)}
        self.bench = self.simulate(bench_t, band=0.0)
        self.bench_ex = self.excess(self.bench)

    def targets(self, sig=None, **kw):
        kw.setdefault("labels", self.labels)
        return tv.targets(self.sig if sig is None else sig, self.stt, self.cfg, **kw)

    def simulate(self, targets, cost=None, band=None, asset_pnl=False):
        c = self.cfg
        return bt.simulate(
            targets,
            self.data.returns,
            self.data.rf,
            cost_bps=c["cost_bps"] if cost is None else cost,
            borrow_spread=c["borrow_spread"],
            short_fee=c["short_fee"],
            days=c["days_per_year"],
            start=self.start,
            end=self.end,
            band=c["band"] if band is None else band,
            asset_pnl=asset_pnl,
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
        tg, _ = run.targets(make_sig(rng))
        out.append(run.alpha(run.excess(run.simulate(tg)))["alpha"] * 12)
    return np.array(out)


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
    traded = run.labels != ""
    lines.append(
        f"- Traded ETFs: {int(traded.sum())} in {len(set(run.labels[traded]))} classes; "
        f"not traded: {', '.join(t for t, lab in zip(d.tickers, run.labels, strict=True) if lab == '')}."
    )
    rows = run.rows
    el = run.stt.elig[rows] & traded
    n_cls = [len(set(run.labels[e])) for e in el]
    per_year = (
        pd.DataFrame({"etfs": el.sum(axis=1), "classes": n_cls}, index=run.dates[rows].year)
        .groupby(level=0)
        .agg(["min", "max"])
    )
    lines.append(
        "- Eligible traded ETFs and classes by year (min-max): "
        + ", ".join(
            f"{y} {v[('etfs', 'min')]}-{v[('etfs', 'max')]} ETFs / "
            f"{v[('classes', 'min')]}-{v[('classes', 'max')]} classes"
            for y, v in per_year.iterrows()
        )
        + "."
    )
    zero = int((run.sig[rows][el] == 0).sum())
    lines.append(f"- Signals exactly 0 (e_12 = 0) among eligible traded ETF-months: {zero}.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Portfolio v2 backtest.")
    ap.add_argument("--test", action="store_true", help="run the test period 2015-01 to 2026-11 (once)")
    a = ap.parse_args()
    period = "test" if a.test else "development"
    if a.test and already_tested():
        print("The test period of portfolio_v2 has already been run (experiments/trials.csv). Refusing.")
        return 2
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
    tg, bound = run.targets()
    primary_daily = run.simulate(tg, asset_pnl=True)
    primary_ex = record("portfolio", primary_daily, bound=bound)
    results["60/40"] = run.metrics(run.bench)
    monthly_out["60/40"] = run.net(run.bench)
    pd.DataFrame({td.date(): w for td, w in tg.items()}, index=run.data.tickers).T.to_csv(
        out_dir / "weights.csv", float_format="%.5f"
    )

    # baseline, secondary and exploratory variants; one failure must not stop the rest
    def section(name, fn):
        try:
            fn()
        except Exception:  # noqa: BLE001
            errors.append(f"{name}:\n{traceback.format_exc()}")

    def nosignal():
        t, b = run.targets(kind="nosignal")
        record("no-signal equal risk", run.simulate(t), bound=b)

    def secondary():
        for c in cfg["cost_bps_reported"]:
            record(f"portfolio, {c} bps", run.simulate(tg, cost=c), bound=bound)
        t, b = run.targets(cap=1.0)
        record("unlevered (cap 1.0)", run.simulate(t), bound=b)
        t, b = run.targets(longonly=True)
        record("long-only (shorts to cash)", run.simulate(t), bound=b)
        record("60/40 + 0.5 x portfolio", ex=run.bench_ex + 0.5 * primary_ex)

    def exploratory():
        rb = cfg["robustness"]
        sig_b = tv.trend_signals(run.data, run.stt, rb["blend_horizons"])
        t, b = run.targets(sig_b)
        record("expl: signal 1/3/12 blend", run.simulate(t), bound=b)
        record("expl: no no-trade band", run.simulate(tg, band=0.0), bound=bound)
        lab7 = tv.class_labels(run.data.tickers, cfg["classes"], rb["seven_classes"])
        t, b = run.targets(labels=lab7)
        record("expl: seven classes", run.simulate(t), bound=b)
        t, b = run.targets(target_vol=rb["target_vol"])
        record(f"expl: target volatility {rb['target_vol']:.0%}", run.simulate(t), bound=b)

    for name, fn in [("no-signal", nosignal), ("secondary", secondary), ("exploratory", exploratory)]:
        section(name, fn)

    table = pd.DataFrame(results).T
    table.index.name = "variant"

    # return contribution of each class (gross P&L, before costs and financing)
    contrib_lines = []

    def contributions():
        d = primary_daily[primary_daily.index.to_period("M").isin(run.months)]
        yrs = len(run.months) / 12
        pnl = {
            c: d[[f"pnl_{t}" for t, lab in zip(run.data.tickers, run.labels, strict=True) if lab == c]]
            .sum(axis=1)
            .sum()
            / yrs
            for c in cfg["classes"]
        }
        df = pd.DataFrame({"gross P&L a year": pnl})
        df.index.name = "class"
        contrib_lines.append(fmt(df, 4))

    section("contributions", contributions)

    # placebos
    placebo_lines = []
    real_alpha = results["portfolio"]["alpha_ann"]

    def placebos():
        p = cfg["placebo"]
        rng = np.random.default_rng(p["seed"])
        a1 = placebo_alphas(run, lambda g: tv.permute_rows(run.sig, run.rows, g), p["n"], rng)
        q1 = np.quantile(a1, p["quantile"])
        placebo_lines.append(
            f"- **Placebo 1, shuffled signals** ({p['n']} permutations): 95th percentile of alpha "
            f"{q1:.2%} a year; real {real_alpha:.2%}; real beats {np.mean(a1 < real_alpha):.0%} of them. "
            f"{'Passed' if real_alpha > q1 else 'Failed'}."
        )
        t3, _ = run.targets(tv.lag_rows(run.sig))
        r3 = run.metrics(run.simulate(t3))
        placebo_lines.append(
            f"- **Placebo 3, signal one month late:** alpha {r3['alpha_ann']:.2%} a year "
            f"(t {r3['alpha_t']:.2f}), Sharpe {r3['sharpe']:.2f}; on time: {real_alpha:.2%}, "
            f"Sharpe {results['portfolio']['sharpe']:.2f}."
        )
        a4 = placebo_alphas(run, lambda g: sl.random_like(run.sig, g), p["n"], rng)
        q4 = np.quantile(a4, p["quantile"])
        placebo_lines.append(
            f"- **Placebo 4, random signals with the same turnover** ({p['n']} draws; monthly signal "
            f"change rate {sl.change_rate(run.sig):.0%}): 95th percentile of alpha {q4:.2%}; "
            f"real beats {np.mean(a4 < real_alpha):.0%}. {'Passed' if real_alpha > q4 else 'Failed'}."
        )

    section("placebos", placebos)

    # subperiods
    sub_lines = []

    def subperiods():
        rows = {}
        for label, spec in cfg["subperiods"][period].items():
            mask = months_in(run.months, spec[0], spec[1], spec[2] if len(spec) > 2 else None)
            r = {}
            for name in ("portfolio", "no-signal equal risk"):
                ex = monthly_out[name] - run.rf_m.reindex(run.months)
                al = run.alpha(ex, mask)
                r[f"{name}: alpha"] = al["alpha"] * 12
                r[f"{name}: t"] = al["t"]
                r[f"{name}: Sharpe"] = bt.sharpe(ex[mask])
            r["60/40: Sharpe"] = bt.sharpe(run.bench_ex[mask])
            r["months"] = int(mask.sum())
            rows[label] = r
        df = pd.DataFrame(rows).T
        df.index.name = "subperiod"
        sub_lines.append(fmt(df, 3))

    section("subperiods", subperiods)

    # multiple testing: deflated Sharpe ratio (v1's logged variants count) and Hansen's SPA
    mt_lines = []

    def multiple_testing():
        variants = [n for n in monthly_out if n != "60/40"]
        ex = pd.DataFrame({n: monthly_out[n] - run.rf_m.reindex(run.months) for n in variants})
        srs = ex.mean() / ex.std(ddof=1)
        prior = 0
        if TRIALS.exists():
            tr = pd.read_csv(TRIALS)
            prior = int(tr.loc[tr["track"].isin([TRACK, *cfg["prior_tracks"]]), "n_variants"].sum())
        n_trials = prior + len(variants)
        dsr = deflated_sharpe(primary_ex.to_numpy(), n_trials, float(srs.var(ddof=1)))
        mt_lines.append(
            f"- Deflated Sharpe ratio of the portfolio: {dsr:.2f} (probability that its true Sharpe ratio "
            f"beats the best of {n_trials} trials of luck; variants logged before this run, "
            f"v1 included: {prior})."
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
        "Sharpe above the no-signal baseline": p["sharpe"] > ns.get("sharpe", np.inf),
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
        SCRIPT,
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
        f"# Portfolio v2: {label}, {run.first} to {run.last}",
        "",
        f"Months: {len(run.months)}. Generated by `{SCRIPT}{' --test' if a.test else ''}`. "
        "Net of 10 bps per side, financing and short fees unless stated. Excess = over the T-bill. "
        "Alpha: regression of monthly excess returns on the 60/40's, Newey-West 3 lags, one-sided p.",
        "",
        f"**Decision rule (prereg section 5): {verdict}.**"
        + (
            ""
            if a.test
            else " (Development: informative only; the design was chosen after v1's development run.)"
        ),
        "",
    ]
    md += [f"- {k}: {'yes' if v else 'no'}" for k, v in conds.items()]
    md += ["", "## Results", "", fmt(table[cols_main]), "", "## Costs and exposure", ""]
    md += [fmt(table[[c for c in cols_cost if c in table]].dropna(how="all")), ""]
    md += ["## Return contribution by class", ""] + contrib_lines
    md += ["", "## Placebos", ""] + placebo_lines
    md += ["", "## Subperiods", ""] + sub_lines + ["", "## Multiple testing", ""] + mt_lines
    md += ["", data_checks(run), ""]
    if errors:
        md += ["## Errors", "", f"{len(errors)} section(s) failed; see errors.txt.", ""]
    (out_dir / "summary.md").write_text("\n".join(md))
    print("\n".join(md))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
