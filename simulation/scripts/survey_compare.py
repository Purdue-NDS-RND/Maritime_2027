"""Score finished maps and prepare reviewed simulation-only route cases."""

import argparse
from collections import defaultdict
from copy import deepcopy
import json
import math
from pathlib import Path

import numpy as np

from random_course import generate, REFERENCE
from gcs.app.course_files import load_course, save_course
from gcs.app.imports import import_points
from gcs.app.run_builder import generate_run
from gcs.app.sessions import SessionWorkspace
from shared.geometry import to_gps, to_local
from perception_synthetic.map_score import evaluate
from maritime_perception.adjustment import adjust
from maritime_perception.replay import write_json

SIM = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text())


# Simulated organizer sheet, rounded to centimetres. No official measurements.
WIDTHS = {
    "built-in": [4, 4],
    "seed45": [4.20, 4.47],
    "seed72": [3.75, 4.21],
    "seed93": [3.39, 3.79],
}
# Manually selected starts, finishes and course bearings for additional cards.
EXTRA = {
    "seed72": ([-14, -7], [-59, -27], [-62, -28], [-61, -56], [-0.89, -0.45], [0, -1]),
    "seed93": (
        [-13, 8],
        [-46, 32],
        [-46, 49],
        [-60, 26],
        [-0.85, 0.53],
        [-0.52, -0.85],
    ),
}


def cards(layout):
    fixture = read(SIM / "scripts/survey_cards.json")
    if layout in fixture:
        return fixture[layout]
    runs = fixture["built-in"]
    gate, exit, start, finish, heading, channel = EXTRA[layout]
    for task, end in zip(("gate", "slalom", "channel"), (gate, exit, finish)):
        run = runs[task]
        run["planning_area"] = [
            to_gps(x, y, REFERENCE)
            for x, y in [(-95, -95), (25, -95), (25, 95), (-95, 95)]
        ]
        if task == "channel":
            run["start"] = to_gps(*start, REFERENCE)
        run["steps"][0]["setup"].update(
            direction=channel if task == "channel" else heading,
            finish=to_gps(*end, REFERENCE),
        )
    return runs


def mock_inputs(root, layout):
    """Simulate separate operator observations of the six non-tagged props."""
    scene = read(SIM / "scenarios/competition.json")
    if layout != "built-in":
        scene = generate(scene, int(layout[4:]))
    directory = root / layout
    directory.mkdir(exist_ok=True)
    write_json(directory / "scenario.json", scene)
    rng = np.random.default_rng(992)
    points = []
    for o in scene["buoys"] + scene["props"]:
        kind = (
            "buoy"
            if o in scene["buoys"]
            else "detector"
            if o.get("kind") == "detector"
            else "obstacle"
        )
        points.append(
            dict(
                id=o["name"],
                object_type=kind,
                category=o["category"],
                **to_gps(o["pose"]["x"], o["pose"]["y"], REFERENCE),
            )
        )
    ideal = import_points(
        json.dumps(dict(geographic_reference=REFERENCE, points=points))
    )
    props = deepcopy(ideal["buoys"][23:])
    for p in props:
        en = np.asarray(to_local(p["centre"], REFERENCE)) + rng.normal(0, 0.05, 2)
        p["centre"] = to_gps(*en, REFERENCE)
    roles = {i: (p["id"], p["category"]) for i, p in enumerate(points[:23], 1)}
    write_json(directory / "manual.json", dict(roles=roles, props=props))
    return ideal, roles, props


def confirmed_tags(report, decisions, tags):
    # This is a mock operator lookup of decoded tag observations. Do not
    # nearest-neighbour match a surveyed position against a physical map.
    by_track = defaultdict(set)
    for frame in decisions:
        for d in frame:
            if d["status"] in ("initiated", "matched"):
                by_track[d["track_id"]].add(tags[d["detection_id"]])
    by_tag = defaultdict(list)
    for t in report["tracks"]:
        for k in by_track[t["id"]]:
            by_tag[k].append(t)
    return {
        k: v[0]["id"]
        for k, v in by_tag.items()
        if k
        and len(v) == 1
        and v[0]["association_status"] == "confirmed"
        and len(by_track[v[0]["id"]]) == 1
    }


def specification(report, matched, layout, wrong):
    pairs = []
    for (a, b), width in zip([(2, 6 if wrong else 3), (4, 5)], WIDTHS[layout]):
        pairs.append(
            dict(
                ids=[matched.get(a, "unmatched"), matched.get(b, "unmatched")],
                distance_m=width,
                reference="centres",
                sigma_m=0.02,
                confirmed=a in matched and b in matched,
            )
        )
    return dict(
        survey_id=report["survey_id"],
        revision=report["revision"],
        source="simulated gate sheet " + layout,
        distances=pairs,
    )


