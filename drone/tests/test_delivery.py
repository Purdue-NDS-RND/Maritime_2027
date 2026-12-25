from copy import deepcopy
import pytest
from maritime_perception.pipeline import PerceptionPipeline
from perception_synthetic.rendered import centre


def test_perspective_centre():
    assert centre([[0, 0], [4, 0], [3, 3], [1, 3]]) == pytest.approx([2, 2])


@pytest.mark.parametrize("fault", ["up_m", "shared_sigma_m", "zero", "crop", "domain"])
def test_delivery(settings, events, fault):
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
    else:
        settings["delivered_image"]["source_from_input"][0][2] += 10
    pipeline = PerceptionPipeline(settings)
    for event in events:
        if event["kind"] == "vehicle_state":
            event["data"]["shared_pose_covariance"][2][2] = 0.01
            pipeline.add_state(event["data"])
        else:
            report, ledger = pipeline.process_frame(frame)
            assert not ledger
            assert report["diagnostics"][-1]["reason"] in (
                "water_surface_unavailable",
                "water_level_uncertainty_unavailable",
                "unverified_image_delivery",
            )
            break
