"""Render the manuscript methodology and results using the reviewed aggregate JSON."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

from render import BENCH, BENCHES, CAPS, COLORS, CORE, MARKS, NAMES, get, grid, plt, save
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.ticker import StrMethodFormatter

INK = "#172333"
WIRE = "#637689"
TEAL = "#146764"
VIOLET = COLORS["V2-Min"]


def methodology(out):
    fig = plt.figure(figsize=(5.5, 2.72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 550), ylim=(272, 0))
    ax.axis("off")

    def text(x, y, label, size=7, color=INK, **kwargs):
        ax.text(x, y, label, ha="center", va="center", fontsize=size, color=color,
                linespacing=1.18, **kwargs)

    def box(x, y, w, h, label, detail=None, fill="#f3f6f9", stroke=WIRE, detail_size=6.9):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=4",
                                    lw=.7, ec=stroke, fc=fill))
        if detail:
            text(x+w/2, y+8.8, label, 7.4, weight="bold")
            text(x+w/2, y+22 if h < 36 else y+24, detail, detail_size)
        else:
            text(x+w/2, y+h/2, label, 7.1, weight="medium")

    def wire(*points, color=WIRE, arrow=True):
        x, y = zip(*points)
        if len(points) > 2 or not arrow:
            end = -1 if arrow else len(points)
            ax.plot(x[:end], y[:end], color=color, lw=.8, solid_capstyle="butt")
        if arrow:
            ax.add_patch(FancyArrowPatch(points[-2], points[-1], arrowstyle="-|>",
                                         mutation_scale=7, shrinkA=0, shrinkB=0,
                                         lw=.8, color=color))

    box(25, 6, 132, 26, "Mathematical question")
    wire((157, 19), (174, 19))
    box(174, 4, 349, 31, "Shared ordered pool of candidate solutions",
        "Independent generations", fill="#e9eff5")
    wire((348, 35), (348, 45), arrow=False)
    wire((13, 45), (394, 45), arrow=False)
    wire((149, 45), (149, 52))
    wire((394, 45), (394, 52))
    text(149, 59, "First candidate", 7.2, weight="bold")
    text(394, 59, "First N original candidates", 7.2, weight="bold")
    for center, left, right in ((149, 90, 209), (394, 332, 456)):
        wire((center, 65), (center, 72), arrow=False)
        wire((center, 72), (left, 72), (left, 82))
        wire((center, 72), (right, 72), (right, 82))
    for x, label, detail in (
        (34, "B1", "Single generation"),
        (153, "M2", "Sequential refinement"),
        (276, "M1", "Mathematical-\nequivalence vote"),
        (394, "M3", "Verify every question\nV1–V4"),
    ):
        box(x, 82, 124 if label == "M3" else 112, 39, label, detail,
            fill="#edf4f8" if label == "M3" else "#f3f6f9")
        center = x + (62 if label == "M3" else 56)
        wire((center, 121), (center, 130))
        text(center, 138, "Final answer", 7)

    ax.add_patch(FancyBboxPatch((24, 154), 509, 110, boxstyle="round,pad=0,rounding_size=5",
                                lw=.7, ec="#acccc9", fc="#f5faf9"))
    wire((13, 45), (13, 190), (34, 190), color=TEAL)
    ax.text(35, 166, "BCAV", ha="left", va="center", fontsize=8, weight="bold", color=TEAL)
    text(273, 166, "V1–V2 prompted   ·   V3–V4 pretrained", 6.8, TEAL)
    box(34, 175, 117, 32, "First 10 originals",
        "Exact parsed-value groups", fill="white", stroke=TEAL, detail_size=6.2)
    text(92.5, 222, "Each invalid slot forms\na separate singleton", 6.8, TEAL)
    wire((151, 190), (164, 190), color=TEAL)
    box(164, 175, 127, 32, "Agreement eligibility",
        "Tied or near-tied votes", fill="white", stroke=TEAL)
    wire((291, 190), (304, 190), color=TEAL)
    box(304, 175, 117, 32, "Allocate budget",
        "Per benchmark", fill="white", stroke=TEAL)
    wire((421, 190), (434, 190), color=TEAL)
    text(473, 165, "Selected questions", 6.8, TEAL)
    box(434, 175, 88, 32, "Verify",
        "V1–V4", fill="white", stroke=TEAL)
    wire((345, 207), (345, 233), color=TEAL)
    text(311, 220, "Unselected", 6.8, TEAL)
    wire((450, 207), (450, 216), (391, 216), (391, 233), color=TEAL)
    text(439, 225, "Unusable selection", 6.5, TEAL)
    box(321, 233, 94, 23, "BCAV vote", fill="white", stroke=TEAL)
    wire((415, 244), (451, 244), color=TEAL)
    wire((489, 207), (489, 235), color=TEAL)
    text(489, 244, "Final answer", 7, TEAL)
    save(fig, out, "00-methodology-pipeline")


def cost_frontier(tables, out):
    fig, panels = plt.subplots(1, 2, figsize=(5.5, 2.43), sharey=True)
    fig.subplots_adjust(left=.10, right=.988, bottom=.29, top=.895, wspace=.09)
    points = []
    for ax, benchmark in zip(panels, BENCHES, strict=True):
        rows = [r for r in tables["core-frontiers"] if r["population"] == "main_full"
                and r["benchmark"] == benchmark and r["objective"] == "known_usd_per_question"]
        frontier = sorted({(1000*r["resource_value"], 100*r["accuracy"]) for r in rows if r["nondominated"]})
        x, y = zip(*frontier)
        frontier_line, = ax.plot(x, y, color=WIRE, ls="--", lw=.9, zorder=1)
        assert list(zip(frontier_line.get_xdata(), frontier_line.get_ydata())) == frontier
        for method in CORE:
            label = NAMES[method]
            for nondominated in (False, True):
                subset = [r for r in rows if r["method"] == method and r["nondominated"] == nondominated]
                # Draw the shared first-candidate coordinate concentrically.
                shared_size = {"B1": 62, "M1": 27, "M2": 11}[method] if method in ("B1", "M1", "M2") else 19
                size = [shared_size if r["budget"] == 1 and r["nondominated"] else
                        19 if nondominated else 12 for r in subset]
                scatter = ax.scatter([1000*r["resource_value"] for r in subset],
                                     [100*r["accuracy"] for r in subset],
                                     c=COLORS[label], s=size, marker=MARKS[label],
                                     alpha=1 if nondominated else .44,
                                     linewidths=.35, zorder=3 if nondominated else 2)
                for r, (cost, accuracy) in zip(subset, scatter.get_offsets(), strict=True):
                    points.append(dict(benchmark=benchmark, configuration=r["configuration"],
                                       x_milli_usd=float(cost), y_accuracy_pct=float(accuracy),
                                       nondominated=nondominated))
        base = get(rows, method="B1")
        ax.annotate("Shared first candidate", (1000*base["resource_value"], 100*base["accuracy"]),
                    xytext=(8, -16), textcoords="offset points", fontsize=6.6, color=INK)
        ax.set_title(f"{BENCH[benchmark]} (n={base['questions']})")
        ax.set(xscale="log", ylim=(0, 104), yticks=[0, 25, 50, 75, 100])
        lo, hi = ax.get_xlim()
        ax.set_xticks([v for v in (1, 2, 5, 10, 20, 40, 80) if lo < v < hi])
        ax.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        grid(ax)
    panels[0].set_ylabel("Accuracy (%)")
    fig.supxlabel("Known standalone API cost (milli-USD/question, log scale)", y=.105, fontsize=8)
    handles = [Line2D([], [], color=COLORS[NAMES[m]], marker=MARKS[NAMES[m]], ls="none",
                      ms=4.5, label=NAMES[m]) for m in CORE]
    handles.append(Line2D([], [], color=WIRE, ls="--", lw=.9, label="Observed frontier"))
    fig.legend(handles=handles, ncols=6, loc="lower center", bbox_to_anchor=(.5, .005), frameon=False,
               fontsize=7, columnspacing=1.1, handletextpad=.35)
    save(fig, out, "02-cost-frontiers-compact")
    return points


def bcav_v2(tables, out):
    fig, axes = plt.subplots(2, 2, figsize=(5.5, 2.96),
                             gridspec_kw={"height_ratios": [1.15, 1]})
    fig.subplots_adjust(left=.115, right=.982, bottom=.24, top=.926, hspace=.23, wspace=.23)
    pos = list(range(len(CAPS)))
    endpoints = []
    for col, benchmark in enumerate(BENCHES):
        acc, resource = axes[:, col]
        scope = dict(cohort="main", benchmark=benchmark)
        rows = [get(tables["bcav-complete-grid"], **scope, method="V2-Min", fraction_pct=cap) for cap in CAPS]
        rates = [100*r["verification_rate"] for r in rows]
        n = rows[0]["questions"]
        acc.set_title(f"{BENCH[benchmark]} (n={n})")
        for method, style, color in (("BCAV vote", ":", "#343c45"),
                                     ("M1", "-.", "#486580"), ("V2-Min", "--", VIOLET)):
            row = get(tables["matched-n10-results"], **scope, method=method)
            y = 100*row["accuracy"]
            endpoints.append(dict(benchmark=benchmark, reference=method,
                                  y_accuracy_pct=float(acc.axhline(y, ls=style, lw=1, color=color).get_ydata()[0])))
            if method == "M1" and row["accuracy"] == get(tables["matched-n10-results"], **scope,
                                                        method="BCAV vote")["accuracy"]:
                acc.lines[-1].remove()
                acc.text(.98, .07, "Core M1 and BCAV vote coincide", transform=acc.transAxes,
                         ha="right", va="bottom", fontsize=6.5)
        vote = get(tables["matched-n10-results"], **scope, method="BCAV vote")
        full = get(tables["matched-n10-results"], **scope, method="V2-Min")
        if vote["accuracy"] == full["accuracy"]:
            acc.text(.98, .07, "BCAV vote and ungated V2-Min coincide", transform=acc.transAxes,
                     ha="right", va="bottom", fontsize=6.5)
        accuracy, = acc.plot(pos, [r["accuracy"]*100 for r in rows], color=VIOLET,
                             marker="D", ms=4.1, lw=1.25)
        total, = resource.plot(pos, [100*r["known_standalone_api_usd"]/r["full_known_standalone_api_usd"]
                                     for r in rows], color=VIOLET, marker="D", ms=3.6, lw=1.2)
        verifier, = resource.plot(pos, [100*r["gated_verifier_known_usd"]/r["full_verifier_known_usd"]
                                        for r in rows], color=VIOLET, ls="--", marker="o", ms=3.5, lw=1.1)
        for i, r in enumerate(rows):
            endpoints.append(dict(benchmark=benchmark, cap_pct=r["fraction_pct"], realized_pct=rates[i],
                                  y_accuracy_pct=float(accuracy.get_ydata()[i]),
                                  y_total_api_pct_full=float(total.get_ydata()[i]),
                                  y_verifier_api_pct_full=float(verifier.get_ydata()[i])))
        acc.set(ylim=((85, 95) if col == 0 else (54, 64)),
                yticks=([86, 90, 94] if col == 0 else [54, 58, 62]))
        resource.set(ylim=(0, 106), yticks=[0, 50, 100])
        resource.set_xticks(pos, [f"{f} / {r:g}" for f, r in zip(CAPS, rates, strict=True)], fontsize=7)
        acc.set_xticks(pos, [])
        for ax in (acc, resource):
            ax.set_xlim(-.25, 3.25)
            grid(ax)
    axes[0, 0].set_ylabel("Accuracy (%)")
    axes[1, 0].set_ylabel("Replay API cost\n(% of ungated)")
    fig.supxlabel("Frozen budget cap / realized verification rate (%)", y=.119, fontsize=8)
    handles = [
        Line2D([], [], color=VIOLET, marker="D", ms=3.7, label="Gated V2-Min / total API"),
        Line2D([], [], color=VIOLET, ls="--", lw=1, label="Ungated V2-Min"),
        Line2D([], [], color=VIOLET, ls="--", marker="o", ms=3.5, label="Verifier-only API"),
        Line2D([], [], color="#343c45", ls=":", label="BCAV vote"),
        Line2D([], [], color="#486580", ls="-.", label="Core M1 vote"),
    ]
    fig.legend(handles=handles, ncols=3, loc="lower center", bbox_to_anchor=(.5, .004), fontsize=6.8,
               frameon=False, columnspacing=1.2, handletextpad=.5)
    save(fig, out, "06-07-compact-bcav-v2-min")
    return endpoints


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts/reproduction/manuscript")
    parser.add_argument("--data", type=Path, default=ROOT / "results/data" / "results.json")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tables = json.loads(args.data.read_bytes())["tables"]
    methodology(args.out)
    plotted = {"rq1": cost_frontier(tables, args.out), "rq3": bcav_v2(tables, args.out)}
    (args.out / "plotted-values.json").write_text(json.dumps(plotted, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()