def score_case(directory):
    test = read(directory / "evaluator.json")
    truth = {t["marker_id"]: t["enu"][:2] for t in test["targets"]}
    faults = read(directory / "faults.json")
    layout = faults.get("layout", "built-in")
    results = {}
    for name in ["baseline", "raw"]:
        d = directory / name
        report, decisions, obs = [
            read(d / (key + ".json")) for key in ("report", "decisions", "observations")
        ]
        reports = [dict(diagnostics=f, tracks=report["tracks"]) for f in decisions]
        matched = confirmed_tags(report, decisions, read(directory / "tags.json"))
        write_json(d / "operator.json", matched)
        spec = specification(report, matched, layout, faults.get("wrong_match", False))
        excluded = [m["ids"] for m in spec["distances"] if m["confirmed"]]

        def metrics(points):
            result = evaluate(truth, test["labels"], reports, obs, points, excluded)
            result.update(
                performance=read(d / "performance.json"),
                frames=len(reports),
                expected_frames=test["frames"],
                opportunities=test["opportunities"],
            )
            # Independent delayed boat-relative gate-centre margin proxy.
            if 2 in matched and 3 in matched:
                en = points or {
                    t["id"]: t["position_enu_m"][:2] for t in report["tracks"]
                }
                mid = np.mean([en[matched[k]] for k in (2, 3)], axis=0)
                mid[0] -= faults.get("boat_east_m", 0)
                result["gate_centre_to_surface_m"] = (
                    min(
                        math.dist(
                            mid,
                            [
                                truth[k][0]
                                + faults.get("motion_m", 0)
                                * math.sin(1.3 * faults.get("delay_s", 0))
                                * math.cos(k),
                                truth[k][1],
                            ],
                        )
                        for k in (2, 3)
                    )
                    - 0.24
                )
            return result

        results[name] = metrics(None)
        if name == "raw":
            fit = adjust(report, spec) if report["tracks"] else None
            if fit:
                write_json(d / "fit.json", fit)
            results["adjusted"] = metrics(
                {p["id"]: p["adjusted_enu_m"][:2] for p in fit["points"]}
                if fit
                else None
            )
            results["adjusted"].update(
                applied=bool(fit and fit["applied"]),
                conflicts=fit["conflicts"] if fit else ["empty"],
            )
    write_json(directory / "scores.json", results)
    return results


def review(directory, variant, roles, props):
    d = directory / ("raw" if variant == "adjusted" else variant)
    payload = read(d / ("fit.json" if variant == "adjusted" else "report.json"))
    workspace = SessionWorkspace()
    state = workspace.import_course(load_course(json.dumps(payload)), 0)
    m = state["map"]
    ids = {v: roles[int(k)] for k, v in read(d / "operator.json").items()}
    if variant == "adjusted":
        from gcs.app.track_reports import gps

        for p, item in zip(m["buoys"], payload["points"]):
            p["centre"] = gps(item["adjusted_wgs84"])
    for p in m["buoys"]:
        if p["id"] in ids:
            p["id"], p["category"] = ids[p["id"]]
            p["object_type"] = "buoy"
    m["obstacles"] = props
    state = workspace.edit(dict(revision=state["revision"], map=m))
    course = save_course(state)
    assert load_course(json.dumps(course))["map"] == m
    return course, m


def plan(root, directory, variant, layout, roles, props, ideal):
    if variant == "ideal":
        course = m = ideal
    else:
        course, m = review(directory, variant, roles, props)
    output = {}
    for task, run in cards(layout).items():
        prefix = "ideal" if variant == "ideal" else directory.name + "-" + variant
        case = root / layout / (prefix + "-" + task)
        case.mkdir(exist_ok=True)
        write_json(case / "survey.json", course)
        result = generate_run(m, run)
        write_json(case / "generation.json", result)
        output[task] = dict(
            generated=result["success"],
            reasons=result["diagnostics"],
            motion="not_executed",
        )
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--plan", nargs="*", default=[])
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not args.root.resolve().is_relative_to((SIM / "logs").resolve()):
        raise ValueError("keep evidence under simulation/logs")
    inputs = {layout: mock_inputs(args.root, layout) for layout in WIDTHS}
    for layout in WIDTHS:
        ideal, roles, props = inputs[layout]
        if "ideal" in args.plan:
            plan(args.root, None, "ideal", layout, roles, props, ideal)
    for d in sorted((args.root / "replays").iterdir()):
        scores = score_case(d)
        print(
            d.name,
            *[scores[v]["unique"] for v in ("baseline", "raw", "adjusted")],
            flush=True,
        )
        if d.name in args.plan or "all" in args.plan:
            layout = read(d / "faults.json").get("layout", "built-in")
            ideal, roles, props = inputs[layout]
            for variant in scores:
                if args.resume and (d / (variant + "-plans.json")).exists():
                    continue
                if not scores[variant]["tracks"]:
                    result = {
                        key: dict(
                            generated=False,
                            reasons=["empty survey"],
                            motion="not_executed",
                        )
                        for key in cards(layout)
                    }
                else:
                    result = plan(args.root, d, variant, layout, roles, props, ideal)
                write_json(d / (variant + "-plans.json"), result)


if __name__ == "__main__":
    main()
