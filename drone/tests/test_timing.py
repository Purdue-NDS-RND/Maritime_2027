from copy import deepcopy
import json

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from maritime_perception.async_test import run_replay
from maritime_perception.camera_timing import IMX519_LED_BENCH, IMX519_LED_CONTROLS, gpio_led_bench_stamp
from maritime_perception.contracts import VehicleState
from maritime_perception.replay import line, replay_session, write_json
from maritime_perception.timing import ClockMapper, PoseProvider
from maritime_perception.validation import Unavailable


def states(events):
    return [VehicleState.from_dict(e["data"]) for e in events if e["kind"] == "vehicle_state"]


def test_pose_interpolation_and_shortest_yaw_path(settings, events):
    from dataclasses import replace
    a, b = states(events)[:2]
    a = replace(a, position=np.array([0., 0., 4.]), attitude=Rotation.from_euler("z", 179, degrees=True))
    b = replace(b, position=np.array([2., 0., 4.]), attitude=Rotation.from_euler("z", -179, degrees=True))
    provider = PoseProvider(a.origin_id, .2)
    provider.add(a)
    provider.add(b)
    middle = provider.at((a.stamp_ns+b.stamp_ns)//2)
    np.testing.assert_allclose(middle.position, [1, 0, 4])
    np.testing.assert_allclose(middle.attitude.apply([1, 0, 0]), [-1, 0, 0], atol=1e-12)


def test_missing_brackets_and_gap(events):
    samples = states(events)
    provider = PoseProvider(samples[0].origin_id, .05)
    with pytest.raises(Unavailable, match="pose_not_bracketed"):
        provider.at(samples[0].stamp_ns)
    provider.add(samples[0])
    provider.add(samples[1])
    with pytest.raises(Unavailable, match="pose_gap_exceeded"):
        provider.at((samples[0].stamp_ns+samples[1].stamp_ns)//2)
    with pytest.raises(Unavailable, match="pose_not_bracketed"):
        provider.at(samples[1].stamp_ns+1)


def test_origin_and_epoch_reset(events):
    from dataclasses import replace
    a, b = states(events)[:2]
    provider = PoseProvider(a.origin_id, .2)
    provider.add(a)
    with pytest.raises(Unavailable, match="pose_reset_requires_new_session"):
        provider.add(replace(b, epoch_id="reset"))
    provider.add(replace(b, origin_id="other_origin"))
    with pytest.raises(Unavailable, match="origin_mismatch"):
        provider.at(b.stamp_ns)


def test_shared_pose_covariance_cannot_change_under_same_id(events):
    from dataclasses import replace
    a, b = states(events)[:2]
    provider = PoseProvider(a.origin_id, .2)
    provider.add(a)
    with pytest.raises(Unavailable, match="shared_model_changed"):
        provider.add(replace(b, shared_cov=np.eye(6)))


def test_interpolation_preserves_shared_and_endpoint_error_factors(events):
    from dataclasses import replace
    a, b = states(events)[:2]
    sample = np.diag([.04, .04, .04, 1e-6, 1e-6, 1e-6])
    common = np.diag([4., 4., 0., 0., 0., 1e-6])
    a, b = replace(a, sample_cov=sample, shared_cov=common), replace(b, sample_cov=sample, shared_cov=common)
    provider = PoseProvider(a.origin_id, .2)
    provider.add(a)
    provider.add(b)
    estimate = provider.at((a.stamp_ns+b.stamp_ns)//2)
    shared_factor = estimate.factors["navigation:"+a.shared_id]
    np.testing.assert_allclose(shared_factor @ shared_factor.T, common, atol=1e-12)
    sampled = sum(factor @ factor.T for key, factor in estimate.factors.items() if key.startswith("pose_sample:"))
    np.testing.assert_allclose(sampled, sample*.5, atol=1e-12)


def test_clock_offset_drift_and_unknown(settings):
    mapping = settings["clocks"]["survey_utc"]
    mapping.update(offset_ns=10_000_000, drift_ppm=20)
    clock = ClockMapper(settings["clocks"])
    stamp = mapping["reference_ns"]+1_000_000_000
    assert clock.at(stamp, "survey_utc")[0] == stamp+10_020_000
    with pytest.raises(Unavailable, match="unmapped_clock"):
        clock.at(stamp, "camera_unknown")


@pytest.fixture
def bench_frame(events):
    frame = deepcopy(next(e["data"] for e in events if e["kind"] == "frame"))
    stamp = frame["stamp_ns"]
    frame.update(stamp_ns=100_000_000, stamp_semantics="gstreamer_running_time_unverified",
                 capture_session_id="capture_led", clock_id="gstreamer_capture_led", synthetic=False,
                 pipeline_base_time_ns=900_000_000, gst_minus_host_low_ns=99_000, gst_minus_host_high_ns=101_000,
                 arrival_unix_ns=stamp+150_000_000, arrival_monotonic_ns=1_081_638_818,
                 image_domain="rectified", negotiated_size=[3840, 2160], negotiated_fps="17/1",
                 input_image_size=[1280, 720], requested_controls=dict(IMX519_LED_CONTROLS))
    return frame


@pytest.mark.parametrize("change,reason", [
    ({"gst_minus_host_low_ns": None}, "clock_bracket_unavailable"),
    ({"pipeline_base_time_ns": 900_000_001}, "pipeline_base_time_changed"),
    ({"requested_controls": dict(IMX519_LED_CONTROLS, publish_hz=2.0)}, "camera_mode_mismatch"),
    ({"arrival_monotonic_before_ns": 1_090_000_000}, "utc_bracket_invalid"),
])
def test_gpio_led_bench_requires_matching_clock_and_camera_mode(bench_frame, change, reason):
    with pytest.raises(Unavailable, match=reason):
        gpio_led_bench_stamp(dict(bench_frame, **change), 900_000_000)


def test_gpio_led_bench_replay_and_async_use_same_corrected_pose_time(tmp_path, settings, events, bench_frame):
    settings["source_mode"] = "recorded"
    mapping = dict(model=IMX519_LED_BENCH, pipeline_base_time_ns=900_000_000, pose_clock_verified=True,
                   independent_sigma_s=.020, shared_sigma_s=.030, mapping_id="test-led")
    settings["clocks"][bench_frame["clock_id"]] = mapping
    with pytest.raises(Unavailable, match="requires_recorded_camera_session"):
        ClockMapper(settings["clocks"], source_mode="hardware")
    with pytest.raises(Unavailable, match="pose_clock_unverified"):
        ClockMapper({bench_frame["clock_id"]: dict(mapping, pose_clock_verified=False)}, source_mode="recorded")
    for sigma in ("independent_sigma_s", "shared_sigma_s"):
        with pytest.raises(Unavailable, match="gpio_led_bench_uncertainty_required"):
            ClockMapper({bench_frame["clock_id"]: dict(mapping, **{sigma: 0.})}, source_mode="recorded")

    original = next(e["data"] for e in events if e["kind"] == "frame")
    assert gpio_led_bench_stamp(bench_frame, 900_000_000) == original["stamp_ns"]
    settings["calibration"].update(width=1280, height=720)
    bench_frame["source_image_size"] = [1280, 720]
    session = tmp_path/"bench"
    session.mkdir()
    write_json(session/"config.json", settings)
    source = [e for e in events if e["kind"] == "vehicle_state"][:2]
    source.append(dict(kind="frame", data=bench_frame))
    (session/"measurements.jsonl").write_text("".join(line(e) for e in source))

    replay_session(session, tmp_path/"replay")
    run_replay(session, tmp_path/"async")
    for name in ("replay", "async"):
        report = json.loads((tmp_path/name/"reports.jsonl").read_text())
        assert any(d.get("reason") == "gpio_led_bench_exposure_estimate" for d in report["diagnostics"])
        assert not [d for d in report["diagnostics"] if d["status"] == "rejected"]
        observations = [json.loads(row) for row in (tmp_path/name/"observations.jsonl").read_text().splitlines()]
        assert len(observations) == 3
        assert all(row["stamp_ns"] == original["stamp_ns"] for row in observations)


@pytest.mark.parametrize("field,value,reason", [("quaternion_xyzw", [0, 0, 0, 0], "invalid_quaternion"),
    ("sample_pose_covariance", None, "unknown_pose_covariance"),
    ("position_enu_m", [float('nan'), 0, 4], "invalid_position")])
def test_invalid_state_input(events, field, value, reason):
    data = deepcopy(next(e["data"] for e in events if e["kind"] == "vehicle_state"))
    data[field] = value
    with pytest.raises(Unavailable, match=reason):
        VehicleState.from_dict(data)
