"""Offline plots and standalone rotatable six-ray display, from measured replays."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

INK = "#17344b"
GREEN = "#08765f"
BLUE = "#2964ad"
VIOLET = "#7854a1"
ORANGE = "#cc5310"
plt.rcParams.update(
    {
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.titleweight": "bold",
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.edgecolor": "#b7cbd1",
        "axes.axisbelow": True,
        "grid.color": "#e2e9ed",
        "font.size": 11,
        "xtick.color": INK,
        "ytick.color": INK,
    }
)


def read(path):
    return json.loads(path.read_text())


def rays(root):
    cases = []
    fig, axes = plt.subplots(
        2, 2, figsize=(11, 9), height_ratios=[1.4, 1], layout="constrained"
    )
    for i, key in enumerate(("000", "001")):
        d = root / "results" / key
        truth = np.asarray(
            read(root / "replays" / key / "evaluator.json")["targets"][1]["enu"]
        )
        fit = read(d / "known.json")["2"]
        measured = [
            r for r in read(d / "bearings.json") if r["detection_id"] in fit["ids"]
        ]
        assert len(measured) == 6
        point = fit["point"] - truth
        track = read(d / "maps.json")["raw"]["2"] - truth[:2]
        out = []
        ax, top = axes[:, i]
        ax.axhline(0, color=BLUE, lw=2)
        ax.axhspan(-0.3, 0, color="#def2f5")
        for j, v in enumerate(measured):
            c = v["centre"] - truth
            h = v["mean_en_m"] - truth[:2]
            out.append({"c": c.tolist(), "h": h.tolist()})
            color = BLUE if j < 3 else VIOLET

            # Oblique horizontal axis separates the three views on each strip.
            def along(p):
                return 0.5 * p[0] + 0.8660254 * p[1]

            ax.plot([along(c), along(h)], [c[2], 0], color=color, lw=1.5)
            ax.scatter(along(c), c[2], s=25, c=color)
            ax.annotate(
                str(j + 4),
                (along(c), c[2]),
                xytext=(0, 7),
                textcoords="offset points",
                ha="center",
                fontsize=9,
            )
            top.scatter(*h * 100, c=ORANGE, s=45, label="Plane hit" if j == 0 else None)
        ax.scatter(along(point), point[2], c=GREEN, marker="D", s=50, zorder=3)
        ax.set(
            xlabel="Horizontal projection, 30° east of north (m)",
            ylabel="Height (m)",
            ylim=(-0.28, 5.65),
            xlim=(-4.4, 0.7),
        )
        ax.set_title(
            "A   Original height" if not i else "B   All cameras raised by 20 cm",
            loc="left",
        )
        ax.text(-4.17, 0.14, "Water level", color=BLUE)
        top.scatter(0, 0, marker="+", s=155, c=INK, label="True centre")
        top.scatter(*track * 100, c=BLUE, marker="s", label="V2 track")
        top.scatter(*point[:2] * 100, c=GREEN, marker="D", label="Free fit")
        top.set(
            xlim=(-6, 6),
            ylim=(-3, 20),
            xlabel="East of centre (cm)",
            ylabel="North of centre (cm)",
        )
        top.grid()
        if not i:
            top.legend(loc="upper left", frameon=False)
        top.set_title(
            f"Free height {100 * point[2]:+.2f} cm   /   V2 error {100 * np.linalg.norm(track):.2f} cm",
            loc="left",
            fontsize=11,
        )
        cases.append({"rays": out, "fit": point.tolist(), "raw": track.tolist()})
    fig.suptitle(
        "Target 2    /    Six scripted views and their water-plane hits",
        fontsize=17,
        weight="bold",
    )
    fig.savefig(root / "rays.png", dpi=160)
    template = Path(__file__).with_name("survey_rays.html").read_text()
    (root / "target-2.html").write_text(
        template.replace("__RECORDED_CASES__", json.dumps(cases))
    )


def plots(root):
    with (root / "experiments.csv").open() as f:
        rows = list(csv.DictReader(f))
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), layout="constrained")
    methods = [
        ("raw", "V2", BLUE, "s"),
        ("plane", "Revised plane", ORANGE, "^"),
        ("free", "Free", GREEN, "D"),
        ("hybrid", "Hybrid", VIOLET, "o"),
    ]
    flights = [
        k
        for k in ("rendered", "dogleg", "overlap")
        if (root / "live/results" / k).exists() or k == "rendered"
    ]
    for ax in axes.flat:
        ax.grid()
    for name, label, col, marker in methods:
        data = [r for r in rows if r["case"] in flights and r["method"] == name]
        axes[0, 0].scatter(
            [int(r["unique"]) for r in data],
            [100 * float(r["final_m_p95"]) for r in data],
            marker=marker,
            s=64,
            c=col,
            label=label,
            alpha=0.85,
        )
        axes[0, 1].scatter(
            [float(r["duration_s"]) for r in data],
            [int(r["unique"]) for r in data],
            s=60,
            color=col,
            marker=marker,
            alpha=0.8,
        )
    axes[0, 0].set(
        xlabel="Unique targets out of 23", ylabel="Horizontal p95 (cm)", xlim=(15, 23.5)
    )
    axes[0, 0].legend(frameon=False, loc="upper left")
    axes[0, 0].set_title("Rendered RGB   /   Accuracy on recovered targets", loc="left")
    axes[0, 1].set(
        xlabel="First to last sampled frame (s)",
        ylabel="Unique targets out of 23",
        ylim=(15, 24.7),
        xlim=(32, 69),
    )
    axes[0, 1].set_title("Flight time and coverage", loc="left")
    for i, key in enumerate(flights):
        d = (root if key == "rendered" else root / "live") / "results" / key
        values = [v for v in read(d / "known.json").values() if "error_m" in v]
        label = ["Original", "Dogleg", "Overlap"][i]
        time = float(next(r["duration_s"] for r in rows if r["case"] == key))
        axes[0, 1].text(time, 24, label, ha="center", fontsize=10)
        for ax, k in zip(axes[1], ("baseline_m", "angle_deg")):
            ax.scatter(
                [v[k] for v in values],
                [100 * v["error_m"] for v in values],
                c=[BLUE, ORANGE, GREEN][i],
                s=32,
                alpha=0.78,
                label=f"{label} ({len(values)}/23)",
            )
    for ax, xlabel in zip(
        axes[1], ("Widest separation (m)", "Largest angle between rays (°)")
    ):
        ax.set(xlabel=xlabel, ylabel="Horizontal error (cm)")
        ax.legend(frameon=False, fontsize=9)
        ax.set_title("Known IDs   /   Free least squares", loc="left")
    fig.savefig(root / "flights.png", dpi=150)


def clearance(root):
    with (root / "motion.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["clearance_m"]]
    fig, ax = plt.subplots(figsize=(12, 5), layout="constrained")
    for r in rows:
        d = root / "motion" / r["run"]
        trace = read(d / "evaluation.json")["trajectory"]
        t0 = read(d / "session.json")["start_s"]
        ax.plot(
            [p["time_s"] - t0 for p in trace],
            [p["clearance_m"] for p in trace],
            lw=1.5,
            label=f"{r['run']}  ·  {float(r['clearance_m']):.3f} m  ·  {r['outcome']}",
        )
    ax.axhline(0.25, color="#a91c3a", ls="--", label="Minimum 0.25 m")
    ax.set(
        xlabel="Time since mission start (s)",
        ylabel="Whole-hull clearance (m)",
        ylim=(0, None),
    )
    ax.set_title(
        "Independent physics evaluation    /    Only runs with evidence", loc="left"
    )
    ax.grid()
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5), frameon=False, fontsize=9)
    fig.savefig(root / "clearance.png", dpi=150)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    args = p.parse_args()
    if not args.root.resolve().is_relative_to(
        (Path(__file__).resolve().parents[1] / "logs").resolve()
    ):
        p.error("use ignored logs")
    rays(args.root)
    plots(args.root)
    if (args.root / "motion.csv").exists():
        clearance(args.root)
