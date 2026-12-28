"""Raw MAVROS pose adapter: exported navigation.jsonl -> segmented body-pose lookups.

Reads the rows written by `rosbag_audit --export-camera` and answers, for a query time on
the odometry header clock, where the vehicle body was and how it was oriented. Every
result carries its bracket times, continuous segment, origin and quality, or the reason
the lookup was rejected. Poses stay in the observed MAVROS `map`/`base_link` frames; this
module never emits accepted `survey_enu` VehicleState records (see drone/README.md).
"""
import argparse
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
import json
import math
from pathlib import Path

import numpy as np

from ..replay import write_json
from ..timing import interpolate
from ..validation import Unavailable, rotation

ODOM_TOPIC = "/mavros/local_position/odom"
ORIGIN_TOPIC = "/mavros/global_position/gp_origin"
STATE_TOPIC = "/mavros/state"
TIMESYNC_TOPIC = "/mavros/timesync_status"
FIX_TOPIC = "/mavros/global_position/global"
TF_STATIC_TOPIC = "/tf_static"
CLOCK_ID = "mavros_odom_header"
DEFAULT_MAX_GAP_S = 0.2
# The archived MAVROS status stream runs at 10 Hz. This receive-clock window allows
# dropped statuses and measures evidence age only, never exposure alignment.
MAX_TIMESYNC_AGE_NS = 1_000_000_000
NAVSAT_STATUS = {-1: "no_fix", 0: "fix", 1: "sbas_fix", 2: "gbas_fix"}


def stamp_ns(message):
    stamp = message["header"]["stamp"]
    sec, nanosec = stamp["sec"], stamp["nanosec"]
    if type(sec) is not int or type(nanosec) is not int or sec < 0 or not 0 <= nanosec < 1_000_000_000:
        raise Unavailable("invalid_ros_timestamp")
    return sec*1_000_000_000+nanosec


def xyz(value):
    return [value.get("x"), value.get("y"), value.get("z")]


def finite(values):
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)


def covariance_quality(values):
    """Known/unknown/invalid meaning of a 6x6 ROS covariance, never zero-as-certain."""
    if not isinstance(values, list) or len(values) != 36 or not finite(values):
        return "invalid"
    matrix = np.asarray(values, dtype=float).reshape(6, 6)
    if not np.any(matrix):
        return "unavailable"
    if not np.allclose(matrix, matrix.T, atol=1e-10) or np.linalg.eigvalsh((matrix+matrix.T)/2)[0] < -1e-10:
        return "invalid"
    return "reported_unverified"


def origin_id(message):
    p = message["position"]
    return "gp_origin:{}:{!r},{!r},{!r}".format(message["header"].get("frame_id", ""),
                                                p["latitude"], p["longitude"], p["altitude"])


@dataclass(frozen=True)
class PoseSample:
    """One odometry message, kept with enough source detail to explain any lookup."""
    index: int
    stamp_ns: int
    bag_receive_ns: int
    frame_id: str
    child_frame_id: str
    position: np.ndarray
    attitude: object
    quaternion_xyzw: tuple
    velocity_map: np.ndarray
    angular_velocity_map: np.ndarray
    pose_covariance: str
    twist_covariance: str
    segment_id: str
    origin_id: str
    clock_quality: str
    invalid_reasons: tuple

    @property
    def valid(self):
        return not self.invalid_reasons


