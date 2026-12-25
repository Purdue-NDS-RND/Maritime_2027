"""Compact validation tables from ignored evidence. No simulator control."""

import argparse
import csv
import json
import math
from pathlib import Path

from shared.geometry import to_local, segment_distance


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def table(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(dict.fromkeys(k for row in rows for k in row)),
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )


def route_margin(directory, plan, faults):
    # Independent centreline check against all buoy surfaces at projected
    # elapsed time. Never substitute this for rigid-body physics clearance.
    ref = {"latitude": 51.566151, "longitude": -4.034345}
    truth = read(directory / "evaluator.json")["targets"]
    points = [to_local(p, ref) for p in [plan["start"], *plan["waypoints"]]]
    points = [(x - faults.get("boat_east_m", 0), y) for x, y in points]
    elapsed = faults.get("delay_s", 0.0)
    gaps = []
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        for t in truth:
            x, y = t["enu"][:2]
            fraction = max(
                0,
                min(
                    1,
                    ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1]))
                    / (length**2 or 1),
                ),
            )
            when = elapsed + fraction * length / plan["speed_m_s"]
            x += (
                faults.get("motion_m", 0)
                * math.sin(1.3 * when)
                * math.cos(t["marker_id"])
            )
            gaps.append(segment_distance((x, y), a, b) - 0.24)
        elapsed += length / plan["speed_m_s"]
    return min(gaps)


def replay_rows(root):
    for d in sorted((root / "replays").iterdir()):
        faults = read(d / "faults.json")
        scores = read(d / "scores.json")
        layout = faults.get("layout", "built-in")
        row = dict(
            case=d.name,
            layout=layout,
            seed=faults.get("seed", 0),
            faults=" ".join(
                f"{k}={v}" for k, v in faults.items() if k not in ("seed", "layout")
            )
            or "default",
        )
        for name in ("baseline", "raw", "adjusted"):
            r = scores[name]
            data = {
                k: r[k]
                for k in (
                    "targets",
                    "unique",
                    "tracks",
                    "switches",
                    "refusals",
                    "rejected_detections",
                    "projected_targets",
                    "projected",
                    "opportunities",
                    "inside_raw_ellipse",
                    "frames",
                    "expected_frames",
                )
            }
            for key in (
                "duplicates",
                "merged",
                "missing",
                "false_tracks",
                "not_unique",
            ):
                data[key] = len(r[key])
            for key in (
                "final_m",
                "projected_m",
                "pair_error_m",
                "withheld_m",
                "major_m",
            ):
                values = r[key]
                data[key + "_coverage"] = f"{values['n']}/{values['total']}"
                for field in ("median", "p95", "maximum"):
                    data[key + "_" + field] = values[field]
                if "bias_en_m" in values:
                    data[key + "_east"], data[key + "_north"] = values["bias_en_m"] or [
                        None,
                        None,
                    ]
            if name != "adjusted":
                for field in ("cpu_s", "p95_ms", "worker_peak_kib"):
                    data[field] = r["performance"][field]
                report = read(d / name / "report.json")
                data["survey_issues"] = " ".join(
                    sorted(
                        {
                            item["reason"].split()[0]
                            for item in report["diagnostics"]
                            if item.get("kind") == "survey"
                        }
                    )
                )
            data["detection_issues"] = " ".join(
                f"{k}={v}" for k, v in r["diagnostics"].items()
            )
            if name == "adjusted":
                data["fit"] = "applied" if r["applied"] else " | ".join(r["conflicts"])
            plans = read(d / (name + "-plans.json"), {})
            for task in ("gate", "slalom", "channel"):
                case = root / layout / (d.name + "-" + name + "-" + task)
                plan = plans.get(task)
                data[task] = (
                    "not attempted"
                    if plan is None
                    else "generated"
                    if plan["generated"]
                    else "refused " + " | ".join(plan["reasons"])
                )
                if plan and plan["generated"]:
                    data[task + "_centreline_m"] = route_margin(
                        d, read(case / "generation.json")["draft"], faults
                    )
            row.update({name + "_" + k: v for k, v in data.items()})
        yield row


def response(path):
    result = read(path)
    return result["state"] if result else "no result"


def motion_rows(root):
    for d in sorted((root / "motion").iterdir()):
        report = read(d / "report.json", {})
        result = read(d / "evaluation.json", {})
        session = read(d / "session.json", {})
        water = read(d / "runtime/generated-worlds/water.json", {})
        row = dict(
            run=d.name,
            water=water.get("preset"),
            approved=(d / "approval.json").exists(),
            upload=response(d / "upload-result.json"),
            start=response(d / "start-result.json"),
            vehicle=session.get("status", {}).get("state"),
            outcome=report.get("actual_motion", "no result"),
            evidence=result.get("physics_samples"),
            clearance_m=result.get("minimum_clearance_m"),
            elapsed_s=result.get("elapsed_s"),
            settled=result.get("finish_settled"),
            cleared=" ".join(x["id"] for x in result.get("passages", [])),
        )
        failures = result.get("failures", []) + result.get("missing_evidence", [])
        reason = report.get("reason", "")
        # Older runner output grouped HTTP refusals with unavailable evidence.
        if reason.startswith(("approve 4", "upload 4", "start 4")):
            stage = reason.split()[0]
            if stage != "approve":
                row[stage] = "refused"
            row["outcome"] = "operation_rejected"
            try:
                detail = json.loads(reason.split(": ", 1)[1])["detail"]
                if isinstance(detail, dict) and "errors" in detail:
                    failures.extend(e["reason"] for e in detail["errors"])
                else:
                    failures.append(str(detail))
            except (KeyError, TypeError, IndexError, ValueError):
                failures.append(reason)
        if result.get("physics_samples"):
            row["contacts"] = "contact recorded" in failures
            row["stern_reversal"] = any("reversed cleared" in x for x in failures)
            row["wrong_side"] = any("wrong passing side" in x for x in failures)
        if session.get("status", {}).get("state") == "failed":
            failures.append(session["status"]["detail"])
        if not failures and "reason" in report:
            failures.append(report["reason"][:110])
        row["issues"] = " | ".join(map(str, failures or report.get("diagnostics", [])))
        # Compare against identical disarmed spawn, before any Channel reset.
        truth = d / "runtime/runs/survey/truth.jsonl"
        if truth.exists():
            heave, roll, marker = [], [], []
            with truth.open("rb") as stream:
                for index, line in enumerate(stream):
                    if index > 40000:
                        break
                    if index < 20000 or index % 100:
                        continue
                    poses = {v["name"]: v["pose"] for v in json.loads(line)["poses"]}
                    heave.append(poses["blueboat/base_link"][2])
                    roll.append(poses["blueboat/base_link"][3])
                    marker.append(poses["dodge_gate_a_red"][2])
            for label, values in zip(
                ("heave_range_m", "roll_range_rad", "red_buoy_z_range_m"),
                (heave, roll, marker),
            ):
                if values:
                    row[label] = max(values) - min(values)
        yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    table(args.root / "paired.csv", list(replay_rows(args.root)))
    table(args.root / "motion.csv", list(motion_rows(args.root)))
