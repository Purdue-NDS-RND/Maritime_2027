"""Change only the saved sensor stream. Never refit a clock to targets."""

import argparse
import shutil
from pathlib import Path

import numpy as np
from maritime_perception.replay import line
from perception_synthetic.rendered import records_from_session
from scipy.spatial.transform import Rotation
from survey_compare import SIM, read, write_json


def variants():
    for axis in ("exposure", "pose"):
        for shift in (-50, -20, 20, 50):
            yield {axis + "_ms": shift}
    yield {"jitter_ms": 15}
    yield {"height_m": 0.2}
    yield {"yaw_deg": 1}
    yield {"gps_m": 0.12}
    yield {"height_m": 0.2, "gps_m": 0.08, "jitter_ms": 10, "miss_fraction": 0.15}


def create(src, out, f):
    session = out / "session"
    session.mkdir(parents=True)
    shutil.copyfile(src / "session/config.json", session / "config.json")
    events = records_from_session(src / "session")
    rng = np.random.default_rng(901)
    kept = set()
    for e in events:
        d = e["data"]
        if e["kind"] == "frame":
            d["stamp_ns"] += round(
                1e6 * (f.get("exposure_ms", 0) + rng.normal(0, f.get("jitter_ms", 0)))
            )
            d["published_ns"] += 100000000
            d["detections"] = [
                det
                for det in d["detections"]
                if rng.random() >= f.get("miss_fraction", 0)
            ]
            kept.update(det["id"] for det in d["detections"])
        else:
            d["stamp_ns"] += f.get("pose_ms", 0) * 1000000
            d["position_enu_m"] = (
                np.asarray(d["position_enu_m"])
                + [*rng.normal(0, f.get("gps_m", 0), 2), f.get("height_m", 0)]
            ).tolist()
            d["quaternion_xyzw"] = (
                (
                    Rotation.from_euler("z", f.get("yaw_deg", 0), degrees=True)
                    * Rotation.from_quat(d["quaternion_xyzw"])
                )
                .as_quat()
                .tolist()
            )
    # Buffer before interpolation. Preserve the original timestamps of other events.
    pending = iter(e for e in events if e["kind"] == "vehicle_state")
    last = -1
    with (session / "measurements.jsonl").open("x") as stream:
        for e in events:
            if e["kind"] != "frame":
                continue
            while last < e["data"]["stamp_ns"]:
                pose = next(pending, None)
                if pose is None:
                    break
                stream.write(line(pose))
                last = pose["data"]["stamp_ns"]
            stream.write(line(e))
    test = read(src / "evaluator.json")
    test["labels"] = {k: v for k, v in test["labels"].items() if k in kept}
    write_json(out / "evaluator.json", test)
    write_json(out / "faults.json", dict(**f, seed=901, source=src.name))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--budget", action="store_true")
    args = p.parse_args()
    if not args.root.resolve().is_relative_to((SIM / "logs").resolve()):
        p.error("use ignored logs")
    if args.budget:
        for pattern in ("dogleg", "overlap"):
            src = args.root / "live/replays" / pattern
            dest = args.root / "budget/replays" / (pattern + "35")
            session = dest / "session"
            session.mkdir(parents=True)
            shutil.copyfile(src / "session/config.json", session / "config.json")
            events = records_from_session(src / "session")
            start = next(e["data"]["stamp_ns"] for e in events if e["kind"] == "frame")
            last = max(
                i
                for i, e in enumerate(events)
                if e["kind"] == "frame" and e["data"]["stamp_ns"] - start <= 35674000000
            )
            events = events[: last + 1]
            (session / "measurements.jsonl").write_text("".join(map(line, events)))
            frames = [e["data"] for e in events if e["kind"] == "frame"]
            test = read(src / "evaluator.json")
            retained = {d["id"] for frame in frames for d in frame["detections"]}
            test.update(
                frames=len(frames),
                opportunities=len(retained),
                labels={key: test["labels"][key] for key in retained},
            )
            write_json(dest / "evaluator.json", test)
            write_json(dest / "faults.json", {"source": pattern, "budget_s": 35.674})
        raise SystemExit
    for i, f in enumerate(variants()):
        create(
            args.root / "replays/rendered",
            args.root / "sensitivity/replays" / f"rgb{i:02}",
            f,
        )
