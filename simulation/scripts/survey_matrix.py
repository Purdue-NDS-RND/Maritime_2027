"""Create immutable synthetic inputs and pair an archived core with the current one."""

import argparse
import json
import math
import multiprocessing
from pathlib import Path
import resource
import sys
import time

import numpy as np
from scipy.spatial.transform import Rotation

from random_course import generate
from perception_synthetic.iris_course import (
    course_inputs,
    measurement_session,
    scripted_capture,
)
from perception_synthetic.profile import apply_profile
from perception_synthetic.rendered import recorded_session, records_from_session
from maritime_perception.replay import write_json, line

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "simulation"


def cases():
    for layout in ["built-in", "seed45", "seed72", "seed93"]:
        for seed in [0, 37]:
            for height in [0.0, 0.2]:
                yield dict(layout=layout, seed=seed, height_m=height)
    for key, values in dict(
        height_m=[-0.5, -0.2, -0.1, 0.1, 0.5],
        water_m=[0.2],
        jitter_m=[0.05],
        rise_m=[0.3],
        gps_m=[0.12],
        east_m=[0.5],
        east_drift_m=[0.5],
        tilt_deg=[1],
        yaw_deg=[1],
        noise_px=[0, 4],
        reference_px=[6],
        miss_fraction=[0.25],
        occluded_id=[2],
        clutter=[True],
        burst=[True],
        gap=[True],
        reorder=[True],
        stale=[True],
        reconnect=[True],
        origin_reset=[True],
        clock_ms=[40],
        clock_jitter_ms=[15],
        rate_noise_rad_s=[0.2],
        close=[True],
        motion_m=[0.25, 0.6],
        wrong_match=[True],
    ).items():
        for value in values:
            yield {key: value}
    for angle in [30, 45]:
        for height in [0, 0.2]:
            yield dict(angle_deg=angle, height_m=height)
    for speed in [0.6, 2.0]:
        for shift in [-50, -20, 0, 20, 50]:
            yield dict(speed_m_s=speed, shift_ms=shift)
    for seed in [13, 37, 81]:
        yield dict(
            seed=seed,
            height_m=0.1,
            noise_px=4,
            miss_fraction=0.15,
            burst=True,
            motion_m=0.15,
            east_drift_m=0.25,
            yaw_deg=1,
            clutter=True,
        )
    yield dict(east_m=0.5, boat_east_m=0.5, delay_s=60)
    yield dict(east_m=0.5, boat_east_m=-0.2, delay_s=60, motion_m=0.2)


def path(t, speed):
    # Smooth constant-speed circle, 5 m radius. Includes a continuous yaw turn.
    a = t * speed / 5
    return [-10 + 5 * math.cos(a), 5 * math.sin(a), 5.0], Rotation.from_euler(
        "z", a + math.pi / 2
    ).as_quat().tolist()