@dataclass
class PoseSeries:
    samples: list
    events: list = field(default_factory=list)
    origins: dict = field(default_factory=dict)
    fixes: list = field(default_factory=list)
    max_gap_ns: int = round(DEFAULT_MAX_GAP_S*1e9)
    expected_frames: tuple = ("map", "base_link")
    unordered: list = field(default_factory=list)
    fixes_by_segment: dict = field(default_factory=dict)

    def __post_init__(self):
        self.times = [s.stamp_ns for s in self.samples]

    def lookup(self, query_ns):
        """Pose at query_ns on the odometry header clock, or an explicit rejection."""
        if type(query_ns) is not int or query_ns < 0:
            return reject(query_ns, "invalid_query_time")
        if not self.samples or query_ns < self.times[0] or query_ns > self.times[-1]:
            return reject(query_ns, "outside_recorded_coverage")
        index = bisect_left(self.times, query_ns)
        if self.times[index] == query_ns:
            sample = self.samples[index]
            problem = sample_problem(sample)
            if problem:
                return reject(query_ns, problem, (sample,))
            return accept(query_ns, sample, sample, 0., sample.position, sample.attitude,
                          sample.velocity_map, sample.angular_velocity_map,
                          self.gnss_at(query_ns, sample.segment_id))
        a, b = self.samples[index-1], self.samples[index]
        if a.segment_id != b.segment_id:
            return reject(query_ns, "cross_segment_bracket", (a, b))
        if a.origin_id != b.origin_id:
            return reject(query_ns, "cross_origin_bracket", (a, b))
        if b.stamp_ns-a.stamp_ns > self.max_gap_ns:
            return reject(query_ns, "sample_gap_exceeded", (a, b))
        for sample in (a, b):
            problem = sample_problem(sample)
            if problem:
                return reject(query_ns, "bracket_" + problem, (a, b))
        alpha = (query_ns-a.stamp_ns)/(b.stamp_ns-a.stamp_ns)
        position, attitude = interpolate(a, b, alpha)
        return accept(query_ns, a, b, alpha, position, attitude,
                      (1-alpha)*a.velocity_map+alpha*b.velocity_map,
                      (1-alpha)*a.angular_velocity_map+alpha*b.angular_velocity_map,
                      self.gnss_at(query_ns, a.segment_id))

    def gnss_at(self, query_ns, segment_id):
        """Latest NavSatFix on this segment at or before the odometry query."""
        fixes = self.fixes_by_segment.get(segment_id, ())
        index = bisect_right(fixes, query_ns, key=lambda f: f["stamp_ns"])
        return fixes[index-1] if index else None

    def summary(self):
        segments = {}
        for s in self.samples:
            item = segments.setdefault(s.segment_id, dict(segment_id=s.segment_id, origin_ids=[],
                sample_count=0, valid_count=0, clock_unknown_count=0, first_stamp_ns=s.stamp_ns))
            item["sample_count"] += 1
            item["valid_count"] += s.valid and s.clock_quality == "known"
            item["clock_unknown_count"] += s.clock_quality != "known"
            item["last_stamp_ns"] = s.stamp_ns
            if s.origin_id not in item["origin_ids"]:
                item["origin_ids"].append(s.origin_id)
        gaps = np.diff(self.times) if len(self.times) > 1 else np.array([], dtype=int)
        invalid = {}
        for s in self.samples+self.unordered:
            for reason in s.invalid_reasons:
                invalid[reason] = invalid.get(reason, 0)+1
        return dict(schema="maritime.mavros_pose_summary", version=1,
            odometry_count=len(self.samples)+len(self.unordered),
            valid_sample_count=sum(s.valid for s in self.samples),
            unordered_samples=[describe(s) for s in self.unordered],
            invalid_sample_reasons=invalid,
            first_stamp_ns=self.times[0] if self.times else None,
            last_stamp_ns=self.times[-1] if self.times else None,
            source_frames=sorted({f"{s.frame_id}->{s.child_frame_id}" for s in self.samples}),
            timestamp_clock=CLOCK_ID, clock_verified=False,
            quaternion_order="xyzw", position_frame="parent (odometry header frame_id)",
            velocity_frame="parent; twist.linear/angular rotated once from child body frame",
            pose_covariance=count_values(s.pose_covariance for s in self.samples),
            twist_covariance=count_values(s.twist_covariance for s in self.samples),
            max_gap_s=self.max_gap_ns*1e-9,
            sample_gap_ns=dict(median=int(np.median(gaps)) if len(gaps) else None,
                               max=int(gaps.max()) if len(gaps) else None,
                               over_limit=int((gaps > self.max_gap_ns).sum())),
            segments=list(segments.values()), origins=self.origins, reset_events=self.events,
            gnss_fix_status=count_values(f["status_label"] for f in self.fixes),
            first_fix_after_reset=[first_fix_after(self.fixes, e) for e in self.events
                                   if e["kind"] in ("mavros_disconnected", "fcu_clock_reset")],
            accepted_vehicle_state=False,
            unresolved=["map-to-survey_enu transform and origin altitude datum",
                        "body/antenna position reference point", "true heading validity",
                        "height validity", "odometry header clock vs camera exposure clock",
                        "pose uncertainty model (recorded odometry covariance is all zero)"])


def count_values(values):
    result = {}
    for value in values:
        result[str(value)] = result.get(str(value), 0)+1
    return result


def first_fix_after(fixes, event):
    for fix in fixes:
        if fix["bag_receive_ns"] >= event["bag_receive_ns"]:
            return dict(event=event["kind"], event_receive_ns=event["bag_receive_ns"], fix=fix)
    return dict(event=event["kind"], event_receive_ns=event["bag_receive_ns"], fix=None)


