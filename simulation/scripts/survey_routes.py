"""Operator strip experiments and additional sensor trials, generated pixels only."""

import argparse
import math
from copy import deepcopy
from pathlib import Path

import numpy as np
from maritime_perception.multiview import Survey, geometry
from maritime_perception.replay import line
from perception_synthetic.iris_course import course_inputs, measurement_session
from perception_synthetic.rendered import records_from_session
from scipy.spatial.transform import Rotation
from survey_compare import SIM, read, write_json
from survey_matrix import prepare
from survey_v3 import extract


def route_cases():
    for seed in (7, 37):
        for pattern in ("straight", "parallel", "cross", "fixed", "revisit"):
            yield {"pattern": pattern, "seed": seed}
        for gps in (0.04, 0.08, 0.12, 0.2):
            yield {"gps_m": gps, "seed": seed}
        for key, value in [
            ("pitch_deg", 1),
            ("angular_sd_deg", 0.5),
            ("reference_px", -6),
            ("jitter_m", 0.2),
            ("height_m", 0.2),
        ]:
            yield {key: value, "seed": seed}
    for speed in (0.6, 2):
        for shift in (-50, -20, 0, 20, 50):
            yield {"pattern": "straight", "speed_m_s": speed, "shift_ms": shift}
    for key, values in {
        "altitude_m": [4.5, 5.5],
        "spacing_m": [2, 6, 8],
        "interval_s": [0.2, 1],
        "angle_deg": [15, 30, 45],
        "turn_s": [2.5],
        "feature_m": [0.25],
        "surface_m": [-0.2, 0.2],
        "shift_ms": [-50, -20, 20, 50],
    }.items():
        for value in values:
            yield {"pattern": "parallel", key: value}
    yield {"pattern": "cross", "feature_m": 0.25, "lean_m": 0.12}
    yield {
        "pattern": "parallel",
        "gps_m": 0.08,
        "angular_sd_deg": 0.4,
        "height_m": 0.1,
        "jitter_m": 0.05,
        "noise_px": 4,
    }
    yield {"pattern": "course", "interval_s": 1.0}
    yield {"pattern": "course", "interval_s": 0.5, "angle_deg": 45}


def waypoints(pattern, spacing, aim=None):
    # Operator defines a 20 x 8 m gate strip and optional larger course strips.
    s = spacing / 2
    if pattern == "overlap":
        return [
            (4, 1),
            (-76, 1),
            (-76, -18),
            (4, -18),
            (4, -10),
            (-76, -10),
            (-76, -2),
            (4, -2),
        ]
    if pattern == "course":
        return [(4, 0), (-76, 0), (-76, -9), (-36, -9), (-36, -18), (-76, -18)]
    if pattern == "straight":
        return [(2, 0), (-18, 0)]
    if pattern == "parallel":
        return [(2, s), (-18, s), (-18, -s), (2, -s)]
    if pattern == "cross":
        return [(2, s), (-18, -s), (-18, s), (2, -s)]
    return [(2, s), (-18, s), (-18, -s), aim if aim is not None else (-8, -s)]


def trajectory(points, speed, turn, height):
    # Rest-to-rest trapezoids. Ramp up and down on each segment, never teleport.
    legs = []
    total = 0
    for a, b in zip(np.array(points)[:-1], np.array(points)[1:]):
        length = float(np.linalg.norm(b - a))
        ramp = min(turn, length / speed)
        duration = length / speed + ramp
        legs.append((total, duration, ramp, a, (b - a) / length))
        total += duration

    def pose(t):
        t = np.clip(t, 0, total)
        for start, duration, ramp, a, d in legs:
            u = t - start
            if u <= duration + 1e-8:
                distance = speed * (
                    u * u / (2 * ramp)
                    if u < ramp
                    else u - ramp / 2
                    if u <= duration - ramp
                    else duration - ramp - (duration - u) ** 2 / (2 * ramp)
                )
                return [*(a + distance * d), height]
        raise ValueError("trajectory domain")

    return total, pose


