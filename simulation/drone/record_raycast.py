"""Record matched-clock Gazebo camera frame timestamps and Iris model poses."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
from threading import Condition


IMAGE_TOPIC = "/iris/down_camera/image"
POSE_TOPIC = "/world/iris_competition/dynamic_pose/info"
ASSETS = Path(__file__).resolve().parent
ASSET_FILES = {"scenarios/competition.json": "competition.json",
               "drone/flat_course.sdf": "flat_course.sdf", "drone/down_camera.sdf": "down_camera.sdf"}


def stamp_ns(message):
    if not message.HasField("header") or not message.header.HasField("stamp"):
        return None
    stamp = message.header.stamp
    if stamp.sec < 0 or not 0 <= stamp.nsec < 1_000_000_000:
        return None
    return stamp.sec*1_000_000_000+stamp.nsec


def record(frame_count, timeout):
    from gz.msgs10.image_pb2 import Image
    from gz.msgs10.pose_v_pb2 import Pose_V
    from gz.transport13 import Node

    condition = Condition()
    frames, poses, errors = [], deque(maxlen=8192), []
    model_id = None

    def append(rows, row):
        if rows and row["sim_ns"] < rows[-1]["sim_ns"]:
            errors.append("Gazebo time moved backwards; start a new simulator run.")
        elif not rows or row["sim_ns"] > rows[-1]["sim_ns"]:
            rows.append(row)
        condition.notify()

    def image(message):
        stamp = stamp_ns(message)
        with condition:
            if stamp is not None and poses and stamp >= poses[0]["sim_ns"] and len(frames) < frame_count:
                append(frames, dict(sim_ns=stamp, width=message.width, height=message.height))

    def pose(message):
        nonlocal model_id
        stamp = stamp_ns(message)
        if stamp is None:
            return
        matches = [item for item in message.pose if item.name == "iris"]
        with condition:
            if len(matches) > 1 or (matches and model_id is not None and matches[0].id != model_id):
                errors.append("Iris pose identity changed or is ambiguous.")
                condition.notify()
            elif matches:
                item = matches[0]
                model_id = item.id
                p, q = item.position, item.orientation
                append(poses, dict(sim_ns=stamp, position=[p.x, p.y, p.z], quaternion_xyzw=[q.x, q.y, q.z, q.w]))

    node = Node()
    if not node.subscribe(Pose_V, POSE_TOPIC, pose):
        raise SystemExit(f"Cannot subscribe to {POSE_TOPIC}")
    try:
        if not node.subscribe(Image, IMAGE_TOPIC, image):
            raise SystemExit(f"Cannot subscribe to {IMAGE_TOPIC}")
        try:
            with condition:
                completed = condition.wait_for(lambda: errors or
                    (len(frames) == frame_count and poses[-1]["sim_ns"] >= frames[-1]["sim_ns"]), timeout)
                if errors:
                    raise SystemExit(errors[0])
                if not completed:
                    raise SystemExit(f"Timed out after {len(frames)} camera frames and {len(poses)} Iris poses. "
                                     "Check the simulator is running and unpaused.")
                return dict(frames=list(frames), poses=list(poses),
                            asset_sha256={key: hashlib.sha256((ASSETS/name).read_bytes()).hexdigest()
                                          for key, name in ASSET_FILES.items()})
        finally:
            node.unsubscribe(IMAGE_TOPIC)
    finally:
        node.unsubscribe(POSE_TOPIC)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--timeout", type=float, default=30., help="Wall time limit in seconds")
    args = parser.parse_args()
    if not 1 <= args.frames <= 600 or not 0 < args.timeout <= 180:
        parser.error("choose 1–600 frames and a timeout above 0 and at most 180 seconds")
    print(json.dumps(record(args.frames, args.timeout), allow_nan=False))


if __name__ == "__main__":
    main()