def sample_problem(sample):
    if not sample.valid:
        return "invalid_pose:" + ",".join(sample.invalid_reasons)
    if sample.clock_quality != "known":
        return "clock_" + sample.clock_quality
    if sample.origin_id is None:
        return "origin_unknown"
    return None


def describe(sample):
    return dict(stamp_ns=sample.stamp_ns, bag_receive_ns=sample.bag_receive_ns, index=sample.index,
                segment_id=sample.segment_id, origin_id=sample.origin_id, clock_quality=sample.clock_quality,
                invalid_reasons=list(sample.invalid_reasons))


def reject(query_ns, reason, samples=()):
    return dict(query_ns=query_ns, accepted=False, reason=reason,
                bracket=[describe(s) for s in samples])


def accept(query_ns, a, b, alpha, position, attitude, velocity, angular_velocity, gnss):
    return dict(query_ns=query_ns, accepted=True, reason=None, exact=a is b, alpha=alpha,
                bracket=[describe(a)] if a is b else [describe(a), describe(b)],
                bracket_stamps_ns=[a.stamp_ns, b.stamp_ns], clock_id=CLOCK_ID,
                frame_id=a.frame_id, child_frame_id=a.child_frame_id,
                segment_id=a.segment_id, origin_id=a.origin_id,
                position_m=[float(v) for v in position],
                quaternion_xyzw=[float(v) for v in attitude.as_quat(canonical=False)],
                velocity_m_s=[float(v) for v in velocity],
                angular_velocity_rad_s=[float(v) for v in angular_velocity],
                pose_covariance=a.pose_covariance if a.pose_covariance == b.pose_covariance else "mixed",
                gnss_evidence=gnss)


class SegmentTracker:
    """Split continuity at reconnects, FCU clock resets and origin changes.

    A reconnect is one episode: it opens at the first reset evidence and closes once
    MAVROS reports connected and time sync has a fresh nonzero estimate. Odometry received
    while an episode is open starts the new segment but has an unknown clock.
    """

    def __init__(self):
        self.segment = 0
        self.pending = []
        self.events = []
        self.episode_open = False
        self.connected = None
        self.sync_received_ns = None
        self.last_offset = None
        self.last_remote = None
        self.tf_static_seen = 0
        self.origin = None
        self.origins = {}

    def event(self, kind, received, detail, opens_episode=True):
        self.events.append(dict(kind=kind, bag_receive_ns=received, **detail))
        if opens_episode:
            if not self.episode_open:
                self.pending.append(kind)
            self.episode_open = True
            self.connected = False if kind == "mavros_disconnected" else self.connected
            self.sync_received_ns = None
        else:
            self.pending.append(kind)

    def observe(self, row):
        topic, message, received = row["topic"], row["message"], row["bag_receive_ns"]
        if topic == STATE_TOPIC:
            connected = message.get("connected")
            if connected is False and self.connected is not False:
                self.event("mavros_disconnected", received, dict(stamp_ns=stamp_ns(message)))
            elif connected is True and self.connected is False:
                self.events.append(dict(kind="mavros_connected", bag_receive_ns=received,
                                        stamp_ns=stamp_ns(message), mode=message.get("mode")))
            self.connected = connected
        elif topic == TIMESYNC_TOPIC:
            offset, remote = message.get("estimated_offset_ns"), message.get("remote_timestamp_ns")
            if type(offset) is not int or type(remote) is not int or remote < 0:
                return
            if self.last_remote is not None and remote < self.last_remote:
                self.event("fcu_clock_reset", received, dict(previous_remote_ns=self.last_remote, remote_ns=remote))
            elif offset == 0 and self.last_offset not in (None, 0):
                self.event("timesync_restart", received, dict(previous_offset_ns=self.last_offset))
            elif offset != 0 and remote > 0 and (self.last_remote is None or remote > self.last_remote):
                if self.episode_open and self.sync_received_ns is None:
                    self.events.append(dict(kind="timesync_estimate_resumed", bag_receive_ns=received,
                                            estimated_offset_ns=offset, previous_offset_ns=self.last_offset))
                self.sync_received_ns = received
            self.last_offset, self.last_remote = offset, remote
        elif topic == TF_STATIC_TOPIC:
            self.tf_static_seen += 1
            if self.tf_static_seen > 1:
                self.event("tf_static_republished", received, {})
        elif topic == ORIGIN_TOPIC:
            identity = origin_id(message)
            if identity not in self.origins:
                position = message["position"]
                self.origins[identity] = dict(latitude=position["latitude"], longitude=position["longitude"],
                    altitude=position["altitude"], frame_id=message["header"].get("frame_id"),
                    altitude_datum="unverified", first_receive_ns=received)
            if self.origin is not None and identity != self.origin:
                self.event("origin_changed", received, dict(previous=self.origin, origin_id=identity),
                           opens_episode=False)
            self.origin = identity
        if self.episode_open and self.clock_ready(received):
            self.episode_open = False

    def clock_ready(self, received):
        return (self.connected is True and self.sync_received_ns is not None
                and received - self.sync_received_ns <= MAX_TIMESYNC_AGE_NS)

    @property
    def segment_id(self):
        return f"segment-{self.segment + bool(self.pending):03d}"

    def next_sample(self, received):
        if self.pending:
            self.segment += 1
            self.pending = []
        clock = "known" if self.clock_ready(received) else "unknown"
        return self.segment_id, clock


