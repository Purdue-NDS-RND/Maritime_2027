"""Run and verify the Iris precision flight in a disposable Gazebo/SITL instance."""

import os

# The position fields in LANDING_TARGET require MAVLink 2.
os.environ["MAVLINK20"] = "1"

from collections import deque
from contextlib import closing
import csv
import json
import math
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import cv2
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.transport13 import Node
import numpy as np
from pymavlink import mavutil

from camera_check import frames, marker_detector


ASSETS = Path(__file__).resolve().parent
MAV = mavutil.mavlink
TAKEOFF_ALT = 5.0
RTL_HOVER_ALT = 4.0
SMALL_TAG_ALT = 0.85
DROPOFF_OFFSET = (1.7, -1.3)  # east, north in metres
CAMERA_DOWN_OFFSET = 0.11  # Camera below the Iris body origin, in metres.
TRUTH_TOPIC = "/world/iris_competition/pose/info"


def marker_layout(path):
    with path.open(newline="") as source:
        rows = {row["source_name"]: row for row in csv.DictReader(source)}
    drop = rows["launch_target"]
    # Each set of corners is relative to the intended aim point: the drop
    # marker centre or the takeoff platform centre. X points east, Y north.
    layouts = {}
    for label in ("launch_target", "takeoff", "takeoff_small"):
        row = rows[label]
        marker_id = int(row["id"])
        half = float(row["tag_side_m"]) / 2
        north = 0.0 if label == "launch_target" else float(row["north_m"])
        layouts[marker_id] = np.array([
            [-half, north + half, 0], [half, north + half, 0],
            [half, north - half, 0], [-half, north - half, 0],
        ], dtype=np.float64)
    return int(drop["id"]), (int(rows["takeoff"]["id"]), int(rows["takeoff_small"]["id"])), layouts, (
        float(drop["east_m"]), float(drop["north_m"])
    )


def gps_approach(east, north):
    lat, lon, *_ = map(float, (ASSETS / "sitl-home.txt").read_text().split(","))
    # For this short ENU leg, convert the simulated map offset to WGS84.
    phi = math.radians(lat)
    metres_lat = 111132.92 - 559.82 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
    metres_lon = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi)
    return round((lat + north / metres_lat) * 1e7), round((lon + east / metres_lon) * 1e7)