def prepare(dest, f, recording=None):
    origin, cal, targets, _ = course_inputs(SIM)
    config = json.loads((SIM / "scenarios/competition.json").read_text())
    layout = f.get("layout", "built-in")
    if layout != "built-in":
        config = generate(config, int(layout[4:]))
    if f.get("close"):
        config["buoys"][2]["pose"].update(x=-10.716, y=1.5)
    for target, obj in zip(targets, config["buoys"]):
        target["enu"][:2] = [obj["pose"]["x"], obj["pose"]["y"]]
    session = dest / "session"
    if recording:
        labels = recorded_session(recording, session)
    else:
        capture = scripted_capture(cal, targets)
        if "speed_m_s" in f:
            for pose in capture["poses"]:
                pose["position"], pose["quaternion_xyzw"] = path(
                    pose["sim_ns"] / 1e9, f["speed_m_s"]
                )
        labels, _ = measurement_session(
            session, capture, origin, cal, targets, "synthetic", 0.0
        )
    settings = json.loads((session / "config.json").read_text())
    events = records_from_session(session)
    rng = np.random.default_rng(f.get("seed", 0))
    settings["projection_limits"]["minimum_down_cosine"] = (
        math.cos(math.radians(f["angle_deg"])) if "angle_deg" in f else 0.25
    )
    settings["water_surface"]["up_m"] = f.get("water_m", 0)
    if f.get("rate_noise_rad_s"):
        settings["clocks"]["survey_utc"]["independent_sigma_s"] = 0.02
    kept = []
    frames = 0
    if not recording:
        from perception_synthetic.generator import forward_pixel

        for i, row in enumerate(events):
            d = row["data"]
            n = i // 2
            t = (n + 1) * 0.2
            if row["kind"] == "vehicle_state":
                if "speed_m_s" in f:
                    d["position_enu_m"], d["quaternion_xyzw"] = path(
                        t + f["shift_ms"] * 0.001, f["speed_m_s"]
                    )
                p = d["position_enu_m"]
                p[0] += f.get("east_m", 0) + f.get("east_drift_m", 0) * n / 68
                if "gps_m" in f:
                    p[:2] = (np.array(p[:2]) + rng.normal(0, f["gps_m"], 2)).tolist()
                p[2] += f.get("height_m", 0) + f.get("rise_m", 0) * n / 68
                if "jitter_m" in f:
                    p[2] += rng.normal(0, f["jitter_m"])
                rot = Rotation.from_euler(
                    "xyz", [f.get("tilt_deg", 0), 0, f.get("yaw_deg", 0)], degrees=True
                )
                d["quaternion_xyzw"] = (
                    (rot * Rotation.from_quat(d["quaternion_xyzw"])).as_quat().tolist()
                )
                if "rate_noise_rad_s" in f:
                    d["angular_velocity_enu_rad_s"] = rng.normal(
                        0, f["rate_noise_rad_s"], 3
                    ).tolist()
                if f.get("gap") and 10 <= n < 16:
                    continue
                if f.get("stale") and n >= 48:
                    continue
                if f.get("reorder") and n == 10:
                    d["stamp_ns"] -= 300000000
                if f.get("reconnect") and n >= 40:
                    d["epoch_id"] = "new_boot"
                if f.get("origin_reset") and n >= 40:
                    d["origin_id"] = "new_origin"
            else:
                frames += 1
                if f.get("burst") and 10 <= n < 18:
                    continue
                if "clock_ms" in f or "clock_jitter_ms" in f:
                    d["stamp_ns"] += round(
                        1e6
                        * (
                            f.get("clock_ms", 0)
                            + rng.normal(0, f.get("clock_jitter_ms", 0))
                        )
                    )
                    d["published_ns"] += 100000000
                det = []
                for v in d["detections"]:
                    tag = labels[v["id"]]
                    if tag == f.get("occluded_id") or (
                        "miss_fraction" in f and rng.random() < f["miss_fraction"]
                    ):
                        continue
                    if "motion_m" in f:
                        # Synthetic sensor generation only. Position at survey end stays nominal.
                        pose = capture["poses"][n]
                        loc = targets[tag - 1]["enu"].copy()
                        loc[0] += (
                            f["motion_m"] * math.sin((t - 13.8) * 1.3) * math.cos(tag)
                        )
                        v["pixel_uv"] = forward_pixel(
                            loc,
                            np.asarray(pose["position"]),
                            Rotation.from_quat(pose["quaternion_xyzw"]),
                            cal,
                        )
                    noise = f.get("noise_px", 1)
                    v["pixel_uv"] = (
                        np.asarray(v["pixel_uv"])
                        + rng.normal(0, noise, 2)
                        + [0, f.get("reference_px", 0)]
                    ).tolist()
                    v["pixel_covariance"] = (np.eye(2) * max(0.5, noise) ** 2).tolist()
                    det.append(v)
                if f.get("clutter") and n % 3 == 0:
                    key = "clutter_" + str(n)
                    labels[key] = None
                    det.append(
                        dict(
                            id=key,
                            pixel_uv=[200, 250],
                            pixel_covariance=[[1, 0], [0, 1]],
                            reference_method="water_centre",
                            class_id="buoy",
                        )
                    )
                d["detections"] = det
            kept.append(row)
        events = kept
    else:
        frames = sum(1 for _ in (recording / "images.jsonl").open())
    ids = {
        v["id"] for e in events if e["kind"] == "frame" for v in e["data"]["detections"]
    }
    injected = {k: v for k, v in labels.items() if k in ids}
    write_json(
        dest / "evaluator.json",
        dict(
            targets=targets, labels=injected, frames=frames, opportunities=len(labels)
        ),
    )
    # Mock printed tag IDs are an operator correspondence fixture outside perception.
    write_json(dest / "tags.json", injected)
    write_json(dest / "faults.json", f)
    write_json(session / "config.json", settings)
    (session / "measurements.jsonl").write_text("".join(map(line, events)))


def run_core(args):
    dest, variant = args
    from maritime_perception.pipeline import PerceptionPipeline

    session = dest / "session"
    settings = json.loads((session / "config.json").read_text())
    events = records_from_session(session)
    if variant == "raw":
        apply_profile(settings, events)
        if settings["source_mode"] == "gazebo":
            settings["clocks"]["survey_utc"].update(
                independent_sigma_s=0.02, shared_sigma_s=0.01
            )
    start = time.process_time()
    pipeline = PerceptionPipeline(settings)
    reports, observations, times = [], [], []
    for event in events:
        if event["kind"] == "vehicle_state":
            pipeline.add_state(event["data"])
        else:
            t = time.perf_counter()
            report, ledger = pipeline.process_frame(event["data"])
            times.append(time.perf_counter() - t)
            reports.append(report)
            observations.extend(ledger)
    output = dest / variant
    output.mkdir()
    write_json(
        output / "performance.json",
        dict(
            cpu_s=time.process_time() - start,
            p95_ms=float(np.quantile(times, 0.95)) * 1000,
            worker_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            core=sys.modules["maritime_perception"].__file__,
        ),
    )
    write_json(output / "report.json", reports[-1])
    write_json(output / "decisions.json", [r["diagnostics"] for r in reports])
    write_json(output / "observations.json", observations)
    print(dest.name, variant, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--recording", type=Path)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    base = args.baseline.resolve() / "drone"
    if not (base / "maritime_perception/pipeline.py").exists():
        raise ValueError("need archived baseline")
    if not args.directory.resolve().is_relative_to((SIM / "logs").resolve()):
        raise ValueError("keep evidence under simulation/logs")
    jobs = []
    for n, f in enumerate(cases()):
        dest = args.directory / f"{n:03}"
        prepare(dest, f)
        jobs.append(dest)
    if args.recording:
        dest = args.directory / "rendered"
        prepare(dest, dict(rendered=True), args.recording)
        jobs.insert(0, dest)
    # Fork each pool from the parent before it imports any processing modules.
    for variant, source in (("baseline", base), ("raw", ROOT / "drone")):
        for key in list(sys.modules):
            if key == "maritime_perception" or key.startswith("maritime_perception."):
                del sys.modules[key]
        sys.path.insert(0, str(source))
        with multiprocessing.get_context("fork").Pool(args.workers) as pool:
            pool.map(run_core, [(d, variant) for d in jobs], chunksize=1)
        sys.path.pop(0)


if __name__ == "__main__":
    main()