def odometry_sample(index, row, previous_stamp, segment_id, clock_quality, origin, expected_frames):
    message = row["message"]
    reasons = []
    try:
        stamp = stamp_ns(message)
    except (Unavailable, KeyError, TypeError):
        raise Unavailable(f"odometry_row_{index}_timestamp_invalid")
    if previous_stamp is not None and stamp <= previous_stamp:
        reasons.append("timestamp_not_increasing")
    frames = (message["header"].get("frame_id"), message.get("child_frame_id"))
    if frames != tuple(expected_frames):
        reasons.append("unexpected_frames")
    pose, twist = message["pose"]["pose"], message["twist"]["twist"]
    position = xyz(pose["position"])
    q = [pose["orientation"].get(k) for k in "xyzw"]
    if not finite(position):
        reasons.append("nonfinite_position")
        position = [math.nan]*3
    try:
        attitude = rotation(q)
    except Unavailable:
        reasons.append("invalid_quaternion")
        attitude = None
    linear, angular = xyz(twist["linear"]), xyz(twist["angular"])
    if not finite(linear) or not finite(angular):
        reasons.append("nonfinite_twist")
    if attitude is not None and finite(linear) and finite(angular):
        velocity, rate = attitude.apply(linear), attitude.apply(angular)
    else:
        velocity, rate = np.full(3, math.nan), np.full(3, math.nan)
    pose_cov = covariance_quality(message["pose"].get("covariance"))
    if pose_cov == "invalid":
        reasons.append("invalid_pose_covariance")
    return PoseSample(index, stamp, row["bag_receive_ns"], frames[0], frames[1], np.asarray(position, dtype=float),
                      attitude, tuple(q), velocity, rate, pose_cov,
                      covariance_quality(message["twist"].get("covariance")), segment_id, origin,
                      clock_quality, tuple(reasons))


def fix_record(row):
    message = row["message"]
    status = message.get("status", {}).get("status")
    cov = message.get("position_covariance")
    return dict(stamp_ns=stamp_ns(message), bag_receive_ns=row["bag_receive_ns"], status=status,
                status_label=NAVSAT_STATUS.get(status, "unknown"), valid=status is not None and status >= 0,
                latitude=message.get("latitude"), longitude=message.get("longitude"),
                altitude=message.get("altitude"), position_covariance=cov,
                position_covariance_type=message.get("position_covariance_type"))


def build_series(rows, *, max_gap_s=DEFAULT_MAX_GAP_S, expected_frames=("map", "base_link")):
    """Rows must be in bag receive order, as rosbag_audit writes them."""
    if not math.isfinite(max_gap_s) or max_gap_s <= 0:
        raise Unavailable("invalid_max_gap")
    tracker, samples, fixes, fixes_by_segment = SegmentTracker(), [], [], {}
    previous_stamp, previous_receive = None, None
    for row in rows:
        received = row.get("bag_receive_ns")
        if type(received) is not int:
            raise Unavailable("missing_bag_receive_ns")
        if previous_receive is not None and received < previous_receive:
            raise Unavailable("navigation_rows_not_in_receive_order")
        previous_receive = received
        topic = row.get("topic")
        if topic == ODOM_TOPIC:
            segment_id, clock = tracker.next_sample(received)
            sample = odometry_sample(len(samples), row, previous_stamp, segment_id, clock,
                                     tracker.origin, expected_frames)
            if sample.valid or "timestamp_not_increasing" not in sample.invalid_reasons:
                previous_stamp = max(previous_stamp or 0, sample.stamp_ns)
            samples.append(sample)
        elif topic == FIX_TOPIC:
            fix = fix_record(row)
            fixes.append(fix)
            fixes_by_segment.setdefault(tracker.segment_id, []).append(fix)
        else:
            tracker.observe(row)
    # Lookups need a time-ordered series; keep backward samples visible but out of brackets.
    ordered = sorted((s for s in samples if "timestamp_not_increasing" not in s.invalid_reasons),
                     key=lambda s: s.stamp_ns)
    segment_starts = {}
    for sample in ordered:
        segment_starts.setdefault(sample.segment_id, sample.stamp_ns)
    for segment_id, segment_fixes in fixes_by_segment.items():
        # Keep fixes before the first new header in the audit, outside pose lookups.
        start = segment_starts.get(segment_id)
        fixes_by_segment[segment_id] = sorted(
            (fix for fix in segment_fixes if segment_id == "segment-000"
             or (start is not None and fix["stamp_ns"] >= start)),
            key=lambda fix: fix["stamp_ns"])
    return PoseSeries(ordered, tracker.events, tracker.origins, sorted(fixes, key=lambda f: f["stamp_ns"]),
                      round(max_gap_s*1e9), tuple(expected_frames),
                      [s for s in samples if "timestamp_not_increasing" in s.invalid_reasons],
                      fixes_by_segment)


