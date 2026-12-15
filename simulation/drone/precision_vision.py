"""Configure landing vision from the Gazebo Iris camera and marker layout."""

import argparse
import csv
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from aruco_landing import LandingVision


CAMERA_SDF = Path(__file__).with_name("down_camera.sdf")
MAX_FRAME_AGE_S = 0.25


def marker_layout(path):
    with path.open(newline="") as source:
        rows = {row["source_name"]: row for row in csv.DictReader(source)}
    drop = rows["launch_target"]
    layouts = {}
    for label in ("launch_target", "takeoff", "takeoff_small"):
        row = rows[label]
        half = float(row["tag_side_m"]) / 2
        # Pad coordinates are relative to its center. The drop tag has its own origin.
        east, north = (0, 0) if row is drop else (float(row["east_m"]), float(row["north_m"]))
        layouts[int(row["id"])] = np.array([
            [east - half, north + half, 0], [east + half, north + half, 0],
            [east + half, north - half, 0], [east - half, north - half, 0],
        ], dtype=np.float64)
    pad = int(rows["takeoff"]["id"]), int(rows["takeoff_small"]["id"])
    return int(drop["id"]), pad, layouts, (float(drop["east_m"]), float(drop["north_m"]))


def simulator_vision(layouts, *, clock=time.monotonic):
    camera = ET.parse(CAMERA_SDF).find("./camera")
    intrinsics = camera.find("lens/intrinsics")
    fx, fy, cx, cy = (float(intrinsics.findtext(key)) for key in ("fx", "fy", "cx", "cy"))
    size = tuple(int(camera.findtext(f"image/{axis}")) for axis in ("width", "height"))
    # Optical right, aft, down become vehicle forward, right, down.
    return LandingVision(
        camera_matrix=np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]]),
        distortion=None,
        image_size=size,
        frd_from_optical=np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]),
        tag_corners=layouts,
        max_age_s=MAX_FRAME_AGE_S,
        clock=clock,
    )


def main():
    parser = argparse.ArgumentParser(description="Replay Gazebo Iris camera PNGs in argument order")
    parser.add_argument("--markers", type=Path, required=True, help="markers.csv from the recorded run")
    parser.add_argument("--target", choices=("pad", "drop"), required=True)
    parser.add_argument("images", nargs="+", type=Path)
    args = parser.parse_args()
    drop, pad, layouts, _ = marker_layout(args.markers)
    expected = pad if args.target == "pad" else (drop,)
    vision = simulator_vision(layouts)
    for index, path in enumerate(args.images):
        frame = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if frame is None:
            parser.error(f"Cannot read image: {path}")
        target = vision.observe(frame, expected, stamp=index, received_at=time.monotonic())
        print(json.dumps({
            "source": "gazebo_png_replay",
            "image": str(path),
            "tag_id": target.tag_id if target else None,
            "camera_relative_frd_m": target.camera_relative_frd_m if target else None,
            "last_valid_age_s": vision.last_valid_age_s(),
        }))


if __name__ == "__main__":
    main()
