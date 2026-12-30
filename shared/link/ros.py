"""Small allowlist shared by the LAN publishers and receiver. No commands over DDS."""

import json
import time

from maritime_interfaces.msg import LinkSample, SurveyObject, SurveySnapshot
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

from .protocol import (
    BOAT_TOPICS,
    EVENTS,
    TOPICS,
    append,
    atomic,
    encode,
    identifier,
    session,
    utc,
)


def qos(topic):
    reliable = topic in EVENTS or topic == "survey/progress"
    return QoSProfile(
        depth=10 if topic in EVENTS else 1,
        reliability=ReliabilityPolicy.RELIABLE if reliable else ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.TRANSIENT_LOCAL
        if topic == "survey/progress"
        else DurabilityPolicy.VOLATILE,
    )


def kind(topic):
    return SurveySnapshot if topic == "survey/objects" else LinkSample


def message(topic, value, run, survey, sequence):
    if topic == "survey/objects":
        return SurveySnapshot(
            **dict(value, sent_at=utc(), objects=[SurveyObject(**o) for o in value["objects"]])
        )
    data = encode(value)
    if len(data) > (131072 if topic == "camera/preview" else 4096):
        raise ValueError("Oversized " + topic)
    return LinkSample(
        run_id=run, survey_id=survey, sequence=sequence, sent_at=utc(), payload_json=data.decode()
    )


class Receiver:
    def __init__(self, root, node):
        self.root = root
        self.last = {}
        for device, topics in (("drone", TOPICS), ("boat", BOAT_TOPICS)):
            for topic in topics:

                def accept(msg, device=device, topic=topic):
                    try:
                        self.store(device, topic, msg)
                    except (OSError, TypeError, KeyError, ValueError, RecursionError) as exc:
                        node.get_logger().warning(str(exc)[:160], throttle_duration_sec=2)

                node.create_subscription(kind(topic), f"/{device}/{topic}", accept, qos(topic))

    def store(self, device, topic, msg):
        run = identifier(msg.run_id, 64)
        if msg.survey_id:
            identifier(msg.survey_id)
        key = device + "/" + topic
        sample = {
            "run_id": run,
            "survey_id": msg.survey_id,
            "sent_at": msg.sent_at,
            "received_s": time.time(),
        }
        if topic == "survey/objects":
            objects = [{k: getattr(o, k) for k in o.get_fields_and_field_types()} for o in msg.objects]
            if any(
                not (-90 <= o["latitude_deg"] <= 90 and -180 <= o["longitude_deg"] <= 180)
                or not 0 <= o["semi_minor_m"] <= o["semi_major_m"]
                for o in objects
            ):
                raise ValueError("Invalid preview geometry")
            sample.update(
                revision=msg.revision, state_at=msg.state_at, synthetic=msg.synthetic, objects=objects
            )
        else:
            payload = json.loads(msg.payload_json)
            if not isinstance(payload, dict):
                raise ValueError("Object payload required")
            sample.update(sequence=msg.sequence, payload=payload)
        target = self.root / ".live" / (key + ".json")
        previous = self.last.get(key)
        if not previous and target.exists():
            previous = json.loads(target.read_bytes())
        if (
            previous
            and (run, msg.survey_id) == (previous["run_id"], previous["survey_id"])
            and (
                sample.get("revision", 0) < previous.get("revision", 0) or msg.sent_at <= previous["sent_at"]
            )
        ):
            return
        folder = session(self.root, "gcs", run)
        atomic(target, sample)
        self.last[key] = sample
        if topic != "camera/preview":
            append(folder / "network.jsonl", dict(topic=key, **sample))


class BoatPublisher:
    """Opt-in boat extension. Call on a dedicated LAN node, never on the mission node."""

    def __init__(self, node, run_id, root, profile="competition"):
        from .protocol import PROFILES

        if profile not in PROFILES:
            raise ValueError("Invalid profile")
        self.folder = session(root, "boat", run_id, profile=profile)
        self.run_id, self.profile = run_id, profile
        self.sequence = 0
        self.last = {}
        self.publishers = {
            key: node.create_publisher(LinkSample, "/boat/" + key, qos(key)) for key in BOAT_TOPICS
        }

    def publish(self, topic, payload, *, critical=False):
        if topic not in BOAT_TOPICS or not isinstance(payload, dict):
            raise ValueError("Expected boat heartbeat or diagnostics object")
        self.sequence += 1
        msg = message(topic, payload, self.run_id, "", self.sequence)
        append(
            self.folder / "telemetry.jsonl", {"topic": topic, "payload": payload, "sequence": self.sequence}
        )
        if topic == "diagnostics" and self.profile == "competition" and not critical:
            return False
        now = time.monotonic()
        period = 0.5 if topic == "diagnostics" and self.profile == "debug" else 1
        if now - self.last.get(topic, -10) < period:
            return False
        self.publishers[topic].publish(msg)
        self.last[topic] = now
        return True