def load_rows(path):
    with Path(path).open() as stream:
        for number, text in enumerate(stream, 1):
            if text.strip():
                try:
                    yield json.loads(text)
                except json.JSONDecodeError as exc:
                    raise Unavailable(f"navigation_jsonl_line_{number}_invalid") from exc


def load_series(path, **options):
    return build_series(load_rows(path), **options)


def offline_checks(series):
    """Guide step 5: pick query times from the odometry timeline and record the outcome."""
    s, results = series.samples, []
    usable = [i for i in range(len(s)-1) if not sample_problem(s[i]) and not sample_problem(s[i+1])
              and s[i].segment_id == s[i+1].segment_id and s[i+1].stamp_ns-s[i].stamp_ns <= series.max_gap_ns]
    if usable:
        i = usable[len(usable)//2]
        results.append(dict(check="exact_lookup", result=series.lookup(s[i].stamp_ns),
                            recorded=dict(position_m=s[i].position.tolist(), quaternion_xyzw=list(s[i].quaternion_xyzw))))
        results.append(dict(check="between_samples", result=series.lookup((s[i].stamp_ns+s[i+1].stamp_ns)//2)))
    if s:
        results.append(dict(check="before_coverage", result=series.lookup(s[0].stamp_ns-1)))
        results.append(dict(check="after_coverage", result=series.lookup(s[-1].stamp_ns+1)))
    for i in range(len(s)-1):
        a, b = s[i], s[i+1]
        middle = (a.stamp_ns+b.stamp_ns)//2
        if a.segment_id != b.segment_id:
            results.append(dict(check="reset_hole_or_cross_segment", gap_s=(b.stamp_ns-a.stamp_ns)*1e-9,
                                result=series.lookup(middle)))
        elif b.stamp_ns-a.stamp_ns > series.max_gap_ns:
            results.append(dict(check="excessive_gap", gap_s=(b.stamp_ns-a.stamp_ns)*1e-9,
                                result=series.lookup(middle)))
    for sample in s:
        if sample_problem(sample):
            results.append(dict(check="invalid_or_unknown_sample", result=series.lookup(sample.stamp_ns)))
            break
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--navigation", required=True, help="navigation.jsonl from rosbag_audit --export-camera")
    parser.add_argument("--output", required=True, help="New JSON file for the summary, checks and lookups")
    parser.add_argument("--max-gap-s", type=float, default=DEFAULT_MAX_GAP_S,
                        help="Largest odometry bracket allowed for interpolation (default %(default)s)")
    parser.add_argument("--query-ns", type=int, action="append", default=[],
                        help="Extra lookup time on the odometry header clock; repeatable")
    args = parser.parse_args()
    if Path(args.output).exists():
        raise Unavailable("pose_output_must_be_new")
    series = load_series(args.navigation, max_gap_s=args.max_gap_s)
    report = dict(navigation=str(Path(args.navigation).resolve()), summary=series.summary(),
                  checks=offline_checks(series),
                  lookups=[series.lookup(t) for t in args.query_ns])
    write_json(args.output, report)
    print(json.dumps(dict(summary={k: report["summary"][k] for k in (
        "odometry_count", "valid_sample_count", "source_frames", "pose_covariance", "origins")},
        segments=report["summary"]["segments"],
        checks=[dict(check=c["check"], accepted=c["result"]["accepted"], reason=c["result"]["reason"],
                     bracket_stamps_ns=c["result"].get("bracket_stamps_ns")) for c in report["checks"]]),
        indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
