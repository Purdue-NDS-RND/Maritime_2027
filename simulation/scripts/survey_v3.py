"""Paired, offline v3 evaluation. All outputs restricted to ignored logs."""

import argparse
import hashlib
import itertools
import multiprocessing
import resource
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from maritime_perception.multiview import Survey, fit, geometry
from maritime_perception.pipeline import PerceptionPipeline
from maritime_perception.replay import write_json
from maritime_perception.reporting import ReportEncoder
from maritime_perception.tracking import ObjectTracker
from maritime_perception.validation import Unavailable
from perception_synthetic.generator import diagonal
from perception_synthetic.map_score import distribution, evaluate, positions
from perception_synthetic.profile import apply_profile
from perception_synthetic.rendered import records_from_session
from survey_compare import SIM, confirmed_tags, mock_inputs, plan, read
from survey_matrix import prepare
from survey_results import table

METHODS = ("raw", "sample", "association", "plane", "ls", "free", "hybrid", "fallback")


def extract(session):
    settings = read(session / "config.json")
    events = records_from_session(session)
    apply_profile(settings, events)
    if settings["source_mode"] == "gazebo":
        settings["clocks"]["survey_utc"].update(
            independent_sigma_s=0.02, shared_sigma_s=0.01
        )
    # Independent mock calibration, held fixed for all stress cases.
    population = np.random.default_rng(3027).normal(size=(512, 6)) * [
        0.09,
        0.09,
        0.05,
        0.003,
        0.003,
        0.004,
    ]
    sample = diagonal(population.std(axis=0, ddof=1))
    pipe = PerceptionPipeline(settings)
    frames = []
    for event in events:
        data = event["data"]
        if event["kind"] == "vehicle_state":
            if np.any(data["sample_pose_covariance"]):
                raise ValueError("requires the zero-sample Iris control")
            data["sample_pose_covariance"] = sample
            pipe.add_state(data)
        else:
            rays = []
            stamp, published, _, issues = pipe.project_frame(data, rays)
            frames.append((stamp, published, rays, issues))
    return pipe, frames


def control(view):
    o = view.observation
    return replace(
        view,
        observation=replace(
            o,
            factors={
                k: f for k, f in o.factors.items() if not k.startswith("pose_sample:")
            },
        ),
    )


def estimate(pipe, frames, method, digest):
    cfg = pipe.settings
    tracker = ObjectTracker(cfg["tracking"])
    survey = (
        None
        if method in ("raw", "sample")
        else Survey("plane" if method == "association" else method, tracker.max_tracks)
    )
    ledger = []
    times = []
    for stamp, published, rays, issues in frames:
        t = time.perf_counter()
        if method in ("raw", "association"):
            rays = [control(v) for v in rays]
        if survey:
            decisions = survey.step(stamp, rays)
        else:
            decisions = tracker.step(stamp, [v.observation for v in rays])
        ledger.append(issues + decisions)
        times.append(time.perf_counter() - t)
    details = {}
    if survey:
        tracker.tracks, details = survey.finish()
    warn = {
        x["reason"]
        for frame in ledger
        for x in frame
        if x["status"] in ("ambiguous", "rejected")
    }
    if any(b[0] - a[0] > 450000000 for a, b in itertools.pairwise(frames)):
        warn.add("frame_gap")
    for k, v in details.items():
        if "deferred" in v:
            warn.add(
                k
                + " "
                + v["deferred"]
                + (" plane fallback" if "fallback" in v else " deferred")
            )
    settings = dict(cfg, survey_id=f"{cfg['survey_id']}/v3/{method}/{digest}")
    encoder = ReportEncoder(settings, pipe.geodesy, pipe.projector.height)
    report = encoder.encode(
        tracker,
        stamp,
        published,
        len(frames),
        tracker.survey_diagnostics()
        + [
            {"status": "ambiguous", "kind": "survey", "reason": w} for w in sorted(warn)
        ],
    )
    return report, ledger, details, times


