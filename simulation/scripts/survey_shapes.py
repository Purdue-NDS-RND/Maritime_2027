"""Diagnostic only. Compare visual marks, boxes and near waterline arcs."""

import argparse
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from maritime_perception.geometry import CameraCalibration, PlaneProjector
from perception_synthetic.iris_course import course_inputs
from perception_synthetic.map_score import positions
from scipy.spatial.transform import Rotation

from simulation.drone.shape_fixture import SHAPES

# Visual estimates on the saved static fixture, in its declared object order.
MARKS = [(850, 681), (792, 681), (640, 430), (387, 280), (977, 179)]


def measure(rgb):
    if rgb.shape != (960, 1280, 3):
        raise ValueError("expected full Iris frame")
    cal = CameraCalibration.from_dict(course_inputs("simulation")[1])
    plane = PlaneProjector(
        cal,
        {
            "model": "horizontal_plane",
            "up_m": 0,
            "shared_sigma_m": 0,
            "model_id": "visual",
        },
        {"minimum_down_cosine": 0.25, "maximum_range_m": 75},
    )
    pose = SimpleNamespace(
        attitude=Rotation.identity(),
        position_reference="body",
        position=np.array([0, 0, 4.5]),
        angular_velocity=np.zeros(3),
        velocity=np.zeros(3),
    )

    def hit(p):
        return plane.project(p, pose, "rectified")

    r, g, b = rgb.astype(float).transpose(2, 0, 1)
    mask = (np.maximum(r, g) > 2 * b).astype("uint8")
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    for contour in contours:
        uv = contour[:, 0, :].astype(float)
        box = hit((uv.min(0) + uv.max(0)) / 2)
        # Only the near arc touches water. Fit a circle to its central sector,
        # without supplying the object's dimensions or location.
        arc = np.array([hit(p) for p in uv])
        arc = arc[(arc - box) @ box < 0]
        matrix = np.column_stack((2 * arc, np.ones(len(arc))))
        solution, _, rank, _ = np.linalg.lstsq(matrix, (arc**2).sum(1), rcond=None)
        if rank == 3:
            yield {"box": box, "arc": solution[:2]}


def evaluate(image):
    candidates = list(measure(image))
    if len(candidates) != len(MARKS):
        raise ValueError("inspect mask components")
    # Scoring only. Visual labels determine correspondence, never fitted values.
    cal = course_inputs("simulation")[1]
    fx, fy, u, v = cal["fx_fy_cx_cy"]
    errors = {k: [] for k in ("visual", "box", "arc")}
    for (x, y, _), (a, b) in zip(SHAPES, MARKS):
        visual = np.array([(v - b) / fy, (u - a) / fx]) * 4.39
        idx = int(np.argmin([np.linalg.norm(p["box"] - visual) for p in candidates]))
        choice = candidates.pop(idx)
        if np.linalg.norm(choice["box"] - visual) > 0.15:
            raise ValueError("inspect visual mark")
        for k, point in dict(**choice, visual=visual).items():
            errors[k].append(point - [x, y])
    return {k: positions(v, len(SHAPES)) for k, v in errors.items()}


if __name__ == "__main__":
    import json

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    args = p.parse_args()
    print(
        json.dumps(
            evaluate(cv2.cvtColor(cv2.imread(str(args.image)), cv2.COLOR_BGR2RGB)),
            indent=2,
        )
    )
