"""Simulated ground-tag centres from rendered RGB and SITL navigation only."""

import json

import numpy as np
from scipy.spatial.transform import Rotation

from maritime_perception.replay import line, write_json
from .generator import EPOCH_NS, diagonal
from .iris_course import course_inputs, measurement_session


def centre(corners):
    # Projective centre of a plane square. A box midpoint is diagnostic only.
    a, b, c, d = np.column_stack((corners, np.ones(4)))
    p = np.cross(np.cross(a, c), np.cross(b, d))
    if abs(p[2]) < 1e-8:
        raise ValueError("degenerate tag")
    return (p[:2] / p[2]).tolist()


def navigation(telemetry):
    attitudes = {}
    poses = []
    for row in telemetry:
        stamp = row["time_boot_ms"]
        if row["mavpackettype"] == "ATTITUDE":
            attitudes[stamp] = Rotation.from_euler(
                "ZYX", [row["yaw"], row["pitch"], row["roll"]]
            )
        if row["mavpackettype"] == "LOCAL_POSITION_NED" and stamp in attitudes:
            # NED/FRD to ENU/FLU. SITL local origin at the SDF datum,
            # verified from the stationary takeoff sample, not relative_alt.
            orientation = (
                Rotation.from_matrix([[0, 1, 0], [1, 0, 0], [0, 0, -1]])
                * attitudes[stamp]
                * Rotation.from_euler("x", np.pi)
            )
            poses.append(
                dict(
                    sim_ns=stamp * 1000000,
                    position=[row["y"], row["x"], -row["z"]],
                    quaternion_xyzw=orientation.as_quat().tolist(),
                )
            )
    return poses


def recorded_session(directory, session):
    def records(name):
        return [json.loads(s) for s in (directory / name).read_text().splitlines()]

    frames = records("images.jsonl")
    poses = navigation(records("telemetry.jsonl"))
    origin, cal, targets, _ = course_inputs("simulation")
    buoy_ids = {target["marker_id"] for target in targets}
    if any(f["shape"] != [cal["height"], cal["width"], 3] for f in frames):
        raise ValueError("unexpected RGB domain")
    # Use Iris session defaults with no generated detections or model poses.
    capture = dict(
        poses=poses,
        frames=[
            dict(sim_ns=f["sim_ns"], width=cal["width"], height=cal["height"])
            for f in frames
        ],
    )
    measurement_session(session, capture, origin, cal, [], "gazebo", 0)
    by_stamp = {f["sim_ns"]: f for f in frames}
    labels = {}
    records_in = records_from_session(session)
    with (session / "measurements.jsonl").open("w") as out:
        for row in records_in:
            data = row["data"]
            if row["kind"] == "vehicle_state":
                data["shared_model_id"] = "sitl_local_ned"
            else:
                frame = by_stamp[data["stamp_ns"] - EPOCH_NS]
                for tag, corners in frame["tags"].items():
                    if int(tag) not in buoy_ids:
                        continue
                    key = data["id"] + "_" + str(len(data["detections"]))
                    data["detections"].append(
                        dict(
                            id=key,
                            class_id="buoy",
                            pixel_uv=centre(corners),
                            pixel_covariance=diagonal([1, 1]),
                            reference_method="water_centre",
                        )
                    )
                    labels[key] = int(tag)
            out.write(line(row))
    write_json(session.parent / "decoded-tags.json", labels)
    return labels


def records_from_session(session):
    return [
        json.loads(s) for s in (session / "measurements.jsonl").read_text().splitlines()
    ]