class Vision:
    def __init__(self, layouts):
        intrinsics = ET.parse(ASSETS / "down_camera.sdf").find("./camera/lens/intrinsics")
        fx, fy, cx, cy = (float(intrinsics.findtext(key)) for key in ("fx", "fy", "cx", "cy"))
        self.camera = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])
        self.layouts = layouts
        self.detect = marker_detector(refine=True)

    def locate(self, rgb, expected):
        corners, ids, _ = self.detect(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
        if ids is None:
            return None
        detections = dict(zip(ids.ravel(), corners))
        # Either pad tag yields a pose to the same platform centre.
        for marker_id in expected:
            if marker_id not in detections:
                continue
            pixels = detections[marker_id].reshape(4, 2).astype(np.float64)
            world = self.layouts[marker_id]
            solved, rotation, translation = cv2.solvePnP(world, pixels, self.camera, None)
            if not solved:
                continue
            projected, _ = cv2.projectPoints(world, rotation, translation, self.camera, None)
            errors = np.linalg.norm(projected.reshape(4, 2) - pixels, axis=1)
            right, aft, down = translation.ravel()
            if errors.max() <= 2.5 and 0.04 < down < 12 and np.linalg.norm(translation) < 15:
                return marker_id, (-aft, right, down)
        return None


class Flight:
    def __init__(self, link, images, vision, track, truth, moving_deck):
        self.link = link
        self.images = images
        self.vision = vision
        self.track = track
        self.truth = truth
        self.moving_deck = moving_deck
        self.telemetry = {}
        self.expected = ()
        self.detection = None
        self.next_heartbeat = 0
        self.next_radio = 0
        self.center_throttle = False
        self.next_record = 0
        self.phase = ""
        self.samples = {}

    @property
    def position(self):
        return self.telemetry.get("GLOBAL_POSITION_INT")

    @property
    def speed(self):
        return math.hypot(self.position.vx, self.position.vy) / 100

    @property
    def mode(self):
        heartbeat = self.telemetry.get("HEARTBEAT")
        return mavutil.mode_string_v10(heartbeat) if heartbeat is not None else None

    @property
    def armed(self):
        heartbeat = self.telemetry.get("HEARTBEAT")
        return heartbeat is not None and heartbeat.base_mode & MAV.MAV_MODE_FLAG_SAFETY_ARMED

    @property
    def horizontal_error(self):
        attitude = self.telemetry.get("ATTITUDE")
        if self.detection is None or attitude is None:
            return math.inf
        forward, right, down = self.detection[1]
        down += CAMERA_DOWN_OFFSET
        roll, pitch = attitude.roll, attitude.pitch
        # Undo roll and pitch when judging centering. Yaw only rotates the
        # horizontal vector and does not affect its length.
        level_right = math.cos(roll) * right - math.sin(roll) * down
        level_down = math.sin(roll) * right + math.cos(roll) * down
        level_forward = math.cos(pitch) * forward + math.sin(pitch) * level_down
        return math.hypot(level_forward, level_right)

    def step(self):
        try:
            stamp, rgb = next(self.images)
        except StopIteration:
            raise RuntimeError(f"{self.phase}: camera stream ended") from None
        now = time.monotonic()
        if now >= self.next_heartbeat:
            self.link.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
            self.next_heartbeat = now + 1
        if self.center_throttle and now >= self.next_radio:
            self.set_throttle_override(1500)
            self.next_radio = now + 0.2
        while (message := self.link.recv_match(blocking=False)) is not None:
            if message.get_srcSystem() != self.link.target_system:
                continue
            kind = message.get_type()
            self.telemetry[kind] = message
            if kind == "STATUSTEXT":
                print(f"ArduCopter: {message.text}")
        expected = self.expected
        if self.mode == "LAND" and self.position and self.position.relative_alt < SMALL_TAG_ALT * 1000:
            expected = expected[::-1]
        self.detection = self.vision.locate(rgb, expected) if expected else None
        if self.detection is not None:
            marker, (forward, right, down) = self.detection
            # Gazebo +X looks down after the camera's +90 deg pitch. Optical
            # +x is body right, +y is aft, and +z is body down.
            self.link.mav.landing_target_send(
                stamp[0] * 1_000_000 + stamp[1] // 1000, marker, MAV.MAV_FRAME_BODY_FRD,
                0, 0, math.sqrt(forward**2 + right**2 + down**2), 0, 0,
                forward, right, down, (1, 0, 0, 0), MAV.LANDING_TARGET_TYPE_VISION_FIDUCIAL, 1,
            )
        if now >= self.next_record:
            self.next_record = now + 0.2
            truth = self.truth[-1] if self.truth else {}
            sample = {
                "phase": self.phase, "sim_time_s": stamp[0] + stamp[1] / 1e9,
                "mode": self.mode, "armed": bool(self.armed),
                "relative_alt_m": self.position.relative_alt / 1000 if self.position else None,
                "speed_m_s": self.speed if self.position else None, "vision": self.detection,
                "truth_enu_m": truth.get("iris"),
                "deck_enu_m": truth.get("takeoff_platform"),
            }
            print(json.dumps(sample), file=self.track, flush=True)
            self.samples.setdefault(self.phase, []).append(sample)

    def wait(self, phase, timeout, condition, *, hold=0, mode=None):
        self.phase = phase
        print(phase)
        deadline = time.monotonic() + timeout
        stable_since = None
        while time.monotonic() < deadline:
            self.step()
            if mode is not None and (self.mode != mode or not self.armed):
                raise RuntimeError(f"{phase}: unexpected mode or disarm ({self.mode})")
            if mode == "LOITER" and abs(self.position.relative_alt / 1000 - TAKEOFF_ALT) > 0.75:
                raise RuntimeError(f"{phase}: could not maintain hover altitude")
            now = time.monotonic()
            if condition():
                if stable_since is None:
                    stable_since = now
                if now - stable_since >= hold:
                    return
            else:
                stable_since = None
        raise RuntimeError(f"{phase}: timed out, last mode {self.mode}, target {self.detection}")

    def command(self, command, *params):
        self.telemetry.pop("COMMAND_ACK", None)
        self.link.mav.command_long_send(
            self.link.target_system, self.link.target_component, command, 0,
            *params, *([0] * (7 - len(params))),
        )

        def accepted():
            ack = self.telemetry.get("COMMAND_ACK")
            if ack is None or ack.command != command:
                return False
            if ack.result != MAV.MAV_RESULT_ACCEPTED:
                raise RuntimeError(f"MAVLink command {command} returned {ack.result}")
            return True

        self.wait(f"Command {command}", 5, accepted)

    def set_mode(self, mode):
        self.link.set_mode(mode)
        self.wait(f"Switch to {mode}", 6, lambda: self.mode == mode)

    def set_throttle_override(self, throttle):
        self.link.mav.rc_channels_override_send(
            self.link.target_system, self.link.target_component,
            65535, 65535, throttle, 65535, 65535, 65535, 65535, 65535,
        )

    def run(self, drop, pad, target):
        for message_id, interval in (
            (MAV.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, 100000),
            (MAV.MAVLINK_MSG_ID_ATTITUDE, 50000),
            (MAV.MAVLINK_MSG_ID_EKF_STATUS_REPORT, 500000),
            (MAV.MAVLINK_MSG_ID_SYS_STATUS, 500000),
            (MAV.MAVLINK_MSG_ID_GPS_RAW_INT, 500000),
        ):
            self.command(MAV.MAV_CMD_SET_MESSAGE_INTERVAL, message_id, interval)
        required_flags = MAV.EKF_ATTITUDE | MAV.EKF_POS_HORIZ_ABS | MAV.EKF_POS_VERT_ABS

        def ready():
            ekf = self.telemetry.get("EKF_STATUS_REPORT")
            status = self.telemetry.get("SYS_STATUS")
            gps = self.telemetry.get("GPS_RAW_INT")
            return (self.position and ekf and ekf.flags & required_flags == required_flags
                    and gps and gps.fix_type >= 3 and status
                    and status.onboard_control_sensors_health & MAV.MAV_SYS_STATUS_PREARM_CHECK)

        self.wait("Wait for GPS, EKF and pre-arm checks", 55, ready, hold=2)
        self.set_mode("GUIDED")
        self.command(MAV.MAV_CMD_COMPONENT_ARM_DISARM, 1)
        self.wait("Confirm arming", 5, lambda: self.armed)
        self.command(MAV.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, TAKEOFF_ALT)
        self.wait("Climb to 5 m", 25, lambda: self.position.relative_alt >= 4550, mode="GUIDED")
        self.expected = (drop,)
        lat, lon = gps_approach(target[0] + DROPOFF_OFFSET[0], target[1] + DROPOFF_OFFSET[1])
        print(f"GPS approach: {lat / 1e7:.7f}, {lon / 1e7:.7f}")
        self.link.mav.set_position_target_global_int_send(
            0, self.link.target_system, self.link.target_component, MAV.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
            0x0DF8, lat, lon, TAKEOFF_ALT, 0, 0, 0, 0, 0, 0, 0, 0,
        )

        def approach_complete():
            error_degrees = math.hypot(self.position.lat - lat, self.position.lon - lon)
            return error_degrees < 75 and self.speed < 0.35 and self.detection is not None

        self.wait("GPS approach and drop-tag acquisition", 45, approach_complete, hold=2, mode="GUIDED")
        # LOITER uses the pilot's throttle stick for climb rate. Center the
        # virtual stick before switching from GUIDED, then release it in RTL.
        self.center_throttle = True
        self.set_throttle_override(1500)
        self.set_mode("LOITER")
        self.command(MAV.MAV_CMD_DO_AUX_FUNCTION, 39, 2)
        self.wait("Precision Loiter over drop tag", 25, lambda: self.horizontal_error < 0.20
                  and self.speed < 0.20, hold=3, mode="LOITER")

        self.command(MAV.MAV_CMD_DO_AUX_FUNCTION, 39, 0)
        self.expected = pad
        self.set_mode("RTL")
        self.center_throttle = False
        self.set_throttle_override(0)

        def home_hover():
            return (abs(self.position.relative_alt / 1000 - RTL_HOVER_ALT) < 0.35
                    and self.speed < 0.25 and self.horizontal_error < 1.4)

        self.wait("RTL home hover and pad acquisition", 45, home_hover, hold=2, mode="RTL")
        self.set_mode("LAND")
        self.wait("Precision LAND and disarm", 50, lambda: self.mode == "LAND"
                  and not self.armed and self.position.relative_alt < 350)
        if self.moving_deck:
            self.wait("Ride the deck after disarm", 12, lambda: not self.armed, hold=6)

    def verify(self, target):
        def error(phase, east, north):
            sample = self.samples[phase][-1]
            if sample["truth_enu_m"] is None:
                raise RuntimeError(f"{phase}: missing Gazebo ground truth")
            x, y, _ = sample["truth_enu_m"]
            return math.hypot(x - east, y - north)

        approach = error("GPS approach and drop-tag acquisition", *target)
        loiter = error("Precision Loiter over drop tag", *target)
        rtl = error("RTL home hover and pad acquisition", 0, 0)
        landing = "Precision LAND and disarm"
        deck_center = (0, 0)
        if self.moving_deck:
            contact = self.samples[landing][-1]
            if contact["deck_enu_m"] is None:
                raise RuntimeError("Missing Gazebo deck position at touchdown")
            deck_center = contact["deck_enu_m"][:2]
        touchdown = error(landing, *deck_center)
        landing_tags = sorted({sample["vision"][0] for sample in self.samples[landing] if sample["vision"]})
        print(f"Gazebo errors: GPS approach={approach:.3f} m, Precision Loiter={loiter:.3f} m, "
              f"RTL hover={rtl:.3f} m, touchdown={touchdown:.3f} m")
        print(f"Pad tags tracked during LAND: {landing_tags}")
        if approach < 1 or loiter > 0.25 or rtl > 1.5 or touchdown > 0.20:
            raise RuntimeError("Gazebo position did not meet the precision flight tolerances")
        if not landing_tags:
            raise RuntimeError("No pad tag was tracked during LAND")
        if self.moving_deck:
            self.verify_deck_ride()

    def verify_deck_ride(self):
        samples = self.samples["Ride the deck after disarm"]
        if any(sample["deck_enu_m"] is None or sample["truth_enu_m"] is None for sample in samples):
            raise RuntimeError("Missing Gazebo deck or Iris position after disarm")
        east = [sample["deck_enu_m"][0] for sample in samples]
        travel = max(east) - min(east)
        if travel < 0.06:
            raise RuntimeError("The recovery deck moved less than 6 cm after disarm")
        for sample in samples:
            x, y, z = sample["truth_enu_m"]
            deck_x, deck_y, deck_z = sample["deck_enu_m"]
            if (sample["armed"] or math.hypot(x - deck_x, y - deck_y) > 0.20
                    or not 0.15 < z - deck_z < 0.24):
                raise RuntimeError("The disarmed Iris did not stay on the moving recovery deck")
        print(f"Disarmed Iris stayed on the deck while it moved {travel:.3f} m")


def main():
    run_dir = Path("/sim") / Path("/sim/latest-run.txt").read_text().strip()
    drop, pad, layouts, target = marker_layout(run_dir / "markers.csv")
    truth = deque(maxlen=1)
    moving_deck = os.environ.get("DRONE_DECK") == "moving"

    def receive_poses(message):
        poses = {}
        for pose in message.pose:
            if pose.name in ("iris", "takeoff_platform"):
                point = pose.position
                poses[pose.name] = (point.x, point.y, point.z)
        if "iris" in poses:
            truth.append(poses)

    node = Node()
    if not node.subscribe(Pose_V, TRUTH_TOPIC, receive_poses):
        raise RuntimeError(f"Could not subscribe to {TRUTH_TOPIC}")
    try:
        with closing(mavutil.mavlink_connection("tcp:127.0.0.1:5762", retries=2)) as link:
            heartbeat = link.wait_heartbeat(timeout=10)
            if heartbeat is None or heartbeat.type != MAV.MAV_TYPE_QUADROTOR:
                raise RuntimeError("No Iris SITL heartbeat")
            with closing(frames(270)) as images, (run_dir / "precision-flight.jsonl").open("w") as track:
                flight = Flight(link, images, Vision(layouts), track, truth, moving_deck)
                flight.run(drop, pad, target)
                flight.verify(target)
    finally:
        node.unsubscribe(TRUTH_TOPIC)


if __name__ == "__main__":
    main()
