"""Diagnostic pixel comparison. Never passes a box midpoint to the tracker."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from maritime_perception.pipeline import PerceptionPipeline
from perception_synthetic.iris_course import course_inputs
from perception_synthetic.generator import EPOCH_NS
from perception_synthetic.map_score import distribution
from perception_synthetic.rendered import centre, records_from_session

# Visual picks in two full resolution saved PNGs. Flat square centres only.
# The simulator timestamps and image contents are specific to this recording.
MANUAL = {
    71800000000: {"2": [794, 606], "3": [493, 618]},
    89134000000: {
        "18": [661, 531],
        "19": [537, 670],
        "20": [779, 674],
        "17": [658, 672],
        "16": [656, 803],
    },
}


def diagnostic(directory, session):
    frames = {
        r["sim_ns"]: r["tags"]
        for r in map(json.loads, (directory / "images.jsonl").read_text().splitlines())
    }
    truth = {str(t["marker_id"]): t["enu"][:2] for t in course_inputs("simulation")[2]}
    pipeline = PerceptionPipeline(json.loads((session / "config.json").read_text()))
    errors = {
        "manual": [],
        "box": [],
        "diagonal": [],
        "all_box": [],
        "all_diagonal": [],
    }
    for row in records_from_session(session):
        d = row["data"]
        if row["kind"] == "vehicle_state":
            pipeline.add_state(d)
            continue
        stamp = d["stamp_ns"] - EPOCH_NS
        pose = pipeline.pose.at(d["stamp_ns"])
        for tag, corners in frames[stamp].items():
            if tag not in truth:
                continue
            c = np.asarray(corners)
            box = (c.min(axis=0) + c.max(axis=0)) * 0.5
            intersection = centre(c)
            choices = dict(all_box=box, all_diagonal=intersection)
            if tag in MANUAL.get(stamp, {}):
                choices.update(
                    manual=MANUAL[stamp][tag], box=box, diagonal=intersection
                )
            for method, pixel in choices.items():
                point = pipeline.projector.project(
                    np.asarray(pixel), pose, d["image_domain"]
                )
                errors[method].append(math.dist(point, truth[tag]))
    return {
        k: distribution(v, len(errors["all_box"]) if k.startswith("all_") else 7)
        for k, v in errors.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("session", type=Path)
    args = parser.parse_args()
    print(json.dumps(diagnostic(args.recording, args.session), indent=2))
