"""Aggregate evidence without recomputing or selecting estimator settings."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from evaluate_run import project_footprint, read_window
from survey_results import motion_rows, read, replay_rows, table


def passage(directory):
    evaluation = read(directory / "evaluation.json", {})
    if not evaluation.get("passages"):
        return {}
    last = evaluation["passages"][-1]
    course = read(directory / "evaluation-course.json")
    gate = course["passages"][-1]
    hull = read(directory / "hull-footprint.json")
    t0 = last["stern_clear_time_s"]
    start = read(directory / "session.json")["start_s"]
    course_file = read(directory / "survey.json")
    tracks = (
        course_file.get("cleaned_map", {}).get("track_report", {}).get("tracks", [])
    )
    age = max((t["age_s"] for t in tracks), default=None)
    data = {
        "stern_clear_after_start_s": t0 - start,
        "oldest_survey_age_s": age,
        "oldest_at_crossing_with_60s_review_s": None
        if age is None
        else age + 60 + t0 - start,
    }
    if "gate" not in last["id"]:
        return data
    # Closest approach of centre to gate centre in the crossing interval.
    # Measure stern excursion separately after the first complete crossing.
    position = []
    stern = []
    for row in read_window(directory / "physics.jsonl.gz", t0 - 5, t0 + 4):
        x, y, _z, r, p, yaw = next(
            v["pose"] for v in row["poses"] if v["name"] == "blueboat/base_link"
        )
        x -= gate["origin"][0]
        y -= gate["origin"][1]
        position.append(math.hypot(x, y))
        if row["time_s"] >= t0:
            polygon = project_footprint(hull, x, y, r, p, yaw)
            a, b = gate["direction"]
            stern.append(min(a * u + b * v for u, v in polygon))
    data.update(centre_m=min(position), recross_first4s_m=max(0, -min(stern)))
    return data


def adjustments(root):
    """Optional assisted sheet check, never consumed by automatic association."""
    from maritime_perception.adjustment import adjust
    from maritime_perception.replay import write_json
    from perception_synthetic.map_score import evaluate
    from survey_compare import specification

    output = root / "distance"
    output.mkdir(exist_ok=False)
    for case in (
        "000",
        "001",
        "024",
        "025",
        "045",
        "046",
        "047",
        "rendered",
        "dogleg",
        "overlap",
    ):
        directory = root / "live" if case in ("dogleg", "overlap") else root
        src = directory / "replays" / case
        d = directory / "results" / case
        if not d.exists():
            continue
        test = read(src / "evaluator.json")
        truth = {v["marker_id"]: v["enu"][:2] for v in test["targets"]}
        observations = read(d / "bearings.json")
        for row in read(d / "rows.json"):
            method = row["method"]
            report = read(d / method / "report.json")
            if not report["tracks"]:
                continue
            ids = {int(k): v for k, v in read(d / method / "operator.json").items()}
            spec = specification(report, ids, "built-in", case == "047")
            result = adjust(report, spec)
            write_json(output / f"{case}-{method}.json", result)
            points = {v["id"]: v["adjusted_enu_m"][:2] for v in result["points"]}
            frames = [
                {"tracks": report["tracks"], "diagnostics": items}
                for items in read(d / method / "decisions.json")
            ]
            excluded = [p["ids"] for p in spec["distances"] if p["confirmed"]]
            before, after = [
                evaluate(truth, test["labels"], frames, observations, x, excluded)
                for x in (None, points)
            ]
            data = {
                "case": case,
                "method": method,
                "unique": row["unique"],
                "physical": len(truth),
                "applied": result["applied"],
                "issues": " | ".join(result["conflicts"]),
            }
            for key in ("final_m", "pair_error_m", "withheld_m"):
                data[key + "_n"] = after[key]["n"]
                data[key + "_before_p95"] = before[key]["p95"]
                data[key + "_after_p95"] = after[key]["p95"]
            yield data


def sources(faults, source):
    """Describe changes to measurements separately from evaluation-only offsets."""
    names = []
    if source in ("live", "sensitivity", "budget") or faults.get("rendered"):
        names.append("recorded RGB and navigation")
    else:
        names.append("generated pixels, independent noise (default 1 px)")
    for label, fields in [
        ("independent pose", "gps_m jitter_m angular_sd_deg rate_noise_rad_s"),
        ("shared pose", "height_m east_m yaw_deg pitch_deg tilt_deg"),
        ("drifting pose", "rise_m east_drift_m"),
        ("constant time offset", "shift_ms clock_ms exposure_ms pose_ms"),
        ("independent clock", "jitter_ms clock_jitter_ms"),
        ("shared pixel offset", "reference_px"),
        ("independent detection loss", "miss_fraction"),
        ("stream event", "burst gap reorder stale reconnect origin_reset"),
        ("image interference", "clutter occluded_id"),
        ("plane assumption", "water_m"),
        ("scene geometry", "surface_m lean_m feature_m close"),
        ("oscillating feature", "motion_m"),
        ("boat only", "boat_east_m delay_s"),
        ("distance sheet only", "wrong_match"),
    ]:
        if any(faults.get(k) for k in fields.split()):
            names.append(label)
    return " | ".join(names)


def maps(root):
    cases = []
    rows = []
    compact = []
    for sub in ("", "extra", "live", "sensitivity", "budget", "area", "final"):
        directory = root / sub
        for d in sorted((directory / "results").iterdir()):
            src = directory / "replays" / d.name
            faults = read(src / "faults.json")
            methods = read(d / "rows.json")
            diag = read(d / "diagnostic.json")
            map_points = read(d / "maps.json")
            truth = read(src / "evaluator.json")["targets"]
            if sub == "":
                control = read(src / "raw/report.json")
                if control["tracks"] != read(d / "raw/report.json")["tracks"]:
                    raise ValueError(f"v2 control mismatch {d.name}")
            row = {
                "case": d.name,
                "physical": len(truth),
                "observed": methods[0]["observed"],
                "known_n": diag["n"],
                "known_cm": None if diag["p95"] is None else diag["p95"] * 100,
            }
            cases.append(
                dict(
                    case=d.name,
                    source=sub or "matrix",
                    seed=methods[0]["seed"],
                    duration_s=methods[0]["duration_s"],
                    inputs=sources(faults, sub),
                    **{
                        k: diag[k]
                        for k in (
                            "n",
                            "total",
                            "p95",
                            "same_n",
                            "same_p95",
                            "raw_same_p95",
                        )
                    },
                    parameters=json.dumps(faults, sort_keys=True),
                )
            )
            for m in methods:
                name = m["method"]
                row[name + "_n"] = m["unique"]
                row[name + "_cm"] = None if not m["unique"] else m["final_m_p95"] * 100
                points = map_points[name]
                if "2" in points and "3" in points:
                    gate = np.mean([points["2"], points["3"]], axis=0)
                    gate[0] -= faults.get("boat_east_m", 0)
                    physical = []
                    for k in (2, 3):
                        en = truth[k - 1]["enu"][:2]
                        en[0] += (
                            faults.get("motion_m", 0)
                            * math.sin(1.3 * faults.get("delay_s", 0))
                            * math.cos(k)
                        )
                        physical.append(en)
                    m["gate_midpoint_offset_m"] = math.dist(
                        gate, np.mean(physical, axis=0)
                    )
                    m["gate_point_margin_m"] = (
                        min(math.dist(gate, t) for t in physical) - 0.24
                    )
                rows.append(m)
            compact.append(row)
    table(root / "experiments.csv", rows)
    table(root / "cases.csv", cases)
    table(root / "compact.csv", compact)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--motion", action="store_true")
    p.add_argument("--distance", action="store_true")
    args = p.parse_args()
    root = args.root.resolve()
    if not root.is_relative_to(
        (Path(__file__).resolve().parents[1] / "logs").resolve()
    ):
        p.error("use ignored logs")
    if args.distance:
        table(root / "distance.csv", list(adjustments(root)))
    elif args.motion:
        rows = list(motion_rows(root))
        for row in rows:
            directory = root / "motion" / row["run"]
            report = read(directory / "report.json", {})
            evidence = read(directory / "evaluation.json", {})
            row.update(
                planning=report.get("planning"),
                physics=evidence.get("outcome"),
                finish_position_error_m=evidence.get("finish_position_error_m"),
            )
            row["stop"] = read(directory / "stop-result.json", {}).get("state")
            if (
                not report
                and row["stop"] == "succeeded"
                and read(directory / "interruption.json", {}).get("restart_rejected")
            ):
                row["outcome"] = "interrupted"
                if read(directory / "generation.json", {}).get("success"):
                    row["planning"] = "generated"
                row["issues"] += " | runner terminated before report, Stop confirmed"
            if row["planning"] == "rejected":
                layout = row["run"].split("-", 1)[0]
                if row["run"].startswith("built-in-"):
                    layout = "built-in"
                card = row["run"][len(layout) + 1 :]
                issues = read(root / layout / card / "screen.json", [])
                if issues:
                    row["issues"] = " | ".join(issues)
            row.update(passage(directory))
        table(root / "motion.csv", rows)
    else:
        maps(root)
        table(root / "paired.csv", list(replay_rows(root)))