def continuous(dest, f, aim=None):
    origin, cal, targets, _ = course_inputs(SIM)
    pattern = f["pattern"]
    points = waypoints(pattern, f.get("spacing_m", 4), aim)
    if "layout" in f:
        # The operator card supplies heading. Only the sensor generator uses
        # the randomized layout, after route selection.
        from random_course import generate
        from survey_compare import cards

        layout = f["layout"]
        forward = np.asarray(cards(layout)["gate"]["steps"][0]["setup"]["direction"])
        forward = forward / np.linalg.norm(forward)
        left = np.array([-forward[1], forward[0]])
        points = [(-x * forward - y * left).tolist() for x, y in points]
        scene = generate(read(SIM / "scenarios/competition.json"), int(layout[4:]))
        for v, obj in zip(targets, scene["buoys"]):
            v["enu"][:2] = [obj["pose"]["x"], obj["pose"]["y"]]
    total, pose = trajectory(
        points, f.get("speed_m_s", 2), f.get("turn_s", 1), f.get("altitude_m", 5)
    )
    dt = f.get("interval_s", 0.5)
    times = np.arange(0, total + 1e-7, dt)
    capture = {"poses": [], "frames": []}
    for t in times:
        stamp = round((t + 1) * 1e9)
        capture["poses"].append(
            {"position": pose(t), "quaternion_xyzw": [0, 0, 0, 1], "sim_ns": stamp}
        )
        capture["frames"].append(
            {"sim_ns": stamp, "width": cal["width"], "height": cal["height"]}
        )
    features = deepcopy(targets)
    for v in features:
        v["enu"][2] = f.get("surface_m", 0) + f.get("feature_m", 0)
        v["enu"][0] += f.get("lean_m", 0)
    session = dest / "session"
    labels, _ = measurement_session(
        session, capture, origin, cal, features, "synthetic", 0
    )
    events = records_from_session(session)
    rng = np.random.default_rng(f.get("seed", 0))
    for t, event in zip(times, events[::2]):
        event["data"]["position_enu_m"] = pose(t + f.get("shift_ms", 0) / 1000)
    for event in events:
        row = event["data"]
        if event["kind"] == "frame":
            for v in row["detections"]:
                v["pixel_uv"] = (
                    np.asarray(v["pixel_uv"]) + rng.normal(0, f.get("noise_px", 1), 2)
                ).tolist()
                v["pixel_covariance"] = [[1, 0], [0, 1]]
        else:
            row["position_enu_m"] = (
                np.asarray(row["position_enu_m"])
                + rng.normal(
                    [0, 0, f.get("height_m", 0)],
                    [f.get("gps_m", 0)] * 2 + [f.get("jitter_m", 0)],
                )
            ).tolist()
            row["quaternion_xyzw"] = (
                Rotation.from_euler(
                    "xyz", rng.normal(0, f.get("angular_sd_deg", 0), 3), degrees=True
                )
                .as_quat()
                .tolist()
            )
    (session / "measurements.jsonl").write_text("".join(map(line, events)))
    config = read(session / "config.json")
    if "angle_deg" in f:
        config["projection_limits"]["minimum_down_cosine"] = math.cos(
            math.radians(f["angle_deg"])
        )
    write_json(session / "config.json", config)
    write_json(
        dest / "faults.json",
        dict(**f, points=points, duration_s=total, interval_default_s=0.5),
    )
    write_json(
        dest / "evaluator.json",
        {
            "targets": targets,
            "labels": labels,
            "frames": len(times),
            "opportunities": len(labels),
        },
    )


def aim_from_prefix(session):
    _, frames = extract(session)
    survey = Survey("plane")
    # First 11 s only, no data from the return leg.
    for stamp, _, rays, _ in frames:
        if stamp - frames[0][0] > 11e9:
            break
        survey.step(stamp, rays)
    candidates = [
        b
        for b in survey.landmarks
        if -18 <= b.plane.mean[0] <= -4 and not b.plane.ambiguous
    ]
    if not candidates:
        return None
    target = min(candidates, key=lambda b: geometry(b.views)["pairs"]).plane.mean
    # End on a 10 m arc to keep the same time budget as the fixed revisit.
    dy = float(np.clip(target[1] + 2, -2, 4))
    return (-18 + math.sqrt(100 - dy * dy), -2 + dy)


def build(dest, f):
    if "pattern" in f:
        aim = None
        if f["pattern"] == "revisit":
            aim = aim_from_prefix(
                dest.parent
                / (dest.name[:-3] + f"{int(dest.name[-3:]) - 1:03}")
                / "session"
            )
        continuous(dest, f, aim)
    else:
        prepare(dest, f)
        if "pitch_deg" in f or "angular_sd_deg" in f:
            session = dest / "session"
            events = records_from_session(session)
            rng = np.random.default_rng(f["seed"] + 501)
            for event in events:
                if event["kind"] == "vehicle_state":
                    d = event["data"]
                    angles = rng.normal(
                        [0, f.get("pitch_deg", 0), 0], f.get("angular_sd_deg", 0), 3
                    )
                    d["quaternion_xyzw"] = (
                        (
                            Rotation.from_euler("xyz", angles, degrees=True)
                            * Rotation.from_quat(d["quaternion_xyzw"])
                        )
                        .as_quat()
                        .tolist()
                    )
            (session / "measurements.jsonl").write_text("".join(map(line, events)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--final", action="store_true")
    p.add_argument("--extended", action="store_true")
    args = p.parse_args()
    if not args.root.resolve().is_relative_to((SIM / "logs").resolve()):
        p.error("use ignored logs")
    if args.extended:
        cases = [
            {
                "layout": layout,
                "pattern": pattern,
                "seed": seed,
                "gps_m": 0.08,
                "height_m": 0.1,
            }
            for layout in ("seed45", "seed72", "seed93")
            for seed in (7, 37)
            for pattern in ("straight", "parallel", "cross")
        ]
        cases.extend(
            {
                "pattern": "overlap",
                "altitude_m": 4.5,
                "interval_s": 1.0,
                "angle_deg": limit,
            }
            for limit in (45, 75)
        )
        for i, f in enumerate(cases):
            continuous(args.root / "replays" / f"area{i:02}", f)
        raise SystemExit
    cases = (
        route_cases()
        if not args.final
        else [
            {
                "layout": "seed117",
                "seed": seed,
                "gps_m": 0.08,
                "height_m": 0.1,
                "yaw_deg": 0.5,
                "noise_px": 1,
            }
            for seed in (19, 61, 97)
        ]
    )
    for i, f in enumerate(cases):
        dest = args.root / "replays" / (("test" if args.final else "route") + f"{i:03}")
        build(dest, f)
        print(dest.name, f, flush=True)