def diagnostic(groups, truth):
    info = {}
    points = {}
    for key, views in groups.items():
        entry = info[key] = dict(
            **geometry(views),
            n=len(views),
            off_nadir_deg=[
                float(np.degrees(np.arccos(-v.direction[2]))) for v in views
            ],
            ids=[v.observation.detection_id for v in views],
        )
        try:
            result = fit(views, "ls")
        except Unavailable as exc:
            entry["deferred"] = str(exc)
            continue
        entry.update(result.details)
        points[key] = result.point[:2]
        entry["error_m"] = float(np.linalg.norm(points[key] - truth[key]))
    return info, points


def reconstruct(session, dest, methods):
    """Simulation replay without access to any sibling evaluation files."""
    dest.mkdir(parents=True)
    digest = hashlib.sha256(
        b"".join(
            (session / k).read_bytes() for k in ("config.json", "measurements.jsonl")
        )
    ).hexdigest()
    start = time.process_time()
    pipe, frames = extract(session)
    project_s = time.process_time() - start
    rays = [v for _, _, items, _ in frames for v in items]
    records = [v.record() for v in rays]
    write_json(dest / "bearings.json", records)
    results = {}
    for name in methods:
        t = time.process_time()
        report, ledger, details, times = estimate(pipe, frames, name, digest)
        perf = {
            "cpu_s": time.process_time() - t + project_s,
            "association_p95_ms": 1000 * np.quantile(times, 0.95),
            "projection_cpu_s": project_s,
            "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        directory = dest / name
        directory.mkdir()
        for k, value in {
            "report": report,
            "decisions": ledger,
            "details": details,
            "performance": perf,
        }.items():
            write_json(directory / (k + ".json"), value)
        results[name] = (report, ledger, details, perf)

    return results, frames, rays, records


def run(job):
    src, dest = job
    session = src / "session"
    results, frames, rays, records = reconstruct(session, dest, METHODS)
    # Only now read evaluator labels, truth and scenario annotations.
    test = read(src / "evaluator.json")
    faults = read(src / "faults.json")
    labels = test["labels"]
    truth = {v["marker_id"]: v["enu"][:2] for v in test["targets"]}
    groups = defaultdict(list)
    for v in rays:
        k = labels[v.observation.detection_id]
        if k is not None:
            groups[k].append(v)
    info, known = diagnostic(groups, truth)
    write_json(dest / "known.json", info)
    states = [
        e["data"] for e in records_from_session(session) if e["kind"] == "vehicle_state"
    ]
    path = np.array([e["position_enu_m"] for e in states])
    duration = (frames[-1][0] - frames[0][0]) / 1e9
    meta = {
        "case": dest.name,
        "layout": faults.get("layout", "built-in"),
        "seed": faults.get("seed", 0),
        "duration_s": duration,
        "nav_path_m": np.linalg.norm(np.diff(path, axis=0), axis=1).sum(),
        "observed": len(set(labels.values()) - {None}),
        "frames": len(frames),
        "lost": test["frames"] - len(frames),
        "useful_pairs": sum(x["pairs"] for x in info.values()),
        "weak": len(info) - len(known),
        "max_baseline_m": max((v["baseline_m"] for v in info.values()), default=0),
        "max_angle_deg": max((v["angle_deg"] for v in info.values()), default=0),
    }
    rows = []
    maps = {"known": known}

    def errors(points, keys):
        return positions(
            [np.subtract(points[k], truth[k]) for k in sorted(keys)], len(truth)
        )

    for name, (report, ledger, details, perf) in results.items():
        reports = [{"tracks": report["tracks"], "diagnostics": d} for d in ledger]
        matched = confirmed_tags(report, ledger, labels)
        write_json(dest / name / "operator.json", matched)
        tracks = {t["id"]: t for t in report["tracks"]}
        points = maps[name] = {
            k: tracks[i]["position_enu_m"][:2] for k, i in matched.items()
        }
        withheld = [
            [matched[a], matched[b]]
            for a, b in ((2, 3), (4, 5))
            if a in matched and b in matched
        ]
        score = evaluate(truth, labels, reports, records, fitted=withheld)
        assert len(matched) == score["unique"]
        height = [
            abs(
                details[i]["point"][2]
                - faults.get("feature_m", 0)
                - faults.get("surface_m", 0)
            )
            for i in matched.values()
            if "point" in details.get(i, {})
        ]
        residual = [x for v in details.values() for x in v.get("residual_m", [])]
        score.update(
            height_error_m=distribution(height, len(truth)),
            residual_m=distribution(residual, len(rays)),
            age_s=distribution([x["age_s"] for x in tracks.values()], len(tracks)),
        )
        write_json(dest / name / "score.json", score)
        row = dict(
            **meta,
            method=name,
            **perf,
            **{
                k: score[k]
                for k in (
                    "targets",
                    "unique",
                    "projected",
                    "projected_targets",
                    "tracks",
                    "switches",
                    "refusals",
                    "rejected_detections",
                    "inside_raw_ellipse",
                )
            },
            **{
                k: len(score[k])
                for k in ("missing", "duplicates", "merged", "false_tracks")
            },
            ambiguous=sum(
                t["association_status"] == "ambiguous" for t in tracks.values()
            ),
            fallback=sum("fallback" in details.get(i, {}) for i in matched.values()),
        )
        for k in (
            "final_m",
            "major_m",
            "pair_error_m",
            "withheld_m",
            "height_error_m",
            "residual_m",
            "age_s",
        ):
            for field in ("n", "total", "median", "p95", "maximum"):
                row[k + "_" + field] = score[k][field]
        row["east_m"], row["north_m"] = score["final_m"]["bias_en_m"] or (None, None)
        rows.append(row)
    for row in rows + [{"method": "known"}]:
        points = maps[row["method"]]
        same = points.keys() & maps["raw"].keys()
        row.update(
            same_n=len(same),
            same_p95=errors(points, same)["p95"],
            raw_same_p95=errors(maps["raw"], same)["p95"],
        )
        if row["method"] == "known":
            write_json(dest / "diagnostic.json", dict(**row, **errors(points, points)))
    write_json(
        dest / "maps.json",
        {m: {k: list(v) for k, v in x.items()} for m, x in maps.items()},
    )
    write_json(dest / "rows.json", rows)
    print(dest.name, [(r["method"], r["unique"]) for r in rows], flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--cases", nargs="+")
    p.add_argument(
        "--session", type=Path, help="standalone simulation session, no evaluation"
    )
    p.add_argument("--method", choices=METHODS, default="raw")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--dogleg", type=Path)
    p.add_argument("--overlap", type=Path)
    p.add_argument("--plan", nargs="+", default=[])
    args = p.parse_args()
    root = args.root.resolve()
    if not root.is_relative_to((SIM / "logs").resolve()):
        p.error("use simulation/logs")
    if args.session:
        reconstruct(args.session, root, (args.method,))
        return
    for case in args.plan:
        if not case.isalnum() or not (root / "replays" / case).is_dir():
            p.error("expected prepared case name")
    if args.overlap:
        prepare(
            root / "replays/overlap",
            {"rendered": True, "pattern": "overlap"},
            args.overlap,
        )
    if args.dogleg:
        prepare(
            root / "replays/dogleg",
            {"rendered": True, "pattern": "dogleg"},
            args.dogleg,
        )
    jobs = [
        (d, root / "results" / d.name)
        for d in sorted((root / "replays").iterdir())
        if not args.cases or d.name in args.cases
    ]
    for src, dest in jobs:
        if dest.exists():
            if not (dest / "rows.json").is_file():
                p.error(f"incomplete previous evidence at {dest}, use a fresh root")
            expected = hashlib.sha256(
                b"".join(
                    (src / "session" / k).read_bytes()
                    for k in ("config.json", "measurements.jsonl")
                )
            ).hexdigest()
            if read(dest / "raw/report.json")["survey_id"].split("/")[-1] != expected:
                p.error("measurement input changed, use a fresh root")
    with multiprocessing.Pool(args.workers) as pool:
        pool.map(run, [job for job in jobs if not job[1].exists()], chunksize=1)
    table(
        root / "methods.csv",
        [r for f in sorted((root / "results").glob("*/rows.json")) for r in read(f)],
    )
    for case in args.plan:
        layout = read(root / "replays" / case / "faults.json").get("layout", "built-in")
        ideal, roles, props = mock_inputs(root, layout)
        for name in METHODS:
            d = root / "results" / case
            if name == "raw" or not read(d / name / "report.json")["tracks"]:
                continue
            write_json(
                d / name / "plans.json",
                plan(root, d, name, layout, roles, props, ideal),
            )


if __name__ == "__main__":
    main()
