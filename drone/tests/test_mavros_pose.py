"""Raw MAVROS pose adapter: lookup brackets, rejection reasons and reset segmentation."""
import json
import math

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from maritime_perception.adapters.mavros_pose import build_series, load_series, offline_checks
from maritime_perception.validation import Unavailable

T0 = 1_796_273_510_000_000_000
STEP = 50_000_000
ORIGIN = (40.4162468, -86.9291079, 172.71318354724121)


def header(ns, frame=""):
    return dict(stamp=dict(sec=ns//10**9, nanosec=ns % 10**9), frame_id=frame)


def odom(ns, x=0., yaw=0., cov=0., linear=(1., 0., 0.), q=None, frames=("map", "base_link")):
    q = list(Rotation.from_euler("z", yaw).as_quat()) if q is None else q
    return dict(topic="/mavros/local_position/odom", type="nav_msgs/msg/Odometry", bag_receive_ns=ns+1000,
                message=dict(header=header(ns, frames[0]), child_frame_id=frames[1],
                    pose=dict(pose=dict(position=dict(x=x, y=2*x, z=0.5), orientation=dict(zip("xyzw", q))),
                              covariance=[cov if i % 7 == 0 else 0. for i in range(36)]),
                    twist=dict(twist=dict(linear=dict(zip("xyz", linear)), angular=dict(x=0., y=0., z=.1)),
                               covariance=[0.]*36)))


def origin(ns, values=ORIGIN):
    return dict(topic="/mavros/global_position/gp_origin", bag_receive_ns=ns,
                message=dict(header=header(ns, "earth"), position=dict(zip(("latitude", "longitude", "altitude"), values))))


def state(ns, connected):
    return dict(topic="/mavros/state", bag_receive_ns=ns,
                message=dict(header=header(ns), connected=connected, mode="HOLD" if connected else ""))


def timesync(ns, offset, remote):
    return dict(topic="/mavros/timesync_status", bag_receive_ns=ns,
                message=dict(header=header(ns), estimated_offset_ns=offset, remote_timestamp_ns=remote))


def fix(ns, status=0):
    return dict(topic="/mavros/global_position/global", bag_receive_ns=ns,
                message=dict(header=header(ns, "base_link"), status=dict(status=status, service=1),
                             latitude=40.4, longitude=-86.9, altitude=172., position_covariance=[.1296, 0, 0, 0, .1296, 0, 0, 0, .37],
                             position_covariance_type=2))


def receive_order(rows):
    return sorted(rows, key=lambda row: row["bag_receive_ns"])


def normal_rows(count=10):
    rows = [origin(T0-10), state(T0-5, True), timesync(T0-3, 1_796_271_950_000_000_000, 1_000)]
    rows += [odom(T0+i*STEP, x=float(i), yaw=0.1*i) for i in range(count)]
    rows += [fix(T0+i*STEP+500) for i in range(count)]
    return receive_order(rows)


def reset_rows():
    """Odometry, a 12 s reconnect hole, then recovery with the same geographic origin."""
    hole = T0+5*STEP+12_300_000_000
    rows = normal_rows(6)
    rows += [state(hole-400_000_000, False), dict(topic="/tf_static", bag_receive_ns=T0-2, message={}),
             dict(topic="/tf_static", bag_receive_ns=hole-100_000_000, message={}),
             fix(hole-50_000_000, status=-1)]
    rows += [odom(hole+i*STEP, x=10.+i) for i in range(12)]
    rows += [timesync(hole+60_000_000, 0, 2_000), timesync(hole+130_000_000, 1_796_271_950_000_100_000, 3_000),
             state(hole+330_000_000, True), origin(hole+400_000_000)]
    rows += [fix(hole+i*STEP+500) for i in range(12)]
    return receive_order(rows), hole


def test_exact_lookup_returns_recorded_sample_and_frames():
    series = build_series(normal_rows())
    result = series.lookup(T0+3*STEP)
    assert result["accepted"] and result["exact"]
    assert result["bracket_stamps_ns"] == [T0+3*STEP]*2
    assert result["position_m"] == [3., 6., .5]
    assert np.allclose(Rotation.from_quat(result["quaternion_xyzw"]).as_euler("xyz")[2], .3)
    assert (result["frame_id"], result["child_frame_id"], result["clock_id"]) == ("map", "base_link", "mavros_odom_header")
    assert result["origin_id"].startswith("gp_origin:earth:40.4162468")
    assert result["pose_covariance"] == "unavailable"
    assert result["gnss_evidence"]["status_label"] == "fix"


def test_between_samples_interpolates_and_reports_both_sources():
    series = build_series(normal_rows())
    result = series.lookup(T0+2*STEP+STEP//4)
    assert result["accepted"] and not result["exact"]
    assert result["bracket_stamps_ns"] == [T0+2*STEP, T0+3*STEP]
    assert np.allclose(result["position_m"], [2.25, 4.5, .5])
    assert np.isclose(Rotation.from_quat(result["quaternion_xyzw"]).as_euler("xyz")[2], .225)


def test_body_velocity_is_rotated_once_into_parent_frame():
    rows = receive_order([origin(T0-10), state(T0-5, True), timesync(T0-3, 5, 1)] +
                         [odom(T0+i*STEP, yaw=math.pi/2, linear=(1., 0., 0.)) for i in range(3)])
    result = build_series(rows).lookup(T0)
    assert np.allclose(result["velocity_m_s"], [0., 1., 0.], atol=1e-12)
    assert np.allclose(result["angular_velocity_rad_s"], [0., 0., .1])


@pytest.mark.parametrize("query, reason", [(T0-1, "outside_recorded_coverage"),
                                           (T0+9*STEP+1, "outside_recorded_coverage"),
                                           (-5, "invalid_query_time")])
def test_outside_coverage_is_rejected(query, reason):
    result = build_series(normal_rows()).lookup(query)
    assert not result["accepted"] and result["reason"] == reason


def test_excessive_gap_is_rejected_with_bracket():
    rows = [r for r in normal_rows() if not (r["topic"].endswith("odom") and r["bag_receive_ns"] == T0+4*STEP+1000)]
    series = build_series(rows, max_gap_s=.08)
    result = series.lookup(T0+4*STEP)
    assert result["reason"] == "sample_gap_exceeded"
    assert [item["stamp_ns"] for item in result["bracket"]] == [T0+3*STEP, T0+5*STEP]
    assert build_series(rows, max_gap_s=.2).lookup(T0+4*STEP)["accepted"]


@pytest.mark.parametrize("change, reason", [
    (dict(q=[0., 0., 0., 2.]), "invalid_quaternion"),
    (dict(q=[0., 0., math.nan, 1.]), "invalid_quaternion"),
    (dict(x=math.inf), "nonfinite_position"),
    (dict(frames=("odom", "base_link")), "unexpected_frames"),
    (dict(cov=math.nan), "invalid_pose_covariance")])
def test_invalid_pose_is_rejected_exactly_and_as_bracket(change, reason):
    rows = normal_rows()
    index = next(i for i, r in enumerate(rows) if r["topic"].endswith("odom") and r["bag_receive_ns"] == T0+4*STEP+1000)
    rows[index] = odom(T0+4*STEP, **change)
    series = build_series(rows)
    assert series.lookup(T0+4*STEP)["reason"] == "invalid_pose:" + reason
    assert series.lookup(T0+4*STEP-1)["reason"] == "bracket_invalid_pose:" + reason
    assert series.lookup(T0+2*STEP)["accepted"]


def test_backward_timestamp_is_kept_out_of_brackets():
    rows = normal_rows() + [odom(T0+2*STEP)]
    rows[-1]["bag_receive_ns"] = T0+20*STEP
    series = build_series(rows)
    assert series.summary()["invalid_sample_reasons"] == {"timestamp_not_increasing": 1}
    assert series.summary()["unordered_samples"][0]["stamp_ns"] == T0+2*STEP
    assert series.lookup(T0+2*STEP)["accepted"]


def test_zero_covariance_is_unavailable_and_reported_covariance_is_unverified():
    assert build_series(normal_rows()).summary()["pose_covariance"] == {"unavailable": 10}
    rows = [origin(T0-10), state(T0-5, True), timesync(T0-3, 5, 1), odom(T0, cov=.5)]
    assert build_series(rows).lookup(T0)["pose_covariance"] == "reported_unverified"


@pytest.mark.parametrize("offset, connected", [(None, True), (0, True), (True, True), (5, None)])
def test_startup_requires_estimate_and_connected_state(offset, connected):
    rows = [origin(T0-10)]
    if connected is not None:
        rows.append(state(T0-5, connected))
    if offset is not None:
        rows.append(timesync(T0-3, offset, 1))
    series = build_series(rows + [odom(T0), odom(T0+STEP)])
    assert series.lookup(T0)["reason"] == "clock_unknown"
    assert series.lookup(T0+STEP//2)["reason"] == "bracket_clock_unknown"
    assert series.summary()["clock_verified"] is False


def test_expired_sync_is_not_refreshed_by_duplicate_remote_timestamp():
    rows = normal_rows(2)
    late = T0+1_000_000_000
    rows += [timesync(late-STEP, 6, 1_000), odom(late), timesync(late+2000, 7, 2_000),
             odom(late+STEP), odom(late+2*STEP)]
    series = build_series(rows)
    assert series.lookup(T0+STEP)["accepted"]
    assert series.lookup(late)["reason"] == "clock_unknown"
    assert series.lookup(late+STEP//2)["reason"] == "bracket_clock_unknown"
    assert series.lookup(late+STEP+STEP//2)["accepted"]
    assert not series.summary()["clock_verified"]


def test_reconnect_hole_fails_and_recovery_is_a_fresh_segment():
    rows, hole = reset_rows()
    series = build_series(rows)
    summary = series.summary()
    assert [s["segment_id"] for s in summary["segments"]] == ["segment-000", "segment-001"]
    assert len(summary["origins"]) == 1
    inside = series.lookup(hole-6_000_000_000)
    assert not inside["accepted"] and inside["reason"] == "cross_segment_bracket"
    assert inside["bracket"][0]["segment_id"] != inside["bracket"][1]["segment_id"]
    # Before MAVROS reports connected and time sync resumes, the clock is unknown.
    assert series.lookup(hole+STEP)["reason"] == "clock_unknown"
    after = series.lookup(hole+10*STEP)
    assert after["accepted"] and after["segment_id"] == "segment-001"
    kinds = [e["kind"] for e in summary["reset_events"]]
    assert kinds[:3] == ["mavros_disconnected", "tf_static_republished", "timesync_restart"]
    assert "timesync_estimate_resumed" in kinds and "mavros_connected" in kinds
    first = summary["first_fix_after_reset"][0]["fix"]
    assert first["status_label"] == "no_fix" and first["valid"] is False


def test_reconnect_requires_new_sync_and_never_inherits_a_pre_reset_fix():
    rows = normal_rows(2)
    restart = T0+2*STEP
    rows += [state(restart-2, False), state(restart-1, True), odom(restart),
             timesync(restart+STEP-1, 6, 2_000), odom(restart+STEP),
             dict(fix(T0+STEP+500), bag_receive_ns=restart+STEP+2000),
             fix(restart+2*STEP, status=-1), odom(restart+2*STEP)]
    series = build_series(rows)
    assert series.lookup(T0+STEP)["gnss_evidence"]["valid"]
    assert series.lookup(restart)["reason"] == "clock_unknown"
    assert series.lookup(restart+STEP)["gnss_evidence"] is None
    assert series.lookup(restart+2*STEP)["gnss_evidence"]["status_label"] == "no_fix"


def test_origin_change_splits_segment_and_cross_origin_bracket_is_rejected():
    rows = normal_rows(6)
    moved = (40.4162174, -86.9290837, 175.69316420467578)
    rows.insert(next(i for i, r in enumerate(rows) if r["bag_receive_ns"] > T0+3*STEP+1000), origin(T0+3*STEP+2000, moved))
    series = build_series(rows)
    result = series.lookup(T0+3*STEP+STEP//2)
    assert result["reason"] == "cross_segment_bracket"
    assert len(series.summary()["origins"]) == 2
    a, b = (series.samples[3], series.samples[4])
    # A prospective bracket sharing a segment label but not an origin is still rejected.
    series.samples[4] = type(b)(**{**b.__dict__, "segment_id": a.segment_id})
    assert series.lookup(T0+3*STEP+STEP//2)["reason"] == "cross_origin_bracket"


@pytest.mark.parametrize("remote_after_restart", [0, 10])
def test_fcu_clock_reset_splits_segment(remote_after_restart):
    rows = normal_rows(6) + [timesync(T0+3*STEP+2000, 1_796_271_950_000_000_000, remote_after_restart),
                             timesync(T0+4*STEP+2000, 1_796_271_950_000_000_000, 20)]
    series = build_series(receive_order(rows))
    assert series.lookup(T0+3*STEP+STEP//2)["reason"] == "cross_segment_bracket"
    assert series.lookup(T0+4*STEP)["reason"] == "clock_unknown"
    assert series.lookup(T0+5*STEP)["accepted"]
    assert series.summary()["reset_events"][0]["kind"] == "fcu_clock_reset"


def test_missing_origin_is_unknown_not_assumed():
    rows = [state(T0-5, True), timesync(T0-3, 5, 1)] + [odom(T0+i*STEP) for i in range(3)]
    assert build_series(rows).lookup(T0)["reason"] == "origin_unknown"


def test_rows_must_be_in_receive_order():
    with pytest.raises(Unavailable, match="navigation_rows_not_in_receive_order"):
        build_series(list(reversed(normal_rows())))


def test_jsonl_loader_and_offline_checks(tmp_path):
    rows, _ = reset_rows()
    path = tmp_path / "navigation.jsonl"
    path.write_text("".join(json.dumps(row)+"\n" for row in rows))
    checks = {item["check"]: item["result"] for item in offline_checks(load_series(path))}
    assert checks["exact_lookup"]["accepted"] and checks["between_samples"]["accepted"]
    assert checks["before_coverage"]["reason"] == "outside_recorded_coverage"
    assert checks["reset_hole_or_cross_segment"]["reason"] == "cross_segment_bracket"
    assert checks["invalid_or_unknown_sample"]["reason"] == "clock_unknown"
