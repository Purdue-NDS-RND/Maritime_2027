"""Local subscriptions and a separate allowlisted ROS domain for the router."""

import json
import time
from base64 import b64encode

import rclpy
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor
from rclpy.serialization import serialize_message
from sensor_msgs.msg import CompressedImage, Image, NavSatFix
from std_msgs.msg import String

from shared.link.protocol import (
    MAX_REPORT,
    PROFILES,
    RATES,
    TOPICS,
    Budget,
    encode,
    snapshot,
)
from shared.link.ros import kind, message, qos


class Gateway:
    def __init__(self, survey, local, lan):
        self.survey = survey
        self.local = local
        self.publishers = {t: lan.create_publisher(kind(t), "/drone/" + t, qos(t)) for t in TOPICS}
        self.feedback = local.create_publisher(String, "/drone/link/survey_state", qos("survey/progress"))
        self.last, self.sequence, self.profile = {}, 0, None
        self.last_receivers = time.monotonic()
        self.reduced = False
        self.tx_bytes = 0
        self.tx_since = time.monotonic()
        if survey.preview:
            local.create_subscription(Image, "/camera/preview/image", self.preview, qos("camera/preview"))
        for topic, cls, source in [
            ("report", String, "/drone/perception/report"),
            ("position", NavSatFix, "/mavros/global_position/global"),
            ("status", String, "/drone/link/status"),
            ("survey/progress", String, "/drone/link/progress"),
            ("perception/diagnostics", String, "/drone/link/diagnostics"),
            ("alerts", String, "/drone/link/alerts"),
            ("camera/preview", CompressedImage, "/drone/link/preview"),
        ]:
            if topic != "camera/preview" or survey.preview:
                local.create_subscription(cls, source, lambda msg, t=topic: self.input(t, msg), qos(topic))
        local.create_timer(0.05, self.tick)

    def preview(self, msg):
        """Consume only the existing local BGR preview, never the full camera feed."""
        if self.survey.state["profile"] != "debug" or self.reduced:
            return
        now = time.monotonic()
        if now - self.last.get("jpeg", -10) < 1:
            return
        self.last["jpeg"] = now
        if (
            msg.encoding != "bgr8"
            or not msg.width
            or not msg.height
            or msg.step < 3 * msg.width
            or len(msg.data) != msg.step * msg.height
        ):
            self.survey.fault = "Invalid BGR camera preview"
            return
        import cv2
        import numpy as np

        try:
            pixels = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.step)
            image = pixels[:, : 3 * msg.width].reshape(msg.height, msg.width, 3)
            if msg.width > 480:
                image = cv2.resize(image, (480, max(1, round(480 * msg.height / msg.width))))
            ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 60])
            if ok:
                self.input("camera/preview", CompressedImage(format="jpeg", data=jpg.tobytes()))
        except (cv2.error, ValueError) as exc:
            self.survey.fault = str(exc)[:160]

    def input(self, topic, msg):
        service = self.survey
        try:
            if topic == "report":
                if len(msg.data) > MAX_REPORT:
                    raise ValueError("Oversized source report")
                service.ingest(json.loads(msg.data))
                return
            if topic == "position":
                if msg.status.status < 0 or not (-90 <= msg.latitude <= 90 and -180 <= msg.longitude <= 180):
                    service.samples.pop(topic, None)
                    return
                value = {
                    "latitude_deg": msg.latitude,
                    "longitude_deg": msg.longitude,
                    "stamp_ns": msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec,
                }
            elif topic == "camera/preview":
                if not service.preview or service.state["profile"] != "debug":
                    return
                if "jpeg" not in msg.format.lower() or len(msg.data) > 90_000:
                    raise ValueError("Preview must be a JPEG up to 90 kB")
                value = {"jpeg": b64encode(msg.data).decode()}
            else:
                if len(msg.data) > 3072:
                    raise ValueError("Oversized local telemetry")
                value = json.loads(msg.data)
                if not isinstance(value, dict) or len(encode(value)) > 3072:
                    raise ValueError("Expected small JSON object")
            with service.lock:
                if topic == "alerts":
                    service.event(topic, value)
                else:
                    service.samples[topic] = (time.monotonic(), value)
        except (ValueError, TypeError, KeyError, OSError, RecursionError) as exc:
            service.fault = str(exc)[:160]
            service.dropped += 1
            self.local.get_logger().warning(service.fault, throttle_duration_sec=2)

    def send(self, topic, value):
        s = self.survey.state
        self.sequence += 1
        msg = message(topic, value, s["run_id"], s["survey_id"], self.sequence)
        optional = topic in ("camera/preview", "perception/diagnostics", "survey/objects")
        size = len(serialize_message(msg))
        if self.budget.allow(size, optional):
            self.tx_bytes += size
            self.publishers[topic].publish(msg)
            return True
        self.survey.dropped += 1
        return False

    def tick(self):
        service = self.survey
        with service.lock:
            try:
                self.publish(time.monotonic())
            except (OSError, ValueError, TypeError, AssertionError) as exc:
                service.fault = str(exc)[:160]
                self.local.get_logger().warning(service.fault, throttle_duration_sec=2)

    def publish(self, now):
        service = self.survey
        s = service.state
        if self.profile != s["profile"]:
            self.profile = s["profile"]
            self.budget = Budget(PROFILES[self.profile])
        if self.publishers["heartbeat"].get_subscription_count():
            self.last_receivers = now
        self.reduced = now - self.last_receivers > 3
        for _ in range(min(3, len(service.events))):
            if self.send(*service.events[0]):
                service.events.popleft()
            else:
                break
        for topic, rates in RATES.items():
            hz = rates[self.profile == "debug"]
            if self.reduced:
                if topic in ("camera/preview", "perception/diagnostics"):
                    continue
                if topic == "survey/objects":
                    hz = 0.5
            if not hz or now - self.last.get(topic, -10) < 1 / hz - 0.001:
                continue
            self.last[topic] = now
            stamp, value = service.samples.get(topic, (0, None))
            if now - stamp > 2:
                value = None
            if topic == "heartbeat":
                rate = round(self.tx_bytes * 8 / max(now - self.tx_since, 0.001))
                self.tx_since, self.tx_bytes = now, 0
                value = {
                    "profile": self.profile,
                    "reduced": self.reduced,
                    "dropped": service.dropped,
                    "ros_payload_bps": rate,
                }
                self.feedback.publish(
                    String(
                        data=encode(
                            {
                                k: s[k]
                                for k in (
                                    "run_id",
                                    "survey_id",
                                    "phase",
                                    "profile",
                                    "revision",
                                    "record_sensors",
                                )
                            }
                        ).decode()
                    )
                )
            elif topic == "status":
                info = service.status()
                info.pop("pending")
                value = dict(info, telemetry=value)
            elif topic == "survey/progress":
                last_input = service.samples.get("report_time")
                value = {
                    "phase": s["phase"],
                    "revision": s["revision"],
                    "coverage": value,
                    "input_age_s": None if last_input is None else now - last_input,
                }
            elif topic == "survey/objects" and service.latest and s["phase"] == "collecting":
                value = snapshot(s["run_id"], service.latest)
            if value is not None:
                self.send(topic, value)


def spin(survey, domain):
    rclpy.init(args=[])
    local = rclpy.create_node("maritime_drone_input")
    if local.context.get_domain_id() == domain:
        raise ValueError("Choose a LAN domain distinct from the local ROS domain")
    network = Context()
    network.init(args=[], domain_id=domain)
    lan = rclpy.create_node(
        "maritime_drone_export", context=network, enable_rosout=False, start_parameter_services=False
    )
    executor = SingleThreadedExecutor(context=local.context)
    try:
        Gateway(survey, local, lan)
        executor.add_node(local)
        executor.spin()
    finally:
        executor.shutdown()
        lan.destroy_node()
        network.try_shutdown()
        local.destroy_node()
        rclpy.try_shutdown()
