import json
from types import SimpleNamespace

import pytest

from maritime_perception.async_test import AsyncRunner, Results
from maritime_perception.diagnostic_dashboard import input_files, plain
from maritime_perception.diagnostic_events import DiagnosticFile
from maritime_perception.replay import line, replay_session


def test_follow_waits_for_complete_record_and_handles_replacement(tmp_path):
    path = tmp_path/"replay_errors.jsonl"
    reader = DiagnosticFile(path)
    assert list(reader.poll()) == []
    row = line(dict(status="rejected", reason="unmapped_clock",
                    event_stamp_ns=512, event_clock_id="camera_pts"))
    path.write_text(row[:30])
    assert list(reader.poll()) == []
    with path.open("a") as stream:
        stream.write(row[30:]+"{bad JSON}\n")
    missing_clock, bad_record = list(reader.poll())
    assert missing_clock.when == "camera_pts 512 ns"
    assert missing_clock.kind == "clock" and missing_clock.level == "error"
    assert bad_record.code == "invalid_diagnostic_record" and bad_record.context["line"] == 2
    assert list(reader.poll()) == []
    replacement = tmp_path/"replacement"
    replacement.write_text(line(dict(status="rejected", reason="frame_origin_mismatch")))
    replacement.replace(path)
    assert [item.code for item in reader.poll()] == ["frame_origin_mismatch"]


def test_filtered_plain_output_uses_report_time_and_explanation(tmp_path, capsys):
    path = tmp_path/"reports.jsonl"
    report = {"schema": "maritime.track_report", "revision": 2, "state_at": "2026-12-07T12:00:00.000Z",
              "published_at": "2026-12-07T12:00:00.009Z", "diagnostics": [
                  dict(status="rejected", reason="pose_not_bracketed", frame_id="frame-13"),
                  dict(status="ambiguous", reason="overlapping_association_hypotheses"),
                  dict(status="matched")]}
    path.write_text(line(report))
    files = input_files([tmp_path, path])
    assert len(files) == 4
    plain(files, SimpleNamespace(follow=False, level="error", kind=["pose"], filter="frame-13"))
    out = capsys.readouterr().out
    assert "2026-12-07T12:00:00.009Z" in out and "pose/pose_not_bracketed" in out
    assert "bracket the frame" in out and "frame-13" in out
    assert "overlapping_association_hypotheses" not in out


def test_hardware_snapshot_repeats_warnings_only_on_recurrence(tmp_path):
    path = tmp_path/"source_checks.jsonl"
    row = dict(schema="maritime.hardware_source_check", sampled_at_ns=1796644800000000000,
               fcu_connected=False, gnss_fix_status=-1, gps_origin={}, timesync=None,
               quality={"zero_pose_covariance": 1}, topics={"/mavros/local_position/odom": {"header_backwards": 1}})
    recovered = dict(row, fcu_connected=True, gnss_fix_status=0, timesync={},
                     topics={"/mavros/local_position/odom": {"header_backwards": 2}})
    path.write_text(line(row)+line(row)+line(recovered))
    events = list(DiagnosticFile(path).poll())
    assert {item.code for item in events} == {"fcu_disconnected", "gnss_no_fix", "mavros_connected",
                                            "timesync_evidence_missing", "zero_pose_covariance", "timestamp_not_increasing"}
    assert len(events) == 7
    assert all(item.when.endswith("UTC") for item in events)
    assert [e.context["count"] for e in events if e.code == "timestamp_not_increasing"] == [1, 2]


def test_pose_report_marks_deliberate_checks_as_info(tmp_path):
    path = tmp_path/"reset-pose.json"
    fail = dict(accepted=False, reason="cross_segment_bracket", query_ns=300, bracket=[])
    doc = {"summary": {"schema": "maritime.mavros_pose_summary", "clock_verified": False,
                       "reset_events": [dict(kind="tf_static_republished", bag_receive_ns=1796644800000000000)]},
           "checks": [dict(check="reset_hole_or_cross_segment", result=fail)], "lookups": [fail]}
    path.write_text(json.dumps(doc))
    reader = DiagnosticFile(path)
    clock, tf, probe, query = list(reader.poll(final=True))
    assert clock.kind == "clock" and clock.code == "pose_clock_unverified"
    assert tf.level == "warning" and "separate publisher" in tf.explanation
    assert probe.level == "info" and query.level == "error"
    assert query.when == "odom header 300 ns"
    assert list(reader.poll(final=True)) == []


def test_async_diagnostics_are_readable_before_run_finishes(tmp_path, settings):
    runner = AsyncRunner(settings)
    out = Results(tmp_path/"output")
    try:
        runner.submit({"kind": "bad", "data": {}}, 10)
        out.write([], runner)
        reader = DiagnosticFile(out.path/"diagnostics.jsonl")
        error, = reader.poll()
        assert error.code == "unknown_event_kind" and error.when == "arrival clock 10 ns"
        out.finish(runner)
        assert list(reader.poll()) == []
    finally:
        out.close()


def test_replay_rejection_retains_source_timestamp(tmp_path, settings):
    session = tmp_path/"session"
    with (session/"measurements.jsonl").open("a") as stream:
        stream.write(line(dict(kind="frame", data=dict(id="input", detections=[], stamp_ns=123,
                                                       clock_id="unconfigured_camera"))))
    output = tmp_path/"replay"
    replay_session(session, output)
    error, = DiagnosticFile(output/"replay_errors.jsonl").poll()
    assert error.code == "unmapped_clock" and error.when == "unconfigured_camera 123 ns"


def test_plain_missing_input_explains_failure(tmp_path):
    with pytest.raises(SystemExit, match="No diagnostic files found"):
        plain(input_files([tmp_path]), SimpleNamespace(follow=False, level="info", kind=None, filter=""))
