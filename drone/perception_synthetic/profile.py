"""Fixed stress-test calibration population, deliberately separate from test draws."""

import numpy as np
from .generator import diagonal


def calibration():
    # Each row represents one independent mock calibration flight. ENU metres,
    # left small rotations in radians. These are assumptions, never field priors.
    rng = np.random.default_rng(8123)
    flights = rng.normal(size=(128, 6)) * [0.27, 0.27, 0.14, 0.006, 0.006, 0.009]
    return diagonal(flights.std(axis=0, ddof=1))


def apply_profile(config, events):
    if not config["synthetic"]:
        raise ValueError("simulation profile only")
    shared = calibration()
    for event in events:
        if event["kind"] == "vehicle_state":
            state = event["data"]
            state.update(
                shared_model_id="mock_calibration_8123", shared_pose_covariance=shared
            )
    config["tracking"].update(
        tentative_ttl_s=3.0, max_frame_gap_s=0.45, duplicate_review_m=0.55
    )
