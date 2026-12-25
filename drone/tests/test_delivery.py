from copy import deepcopy
import pytest
from maritime_perception.pipeline import PerceptionPipeline
from perception_synthetic.rendered import centre


def test_perspective_centre():
    assert centre([[0, 0], [4, 0], [3, 3], [1, 3]]) == pytest.approx([2, 2])


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("up_m", "water_surface_unavailable"),
        ("shared_sigma_m", "water_surface_unavailable"),
        ("zero", "water_level_uncertainty_unavailable"),
        ("crop", "unverified_image_delivery"),
        ("domain", "unverified_image_delivery"),
        ("pose", "pose_height_uncertainty_unavailable"),
        ("valid", None),
    ],
)
def test_delivery(settings, events, fault, reason):
    settings.update(source_mode="recorded", synthetic=False)
    settings["calibration"]["synthetic"] = False
    settings["water_surface"]["shared_sigma_m"] = 0.01
    frame = next(x["data"] for x in events if x["kind"] == "frame")
    settings["delivered_image"] = deepcopy(frame)
    if fault in ("up_m", "shared_sigma_m"):
        settings["water_surface"].pop(fault)
    elif fault == "zero":
        settings["water_surface"]["shared_sigma_m"] = 0
    elif fault == "domain":
        settings["delivered_image"]["image_domain"] = "other"
    elif fault == "crop":
        settings["delivered_image"]["source_from_input"][0][2] += 10
    pipeline = PerceptionPipeline(settings)
    for event in events:
        if event["kind"] == "vehicle_state":
            if fault != "pose":
                event["data"]["shared_pose_covariance"][2][2] = 0.01
            pipeline.add_state(event["data"])
        else:
            report, ledger = pipeline.process_frame(frame)
            if reason is None:
                assert ledger
            else:
                assert not ledger
                assert {d["reason"] for d in report["diagnostics"]} == {
                    reason,
                    "unavailable_measurements",
                }
            break
