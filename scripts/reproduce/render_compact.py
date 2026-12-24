"""Render the two reviewed supplementary layouts from the aggregate JSON."""

import argparse
import json
from pathlib import Path

from render import (BENCH, BENCHES, CAPS, COLORS, JUDGES, LOCAL, MARKS, NAMES, accuracy_axis, fig_axes, get,
                    grid, legend, line, matplotlib, np, plt, save)
from matplotlib.lines import Line2D


def check(condition, message):
    if not condition:
        raise ValueError(message)


def scaling(tables, out):
    fig, axes = plt.subplots(2, 2, figsize=(7.05, 3.75), sharey=True, layout="constrained",
                             gridspec_kw={"width_ratios": [1.55, 1]})
    index = tables["fixed-prefix-results"]
    for r, benchmark in enumerate(BENCHES):
        scope = [p for p in index if p["cohort"] == "main" and p["benchmark"] == benchmark
                 and p["role"] != "exploratory"]
        base = get(scope, method="B1")
        for c, (methods, ticks, title) in enumerate([
            (("M1", "V1", "V2-Min", "Oracle"), [1, 2, 4, 6, 8, 10, 12], "Candidate prefix, N"),
            (("M2", "Trajectory oracle"), [1, 2, 3, 4], "Refinement depth, D"),
        ]):
            ax = axes[r, c]
            ax.set_title(f"{BENCH[benchmark]} (n={base['planned_denominator']}) · {title}", loc="left", fontsize=8)
            ax.axhline(100 * base["accuracy"], ls=":", color=COLORS["B1"], lw=.9)
            # Wilson bars are the authoritative pointwise intervals, including the B1 reference at the first slot.
            line(ax, [base], "B1", "budget", "accuracy", ("wilson_low", "wilson_high"), shift=-.18)
            for j, method in enumerate(methods):
                selected = sorted((p for p in scope if p["method"] == method), key=lambda p: p["budget"])
                expected = 12 if method in ("M1", "Oracle") else 4 if c else 10
                check([p["budget"] for p in selected] == list(range(1, expected + 1)), "Incomplete scaling series")
                line(ax, selected, method, "budget", "accuracy", ("wilson_low", "wilson_high"),
                     shift=.065 * (j - (len(methods)-1)/2))
            accuracy_axis(ax, c == 0)
            ax.set_yticks([0, 25, 50, 75, 100])
            ax.set_xticks(ticks)
    legend(fig, ("B1", "M1", "M2", "V1", "V2-Min", "Oracle", "Trajectory oracle"), 7)
    save(fig, out, "01-compact-accuracy-scaling")


def curve(ax, x, y, name, style="-"):
    return ax.plot(x, y, linestyle=style, color=COLORS[name], marker=MARKS[name], ms=3, lw=1.1)[0]


def tradeoff(tables, out):
    fig, ax = fig_axes(3, 2, (7.05, 4.65))
    pos = np.arange(4)
    grid_rows = tables["bcav-complete-grid"]
    for c, benchmark in enumerate(BENCHES):
        a, b, d = ax[:, c]
        a.set_title(f"{BENCH[benchmark]} · main", loc="left")
        votes = {method: get(tables["matched-n10-results"], cohort="main", benchmark=benchmark, method=method)
                 for method in ("M1", "BCAV vote")}
        a.axhline(100*votes["BCAV vote"]["accuracy"], color="#363c46", lw=1, ls=":")
        if votes["M1"]["accuracy"] != votes["BCAV vote"]["accuracy"]:
            a.axhline(100*votes["M1"]["accuracy"], color="#363c46", lw=1, ls="-.")
        for method in JUDGES:
            rows = [get(grid_rows, cohort="main", benchmark=benchmark, method=method, fraction_pct=f) for f in CAPS]
            n = rows[0]["questions"]
            name = NAMES[method]
            correct = [r["correct"] for r in rows]
            full = get(tables["matched-n10-results"], cohort="main", benchmark=benchmark, method=method)
            check(all(np.isclose(r["full_accuracy"], full["accuracy"]) for r in rows), "Ungated reference disagrees")
            check(all(np.isclose(r["accuracy"], k/n) for r,k in zip(rows,correct,strict=True)), "Accuracy disagrees")
            curve(a, pos, np.array(correct)*100/n, name)
            a.plot(4.22, 100*full["accuracy"], marker=MARKS[name], ms=4.1, mfc="none",
                   mec=COLORS[name], ls="none")
            if method not in LOCAL:
                for value, denominator, style in [
                    ("known_standalone_api_usd", "full_known_standalone_api_usd", "-"),
                    ("gated_verifier_known_usd", "full_verifier_known_usd", "--"),
                ]:
                    curve(b, pos, [100*r[value]/r[denominator] for r in rows], name, style)
                check(all(np.isclose(r["generation_known_api_usd"]+r["gated_verifier_known_usd"],
                                      r["known_standalone_api_usd"]) for r in rows), "API cost decomposition disagrees")
            else:
                curve(d, pos, [100*(1-r["gpu_scoring_time_reduction_replay"]) for r in rows], name)
                check(all(np.isclose(r["call_reduction"],1-r["simulated_calls"]/r["full_simulated_calls"])
                          for r in rows), "Local call reduction disagrees")
                if method == LOCAL[0]:
                    calls = [100*r["simulated_calls"]/r["full_simulated_calls"] for r in rows]
                    rates = [100*r["verification_rate"] for r in rows]
                    check(np.allclose(calls,rates), "Local scoring share and gate rate disagree")
                    d.plot(pos, calls, color="#343b44", lw=1, ls="--")
        a.set_title(f"{BENCH[benchmark]} · main (n={n})", loc="left")
        a.set_xticks([*pos,4.22],[*(f"{f}%" for f in CAPS),"Full"])
        a.set_xlim(-.22,4.46)
        b.set_xlim(-.22,3.22)
        d.set_xlim(-.22,3.22)
        b.set_xticks(pos,[f"{f}%" for f in CAPS])
        d.set_xticks(pos,[f"{f}%\n{rate:g}%" for f,rate in zip(CAPS,rates,strict=True)])
        d.set_xlabel("Frozen cap / realized verification rate")
        for axis in (a,b,d):
            axis.set_ylim(0,105)
            axis.set_yticks([0,25,50,75,100])
            grid(axis)
        if c == 0:
            a.set_ylabel("Accuracy (%)")
            b.set_ylabel("Known API cost\n(% of full)")
            d.set_ylabel("Local scoring\n(% of full)")
        for axis, labels in [(a, [("BCAV vote",":"),("M1 if different","-.")]),
                             (b, [("Total","-"),("Verifier only","--")]),
                             (d, [("Replayed GPU time","-"),("Simulated calls","--")])]:
            axis.legend(handles=[Line2D([],[],color="#363c46",ls=ls,label=label) for label,ls in labels],
                        frameon=False, loc="lower left" if axis is a else "upper right", ncols=2, fontsize=6.5)
    legend(fig,JUDGES,5)
    save(fig, out, "06-07-compact-bcav-tradeoff")



def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=root / "results/data/results.json")
    parser.add_argument("--out", type=Path, default=root / "artifacts/reproduction/compact")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tables = json.loads(args.data.read_bytes())["tables"]
    scaling(tables, args.out)
    tradeoff(tables, args.out)


if __name__ == "__main__":
    main()
