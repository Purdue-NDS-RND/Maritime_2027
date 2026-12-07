"""Read perception diagnostic files and preserve each record's time base."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path


LEVELS = ("info", "warning", "error")
RUN_FILES = ("source_checks.jsonl", "reports.jsonl", "diagnostics.jsonl", "replay_errors.jsonl")

# The observed condition and a check to investigate, without inferring a root cause.
EXPLANATIONS = {
    "required_topic_empty": ("source", "No messages arrived on a required topic. Check the publisher, namespace and QoS."),
    "topic_type_mismatch": ("source", "The observed topic type differs from the hardware profile. Check the topic binding."),
    "message_decode_or_validation_errors": ("source", "Messages failed decoding or validation. Check the message fields and type."),
    "source_frame_mismatch": ("pose", "The source parent frame differs from the profile. Check the parent frame and transform."),
    "source_child_frame_mismatch": ("pose", "The source child frame differs from the profile. Check the body-frame mapping."),
    "fcu_disconnected": ("pose", "MAVROS reported a lost FCU connection. Check the FCU, USB link and MAVROS process."),
    "mavros_disconnected": ("pose", "MAVROS reported a disconnect. Poses on opposite sides may belong to different segments."),
    "mavros_connected": ("pose", "MAVROS reported a connection. Verify time sync and valid odometry before using pose."),
    "gnss_no_fix": ("pose", "The latest GNSS report has no fix. Check the antenna, sky view and receiver status."),
    "zero_pose_covariance": ("pose", "Odometry reported all-zero pose covariance. Treat uncertainty as unavailable."),
    "invalid_imu_quaternion": ("pose", "An IMU quaternion was nonfinite or not near unit length. Check the source message."),
    "pose_origin_unknown": ("pose", "The source checker has no GPS origin. Check the latched gp_origin topic."),
    "origin_unknown": ("pose", "This pose has no GPS origin. Check whether the origin preceded the pose in the recording."),
    "pose_clock_unverified": ("clock", "The pose report leaves alignment with the camera clock unverified. Check the clock mapping before joining frames."),
    "timesync_evidence_missing": ("clock", "The checker has no MAVROS time-sync sample. Header clock agreement is unverified."),
    "timestamp_not_increasing": ("clock", "A header timestamp went backward or repeated. Check for resets and duplicates before interpolating."),
    "source_header_repeated": ("clock", "A source repeated its header stamp. Check timestamp generation and duplicate publication."),
    "fcu_clock_reset": ("clock", "The FCU time reported by MAVROS regressed. Check time-sync evidence around this event."),
    "timesync_restart": ("clock", "The reported time-sync offset returned to zero. Check synchronization recovery."),
    "timesync_estimate_resumed": ("clock", "A nonzero MAVROS time-sync estimate returned. Verify camera clock alignment separately."),
    "tf_static_republished": ("pose", "Another static TF message arrived. A separate publisher can trigger this adapter rule. Check FCU state and time sync for reset evidence."),
    "origin_changed": ("pose", "The reported GPS origin changed. Treat poses on either side as separate segments."),
    "camera_unmatched_headers": ("camera", "Camera messages lacked companions in the latest check. Short-lived mismatches are possible. Audit the completed bag for losses."),
    "camera_record_conflict": ("camera", "Camera companions conflicted or metadata was invalid. Check frame ID, dimensions and calibration."),
    "unmapped_clock": ("clock", "The input timestamp has no mapping in the session. Check clock_id and clock configuration."),
    "clock_unknown": ("clock", "This lookup has an unknown odometry clock. Check MAVROS state and time-sync evidence."),
    "bracket_clock_unknown": ("clock", "A pose endpoint has an unknown clock. Check the bracket and time-sync recovery."),
    "gpio_led_bench_exposure_estimate": ("clock", "Replay used the GPIO LED exposure estimate. Compare corrected timestamps and odometry coverage."),
    "gpio_led_bench_pose_clock_unverified": ("clock", "The session has not verified the pose clock against the camera clock."),
    "gpio_led_bench_clock_bracket_unavailable": ("clock", "The camera metadata lacks a usable GStreamer clock bracket."),
    "exposure_time_unavailable": ("clock", "The frame lacks accepted exposure timing. Check timestamp semantics and the camera clock mapping."),
    "publication_precedes_exposure": ("clock", "The publish timestamp precedes exposure. Check units, time bases and the correction."),
    "state_clock_must_be_mapped_to_survey_utc": ("clock", "The pose has not been mapped to survey UTC. Check the odometry-to-survey mapping."),
    "pose_not_bracketed": ("pose", "No valid pose samples bracket the frame. Check coverage, input order and clocks."),
    "outside_recorded_coverage": ("pose", "The query lies outside recorded odometry. Check its clock and recording coverage."),
    "pose_lookup_accepted": ("pose", "The adapter returned a pose. The bracket identifies the recorded samples it used."),
    "pose_gap_exceeded": ("pose", "The pose bracket exceeds the configured gap. Check for odometry loss."),
    "sample_gap_exceeded": ("pose", "The odometry bracket exceeds the adapter gap limit. Check for missing samples."),
    "cross_segment_bracket": ("pose", "The query falls between odometry segments. Examine reset, origin and time-sync events."),
    "cross_origin_bracket": ("pose", "The samples use different GPS origins. Check the survey origin."),
    "origin_mismatch": ("pose", "The pose and session origins differ. Check the origin IDs and the map-to-survey transform."),
    "frame_origin_mismatch": ("pose", "The frame origin differs from the survey origin. Check the normalized frame and session."),
    "pose_reset_boundary": ("pose", "The bracket crosses a pose reset. Check reset segmentation."),
    "pose_reset_requires_new_session": ("pose", "The pose epoch changed during replay. Separate the epochs into their own sessions."),
    "invalid_pose": ("pose", "The adapter rejected this pose. Its original reason includes the failed field checks."),
    "bracket_invalid_pose": ("pose", "An interpolation endpoint failed the adapter pose checks. Inspect the bracket."),
    "async_pose_wait_timeout": ("pose", "The frame reached its queue deadline while waiting for matching pose. Check pose delivery and clocks."),
    "async_frame_queue_full": ("input", "The pending frame queue reached its limit. Check pose delivery and replay load."),
    "async_late_or_duplicate_frame": ("input", "A frame arrived late or duplicated an ID. Check source order and frame IDs."),
    "duplicate_or_out_of_sequence_frame": ("input", "A frame ID repeated or its time did not increase. Check the recorded sequence."),
    "calibration_unavailable": ("camera", "The session lacks usable camera calibration. Check configuration."),
    "calibration_id_mismatch": ("camera", "The frame calibration ID differs from the session. Check the camera mode and calibration."),
    "calibration_resolution_mismatch": ("camera", "The source image size differs from calibration. Check resolution and crop metadata."),
    "pixel_outside_input": ("camera", "The detection lies outside the input image. Check its coordinates and resizing."),
    "pixel_outside_calibrated_image": ("camera", "The mapped pixel lies outside calibration. Check the input-to-source transform."),
    "camera_not_above_water": ("geometry", "The camera is at or below the target plane. Check the height datum and mount."),
    "nonintersecting_ray": ("geometry", "The ray does not hit the plane in front of the camera. Check mounting and pixel selection."),
    "ill_conditioned_ray": ("geometry", "The ray is too shallow for the projection limit. Check camera tilt and target position."),
    "range_exceeded": ("geometry", "The projected point exceeds the configured maximum range."),
    "overlapping_association_hypotheses": ("tracking", "Several assignments were plausible. Check crowded detections and overlapping uncertainty."),
    "invalid_event_envelope": ("input", "The event did not match the normalized input format. Inspect the indicated measurements line."),
    "invalid_diagnostic_record": ("input", "The diagnostic could not be read. Check its output path, format and indicated line."),
}


@dataclass(frozen=True)
class Event:
    level: str
    kind: str
    code: str
    source: Path
    when: str
    explanation: str
    context: dict


def event(source, reason, level="error", when="", context=None):
    reason = str(reason)
    code = reason.partition(":")[0]
    if not code.replace("_", "").isalnum():
        code = "unclassified"
    kind, explanation = EXPLANATIONS.get(code, ("input", "Inspect the original reason and context in the source output."))
    details = dict(context or {})
    if reason != code:
        details["original_reason"] = reason
    return Event(level, kind, code, source, when, explanation, details)


def utc_ns(value):
    if type(value) is not int or not 0 <= value <= 8_000_000_000_000_000_000:
        return ""
    seconds, fraction = divmod(value, 10**9)
    date = datetime.fromtimestamp(seconds, timezone.utc)
    return f"{date:%Y-%m-%d %H:%M:%S}.{fraction//1_000_000:03d} UTC"


def pose_events(source, row):
    summary = row["summary"]
    if summary.get("clock_verified") is False:
        yield event(source, "pose_clock_unverified", "warning",
                    context={"timestamp_clock": summary.get("timestamp_clock")})
    for entry in summary.get("reset_events", []):
        kind = entry["kind"]
        level = "info" if kind in ("mavros_connected", "timesync_estimate_resumed") else "warning"
        yield event(source, kind, level, utc_ns(entry.get("bag_receive_ns")), entry)
    for entry in summary.get("unordered_samples", []):
        yield event(source, "timestamp_not_increasing", when=utc_ns(entry.get("bag_receive_ns")), context=entry)
    probes = [(entry["check"], entry["result"], "info") for entry in row.get("checks", [])]
    requested = [("requested lookup", data, "info" if data["accepted"] else "error") for data in row.get("lookups", [])]
    for check, result, level in probes + requested:
        stamp = result.get("query_ns")
        context = dict(check=check, accepted=result["accepted"], bracket=result.get("bracket", []))
        yield event(source, result.get("reason") or "pose_lookup_accepted", level,
                    f"odom header {stamp} ns" if type(stamp) is int else "", context)


def source_issues(row):
    profile = row.get("topic_profile", {})
    for issue in profile.get("issues", []):
        if issue["reason"] != "optional_topic_empty":
            topic = profile["bindings"][issue["role"]]["topic"]
            yield issue["reason"], topic, {"topic": topic}
    for topic, sample in row.get("topics", {}).items():
        for field, code in (("header_backwards", "timestamp_not_increasing"), ("header_duplicates", "source_header_repeated")):
            if sample.get(field, 0):
                yield code, topic, {"topic": topic, "count": sample[field]}
    camera = row.get("camera_recent", {})
    for code, keys in (
        ("camera_unmatched_headers", ("metadata_without_image_count", "image_without_metadata_count",
                                      "image_without_camera_info_count")),
        ("camera_record_conflict", ("invalid_metadata_count", "conflicting_geometry_count")),
    ):
        counts = {key: camera[key] for key in keys if camera.get(key)}
        if counts:
            yield code, "camera", counts
    for code in ("zero_pose_covariance", "invalid_imu_quaternion"):
        if row.get("quality", {}).get(code):
            yield code, code, {"count": row["quality"][code]}
    if row.get("fcu_connected") is False:
        yield "fcu_disconnected", "fcu", {}
    status = row.get("gnss_fix_status")
    if type(status) is int and status < 0:
        yield "gnss_no_fix", "gnss", {"fix_status": status}
    if row.get("gps_origin") is None:
        yield "pose_origin_unknown", "pose", {}
    if row.get("timesync") is None:
        yield "timesync_evidence_missing", "pose", {}


class DiagnosticFile:
    """Incrementally read complete JSONL rows or a finished MAVROS pose report."""

    def __init__(self, path):
        self.path = Path(path)
        self.identity = self.last_json = self.issue = None
        self.offset = self.line = 0
        self.active = {}
        self.present = False

    def rows(self, row):
        if row.get("schema") == "maritime.hardware_source_check":
            when = utc_ns(row.get("sampled_at_ns"))
            issues = list(source_issues(row))
            for code, scope, context in issues:
                previous = self.active.get((code, scope))
                if previous is None or (code == "timestamp_not_increasing" and context["count"] > previous["count"]):
                    yield event(self.path, code, "warning", when, context)
            if ("fcu_disconnected", "fcu") in self.active and row.get("fcu_connected") is True:
                yield event(self.path, "mavros_connected", "info", when)
            self.active = {(code, scope): context for code, scope, context in issues}
        elif row.get("summary", {}).get("schema") == "maritime.mavros_pose_summary":
            yield from pose_events(self.path, row)
        elif row.get("schema") == "maritime.track_report":
            for item in row.get("diagnostics", []):
                if item.get("status") in ("rejected", "ambiguous"):
                    context = dict(item, revision=row.get("revision"), state_at=row.get("state_at"),
                                   source_mode=row.get("source_mode"))
                    yield event(self.path, item.get("reason", "unclassified"),
                                "error" if item["status"] == "rejected" else "warning",
                                str(row.get("published_at") or ""), context)
        elif row.get("status") == "rejected":
            arrival = row.get("at_ns", row.get("arrival_ns"))
            stamp = row.get("event_stamp_ns")
            when = ""
            if type(arrival) is int:
                when = f"arrival clock {arrival} ns"
            elif type(stamp) is int:
                when = f"{row.get('event_clock_id', 'source clock')} {stamp} ns"
            yield event(self.path, row.get("reason", "unclassified"), when=when, context=row)
        else:
            raise ValueError("unsupported diagnostic record")

    def poll(self, *, final=False):
        try:
            with self.path.open("rb") as stream:
                self.present = True
                stat = os.fstat(stream.fileno())
                identity = (stat.st_dev, stat.st_ino)
                if self.identity != identity or stat.st_size < self.offset:
                    self.offset = self.line = 0
                    self.last_json = None
                    self.active.clear()
                self.identity = identity
                if self.path.suffix == ".json":
                    revision = (stat.st_mtime_ns, stat.st_size)
                    if revision != self.last_json:
                        try:
                            row = json.load(stream)
                        except (UnicodeError, ValueError):
                            # A JSON writer can be mid-write while the viewer polls.
                            if final:
                                self.last_json = revision
                                yield self.bad_record("incomplete or invalid JSON")
                        else:
                            self.last_json = revision
                            yield from self.decode(row)
                else:
                    stream.seek(self.offset)
                    for raw in stream:
                        if not raw.endswith(b"\n") and not final:
                            break
                        self.offset += len(raw)
                        self.line += 1
                        if raw.strip():
                            try:
                                row = json.loads(raw)
                            except (UnicodeError, ValueError) as exc:
                                yield self.bad_record(str(exc))
                            else:
                                yield from self.decode(row)
                self.issue = None
        except FileNotFoundError:
            self.present = False
        except OSError as exc:
            if str(exc) != self.issue:
                self.issue = str(exc)
                yield self.bad_record(self.issue)

    def decode(self, row):
        try:
            yield from self.rows(row)
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            yield self.bad_record(str(exc))

    def bad_record(self, detail):
        return event(self.path, "invalid_diagnostic_record", context={"line": self.line or None, "detail": detail})
