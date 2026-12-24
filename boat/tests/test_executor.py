"""Protocol failure and lifecycle tests using actual pymavlink message definitions."""

from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace
import unittest

from pymavlink import mavutil

from boat_app.executor import Executor, MissionError
from boat_app.mission import Mission, Point


class Message(SimpleNamespace):
    def get_type(self):
        return self.kind

    def get_srcSystem(self):
        return getattr(self, "source_system", 1)

    def get_srcComponent(self):
        return getattr(self, "source_component", 1)


class Link:
    source_system, source_component = 245, 191

    def __init__(self):
        self.messages, self.stored, self.commands = [], [], []
        self.mav = self
        self.count = 0
        self.reject = False
        self.corrupt = False
        self.repeat_request = False
        self.time = 100.0
        self.armed, self.mode, self.done_behavior = False, 4, 1
        self.reject_speed = False

    def mode_mapping(self):
        return {"MANUAL": 0, "AUTO": 10, "HOLD": 4, "LOITER": 5, "RTL": 11}

    def put(self, kind, **values):
        self.messages.append(Message(kind=kind, **values))

    def recv_match(self, **kwargs):
        self.time += 0.01
        return self.messages.pop(0) if self.messages else None

    def heartbeat_send(self, *args):
        pass

    def command_long_send(self, system, component, command, confirmation, *params):
        self.commands.append((command, params))
        self.put("COMMAND_ACK", command=command,
                 result=4 if self.reject_speed and command == mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED else 0)
        if command == mavutil.mavlink.MAV_CMD_REQUEST_MESSAGE:
            self.put("HOME_POSITION", latitude=515661510, longitude=-40343450, altitude=0)
        elif command == mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM:
            self.armed = bool(params[0])
            self.put("HEARTBEAT", custom_mode=self.mode, base_mode=128 if self.armed else 0,
                     autopilot=3, type=11)

    def param_request_read_send(self, system, component, name, index):
        self.put("PARAM_VALUE", param_id=name.decode(), param_value=self.done_behavior)

    def mission_set_current_send(self, system, component, seq):
        self.put("MISSION_CURRENT", seq=1)

    def mission_count_send(self, system, component, count):
        self.count, self.stored = count, [None] * count
        self.put("MISSION_REQUEST_INT", seq=0)

    def mission_item_int_send(self, system, component, seq, frame, command,
                              current, autocontinue, p1, p2, p3, p4, x, y, z):
        self.stored[seq] = dict(seq=seq, frame=frame, command=command,
                                param1=p1, param2=p2, param3=p3, param4=p4, x=x, y=y, z=z)
        if self.repeat_request:
            self.repeat_request = False
            self.put("MISSION_REQUEST_INT", seq=seq)
        elif seq + 1 < self.count:
            self.put("MISSION_REQUEST_INT", seq=seq + 1)
        else:
            self.put("MISSION_ACK", type=1 if self.reject else 0)

    def mission_request_list_send(self, *args):
        self.put("MISSION_COUNT", count=self.count)

    def mission_request_int_send(self, system, component, seq):
        item = dict(self.stored[seq])
        if item["frame"] == 6:
            item["frame"] = 3
        if self.corrupt and seq == 1:
            item["x"] += 100
        self.put("MISSION_ITEM_INT", **item)

    def mission_ack_send(self, *args):
        pass

    def set_mode_send(self, system, flags, mode):
        self.mode = mode
        self.commands.append(("mode", mode))
        self.put("HEARTBEAT", custom_mode=mode, base_mode=128 if self.armed else 0,
                 autopilot=3, type=11)


class ExecutorTests(unittest.TestCase):
    def setUp(self):
        self.link = Link()
        self.events = []
        self.executor = Executor(self.link, self.events.append, lambda: self.link.time)
        self.link.put("HEARTBEAT", custom_mode=4, base_mode=0, autopilot=3, type=11)
        self.executor.receive()
        self.link.put("GPS_RAW_INT", fix_type=3)
        self.position(500)
        self.executor.drain()
        self.mission = Mission.load(Path(__file__).resolve().parents[1] / "examples/mission.json")

    def position(self, stamp, point=Point(51.566151, -4.034345), vx=0):
        self.link.put("GLOBAL_POSITION_INT", time_boot_ms=stamp, lat=round(point.latitude * 1e7),
                      lon=round(point.longitude * 1e7), vx=vx, vy=0, hdg=0)

    def heartbeat(self, **fields):
        values = dict(custom_mode=self.link.mode, base_mode=128 if self.link.armed else 0,
                      autopilot=3, type=11)
        self.link.put("HEARTBEAT", **(values | fields))

    def finish_sample(self, stamp, vx=0):
        self.link.time += 1
        self.heartbeat()
        self.link.put("GPS_RAW_INT", fix_type=3)
        self.position(stamp, self.mission.waypoints[-1], vx)
        self.executor.tick()

    def test_vehicle_discovery_filters_and_heartbeat_freshness(self):
        for vehicle_type in (mavutil.mavlink.MAV_TYPE_GROUND_ROVER,
                             mavutil.mavlink.MAV_TYPE_SURFACE_BOAT):
            with self.subTest(vehicle_type=vehicle_type):
                self.setUp()
                self.executor.system = None
                self.link.put("GLOBAL_POSITION_INT")
                self.assertFalse(self.executor.receive())
                self.link.put("HEARTBEAT", autopilot=3, type=2)
                self.assertFalse(self.executor.receive())
                self.assertIsNone(self.executor.system)
                self.assertIn('Unsupported heartbeat', self.executor.detail)
                self.assertIn('MAV_TYPE_QUADROTOR', self.executor.detail)
                # Other onboard components must not hide the firmware diagnostic.
                self.link.put('HEARTBEAT', autopilot=8, type=27, source_component=0)
                self.assertFalse(self.executor.receive())
                self.assertIn('MAV_TYPE_QUADROTOR', self.executor.detail)
                self.link.put("HEARTBEAT", autopilot=3, type=vehicle_type,
                              custom_mode=4, base_mode=0)
                self.executor.receive()
                accepted = self.executor.last_heartbeat
                for fields in ({"type": 2}, {"autopilot": 0},
                               {"source_system": 2}, {"source_component": 2}):
                    values = dict(autopilot=3, type=vehicle_type, custom_mode=10, base_mode=128)
                    values.update(fields)
                    self.link.put("HEARTBEAT", **values)
                    self.assertFalse(self.executor.receive())
                self.assertEqual(self.executor.last_heartbeat, accepted)
                self.assertEqual(self.executor.mode, 4)
                self.link.time += 4
                with self.assertRaisesRegex(MissionError, "heartbeat is stale"):
                    self.executor.fresh()

    def test_upload_acceptance_and_duplicate_request(self):
        self.link.repeat_request = True
        self.executor.upload(self.mission)
        self.assertEqual(self.executor.state, "uploaded")
        self.assertEqual(len(self.link.stored), 2)
        self.assertEqual(self.link.stored[1]["x"], 515662590)
        self.assertFalse(any(command == "mode" for command, _ in self.link.commands))

    def test_rejected_or_altered_upload_cannot_start(self):
        for setting in ("reject", "corrupt"):
            with self.subTest(setting=setting):
                self.setUp()
                setattr(self.link, setting, True)
                with self.assertRaises(MissionError):
                    self.executor.upload(self.mission)
                self.assertEqual(self.executor.state, "failed")
                with self.assertRaises(MissionError):
                    self.executor.start()

    def test_armed_vehicle_cannot_upload(self):
        self.executor.armed = True
        with self.assertRaises(MissionError):
            self.executor.upload(self.mission)
        self.assertFalse(self.link.stored)

    def loiter(self):
        self.link.armed = True
        self.link.mode = 5
        self.link.put("HEARTBEAT", custom_mode=5, base_mode=128, autopilot=3, type=11)
        self.executor.drain()

    def test_armed_loiter_upload_and_start_never_disarm_or_rearm(self):
        self.loiter()
        self.executor.upload(self.mission)
        self.assertEqual(self.executor.state, "uploaded")
        self.assertEqual(self.executor.mode, 5)
        self.assertTrue(self.executor.armed)
        self.assertFalse(any(command == "mode" for command, _ in self.link.commands))
        self.executor.start()
        self.assertEqual(self.executor.state, "executing")
        self.assertTrue(self.executor.armed)
        self.assertFalse(any(command == mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM
                             for command, _ in self.link.commands))
        self.assertNotIn(("mode", 4), self.link.commands)
        self.assertEqual(self.link.commands[1], ("mode", 10))
        self.assertEqual(self.link.commands[2][0], mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED)

    def test_auto_upload_is_rejected_even_when_disarmed(self):
        for armed in (False, True):
            self.executor.mode, self.executor.armed = 10, armed
            with self.assertRaises(MissionError):
                self.executor.upload(self.mission)
        self.assertFalse(self.link.stored)

    def test_takeover_during_armed_upload_fails_without_overriding_manual(self):
        self.loiter()
        original = self.link.mission_count_send
        def takeover(*args):
            original(*args)
            self.link.put("HEARTBEAT", custom_mode=0, base_mode=128, autopilot=3, type=11)
        self.link.mission_count_send = takeover
        with self.assertRaisesRegex(MissionError, "upload requires"):
            self.executor.upload(self.mission)
        self.assertEqual(self.executor.state, "failed")
        self.assertEqual(self.executor.mode, 0)
        self.assertFalse(any(command == "mode" for command, _ in self.link.commands))

    def test_armed_start_speed_failure_stops_in_hold_without_disarming(self):
        self.loiter()
        self.executor.upload(self.mission)
        self.link.reject_speed = True
        with self.assertRaises(MissionError):
            self.executor.start()
        self.assertEqual(self.executor.state, "failed")
        self.assertEqual(self.executor.mode, 4)
        self.assertTrue(self.executor.armed)

    def test_mode_change_confirms_heartbeat_and_consumes_upload(self):
        self.executor.upload(self.mission)
        self.executor.change_mode("LOITER")
        self.assertEqual(self.executor.mode, 5)
        self.assertEqual(self.executor.state, "stopped")
        with self.assertRaises(MissionError):
            self.executor.start()
        commands = list(self.link.commands)
        self.executor.change_mode("LOITER")
        self.assertEqual(self.link.commands, commands)
        for name in ("AUTO", "BAD", "INITIALISING"):
            with self.assertRaises(MissionError):
                self.executor.change_mode(name)

    def test_reselecting_loiter_preserves_uploaded_start_authority(self):
        self.loiter()
        self.executor.upload(self.mission)
        self.executor.change_mode("LOITER")
        self.assertEqual(self.executor.state, "uploaded")
        self.executor.start()
        self.assertEqual(self.executor.state, "executing")

    def test_unconfirmed_mode_is_never_reported_successful(self):
        self.link.set_mode_send = lambda *args: None
        with self.assertRaisesRegex(MissionError, "timed out"):
            self.executor.change_mode("LOITER")
        self.assertEqual(self.executor.state, "interrupted")
        self.assertEqual(self.executor.mode, 4)

    def test_corrupt_armed_readback_keeps_loiter_and_blocks_start(self):
        self.loiter()
        self.link.corrupt = True
        with self.assertRaises(MissionError):
            self.executor.upload(self.mission)
        self.assertEqual(self.executor.mode, 5)
        self.assertTrue(self.executor.armed)
        with self.assertRaises(MissionError):
            self.executor.start()

    def running(self):
        self.executor.mission = self.mission
        self.executor.items = [None] * 3
        self.executor.state = "executing"
        self.executor.mode, self.executor.armed = 10, True
        self.executor.started = self.link.time
        self.link.armed = True

    def test_explicit_start_confirms_arm_and_auto(self):
        self.executor.upload(self.mission)
        self.executor.start()
        self.assertEqual(self.executor.state, "executing")
        self.assertTrue(self.executor.armed)
        self.assertEqual(self.executor.mode, 10)
        commands = [command for command, _ in self.link.commands]
        self.assertLess(commands.index(mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED),
                        commands.index(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM))
        with self.assertRaises(MissionError):
            self.executor.start()

    def test_rejects_manual_firmware_end_behavior_before_arming(self):
        self.executor.upload(self.mission)
        self.link.done_behavior = 3
        with self.assertRaises(MissionError):
            self.executor.start()
        self.assertFalse(self.executor.armed)
        self.assertEqual(self.executor.state, "failed")

    def test_cancellation_during_speed_ack_prevents_arming(self):
        self.executor.upload(self.mission)
        def cancelled():
            if any(command == mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED for command, _ in self.link.commands):
                raise MissionError("operation cancelled by STOP")
        self.executor.cancel_check = cancelled
        with self.assertRaisesRegex(MissionError, "cancelled"):
            self.executor.start()
        self.assertFalse(any(command == mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM
                             for command, _ in self.link.commands))
        self.assertEqual(self.executor.state, "failed")

    def test_speed_rejection_prevents_arming(self):
        self.executor.upload(self.mission)
        self.link.reject_speed = True
        with self.assertRaises(MissionError):
            self.executor.start()
        self.assertFalse(self.executor.armed)
        self.assertFalse(any(command == mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM
                             for command, _ in self.link.commands))
        self.assertEqual(self.executor.mode, 4)

    def test_multiple_waypoints_preserve_order_and_final_sequence(self):
        points = (Point(51.56620, -4.03434), Point(51.56625, -4.03436),
                  Point(51.56630, -4.03434))
        self.executor.upload(replace(self.mission, waypoints=points))
        self.assertEqual(self.executor.final_nav_seq, 3)
        self.assertEqual([item['x'] for item in self.link.stored[1:]],
                         [round(point.latitude * 1e7) for point in points])

    def test_manual_takeover_does_not_send_hold_or_resume(self):
        self.running()
        self.link.put("HEARTBEAT", custom_mode=0, base_mode=128, autopilot=3, type=11)
        self.executor.tick()
        self.assertEqual(self.executor.state, "interrupted")
        self.assertFalse(self.link.commands)
        with self.assertRaises(MissionError):
            self.executor.start()

    def test_finish_requires_reached_position_speed_and_settle(self):
        self.running()
        self.link.mode = 10
        self.finish_sample(1000)
        self.assertEqual(self.executor.state, "executing")
        self.link.put("MISSION_ITEM_REACHED", seq=1)
        self.executor.tick()
        self.assertEqual(self.executor.state, "stopping")
        self.assertIsNone(self.executor.settled_since)
        self.finish_sample(2000, vx=100)
        self.assertIsNone(self.executor.settled_since)
        for stamp in range(3000, 9000, 1000):
            self.finish_sample(stamp)
        self.assertEqual(self.executor.state, "complete")
        self.assertEqual(self.executor.mode, 5)
        self.assertTrue(self.executor.armed)

    def test_readback_takeover_or_arming_change_interrupts_start(self):
        for armed, mode, changed_armed in ((False, 0, False), (False, 4, True),
                                           (True, 0, True), (True, 5, False),
                                           (False, 10, False)):
            with self.subTest(armed=armed, mode=mode, changed_armed=changed_armed):
                self.setUp()
                if armed:
                    self.loiter()
                self.executor.upload(self.mission)
                original = self.link.mission_request_int_send

                def readback(*args):
                    if args[-1] == 1:
                        self.link.mode, self.link.armed = mode, changed_armed
                        self.heartbeat()
                    original(*args)

                self.link.mission_request_int_send = readback
                before = list(self.link.commands)
                with self.assertRaisesRegex(MissionError, "mode/arming changed"):
                    self.executor.start()
                self.assertEqual(self.executor.state, "interrupted")
                self.assertEqual(self.link.commands, before)
                self.assertEqual((self.link.mode, self.link.armed), (mode, changed_armed))
                with self.assertRaisesRegex(MissionError, "freshly uploaded"):
                    self.executor.start()

    def test_approved_start_drift_inside_first_leg_limit_cancels_start(self):
        for stage, armed in (("readback", False), ("readback", True),
                             ("cursor", False), ("cursor", True), ("speed", False)):
            with self.subTest(stage=stage, armed=armed):
                self.setUp()
                if armed:
                    self.loiter()
                self.executor.upload(replace(self.mission, approved_start=self.executor.position))
                target, method = {
                    "readback": (self.executor, "verify_download"),
                    "cursor": (self.link, "mission_set_current_send"),
                    "speed": (self.link, "command_long_send"),
                }[stage]
                original = getattr(target, method)

                def drift(*args):
                    original(*args)
                    self.position(1000, Point(51.566169, -4.034345))
                    self.position(1100)

                setattr(target, method, drift)
                with self.assertRaisesRegex(MissionError, "1 m from approved start"):
                    self.executor.start()
                self.assertEqual(self.executor.state, "failed")
                self.assertEqual(("mode", 10) in self.link.commands, stage == "speed")
                self.assertFalse(any(cmd == 400 for cmd, _ in self.link.commands))
                self.assertEqual((self.link.mode, self.link.armed), (5 if armed else 4, armed))
                with self.assertRaisesRegex(MissionError, "freshly uploaded"):
                    self.executor.start()

    def test_approved_start_allows_small_drift(self):
        self.executor.upload(replace(self.mission, approved_start=self.executor.position))
        self.position(1000, Point(51.566159, -4.034345))
        self.executor.start()
        self.assertEqual(self.executor.state, "executing")

    def test_start_distance_rechecked_during_readback_and_before_auto(self):
        for armed in (False, True):
            for stage in ("readback", "mission_current"):
                with self.subTest(armed=armed, stage=stage):
                    self.setUp()
                    if armed:
                        self.loiter()
                    self.executor.upload(self.mission)
                    if stage == "readback":
                        original = self.executor.verify_download
                    else:
                        original = self.link.mission_set_current_send

                    def drift(*args):
                        original(*args)
                        self.position(1000, Point(51.568151, -4.034345))
                        if stage == "readback":
                            self.position(1100)

                    if stage == "readback":
                        self.executor.verify_download = drift
                    else:
                        self.link.mission_set_current_send = drift
                    with self.assertRaisesRegex(MissionError, "max_start_distance_m"):
                        self.executor.start()
                    self.assertEqual(self.executor.state, "failed")
                    self.assertNotIn(("mode", 10), self.link.commands)
                    self.assertFalse(any(cmd in (178, 400) for cmd, _ in self.link.commands))
                    self.assertEqual((self.link.mode, self.link.armed), (5 if armed else 4, armed))

    def test_speed_ack_queue_is_checked_before_arm_or_failure_cleanup(self):
        for change, reject_speed in (("distance", False), ("manual", False), ("manual", True)):
            with self.subTest(change=change, reject_speed=reject_speed):
                self.setUp()
                self.executor.upload(self.mission)
                self.link.reject_speed = reject_speed
                original = self.link.command_long_send

                def change_during_speed(*args):
                    original(*args)
                    if args[2] == mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED:
                        if change == "distance":
                            self.position(1000, Point(51.568151, -4.034345))
                        else:
                            self.link.mode = 0
                            self.heartbeat()

                self.link.command_long_send = change_during_speed
                with self.assertRaisesRegex(MissionError, "max_start_distance_m" if change == "distance"
                                            else "mode/arming changed"):
                    self.executor.start()
                self.assertIn(("mode", 10), self.link.commands)
                self.assertEqual((self.link.mode, self.link.armed), (4 if change == "distance" else 0, False))
                self.assertFalse(any(cmd == 400 for cmd, _ in self.link.commands))
                if change == "manual":
                    self.assertEqual(self.link.commands.count(("mode", 4)), 1)

    def test_disarmed_loiter_start_confirms_hold_before_auto_and_arming(self):
        self.link.mode = 5
        self.heartbeat()
        self.executor.upload(self.mission)
        self.executor.start()
        commands = [("mode", detail) if cmd == "mode" else cmd for cmd, detail in self.link.commands]
        self.assertEqual(commands[1:], [("mode", 4), ("mode", 10), 178, 400])
        self.assertEqual((self.executor.state, self.link.mode, self.link.armed), ("executing", 10, True))

    def test_duplicate_and_backward_position_cannot_refresh_or_settle(self):
        self.executor.upload(self.mission)
        self.executor.start()
        self.executor.final_reached = True
        self.executor.tick()
        self.finish_sample(2000)
        accepted = self.executor.last_position
        for stamp in (2000, 1500, 2000, 1500, 2000, 1500):
            self.finish_sample(stamp, vx=100)
        self.assertEqual(self.executor.last_position, accepted)
        self.assertEqual(self.executor.speed, 0)
        self.assertEqual(self.executor.state, "failed")
        self.assertIn("position/velocity is stale", self.executor.detail)
        self.assertNotIn(("mode", 5), self.link.commands)
        with self.assertRaisesRegex(MissionError, "position/velocity is stale"):
            self.executor.disarm()
        self.assertTrue(self.link.armed)

    def test_finish_ignores_burst_duration_and_restarts_after_sample_gap(self):
        self.executor.upload(self.mission)
        self.executor.start()
        self.executor.final_reached = True
        self.executor.tick()
        for stamp in range(1000, 8000, 1000):
            self.position(stamp, self.mission.waypoints[-1])
        self.executor.tick()
        self.assertEqual(self.executor.state, "stopping")
        # Advancing packets resume within the receive-age limit but with a gap in boot time.
        self.finish_sample(11000)
        for stamp in range(12000, 16000, 1000):
            self.finish_sample(stamp)
        self.assertEqual(self.executor.state, "stopping")
        self.finish_sample(16000)
        self.assertEqual(self.executor.state, "complete")

    def test_finish_requires_all_samples_in_a_drain_to_be_settled(self):
        self.executor.upload(self.mission)
        self.executor.start()
        self.executor.final_reached = True
        self.executor.tick()
        for stamp in range(1000, 5000, 1000):
            self.finish_sample(stamp)
        self.position(4500, self.mission.waypoints[-1], vx=100)
        self.finish_sample(5000)
        self.finish_sample(6000)
        self.assertEqual(self.executor.state, "stopping")

    def test_finish_accepts_advancing_samples_across_wrap_including_zero(self):
        self.setUp()
        # Establish the initial clock epoch near wrap.
        self.executor = Executor(self.link, self.events.append, lambda: self.link.time)
        self.heartbeat()
        self.link.put("GPS_RAW_INT", fix_type=3)
        self.position(2**32 - 3000)
        self.executor.upload(self.mission)
        self.executor.start()
        self.executor.final_reached = True
        self.executor.tick()
        for stamp in range(-2000, 4000, 1000):
            self.finish_sample(stamp % 2**32)
        self.assertEqual(self.executor.state, "complete")
        self.assertEqual((self.link.mode, self.link.armed), (5, True))

    def test_reboot_and_disarmed_reconnect_require_fresh_telemetry_and_upload(self):
        for reboot_heartbeat in (True, False):
            with self.subTest(reboot_heartbeat=reboot_heartbeat):
                self.setUp()
                self.position(60000)
                self.executor.upload(self.mission)
                if reboot_heartbeat:
                    self.heartbeat(system_status=mavutil.mavlink.MAV_STATE_BOOT)
                    self.position(5)
                    self.executor.drain()
                    self.assertIsNone(self.executor.position)
                else:
                    self.link.time += 4
                    self.position(20)
                    self.executor.drain()
                    self.assertEqual(self.executor.position_boot_ms, 60000)
                self.heartbeat(system_status=mavutil.mavlink.MAV_STATE_STANDBY)
                self.position(100)
                self.position(100)
                self.position(90)
                self.executor.drain()
                self.assertEqual(self.executor.state, "interrupted")
                self.assertIsNone(self.executor.mission)
                self.assertIsNone(self.executor.position)
                with self.assertRaisesRegex(MissionError, "freshly uploaded"):
                    self.executor.start()
                self.position(200)
                self.executor.drain()
                with self.assertRaisesRegex(MissionError, "fresh 3D GPS"):
                    self.executor.upload(self.mission)
                self.link.put("GPS_RAW_INT", fix_type=3)
                self.executor.upload(self.mission)
                self.executor.start()
                self.assertEqual(self.executor.state, "executing")

    def test_reboot_during_finish_clears_settling_without_requesting_loiter(self):
        self.executor.upload(self.mission)
        self.executor.start()
        self.executor.final_reached = True
        self.executor.tick()
        self.finish_sample(1000)
        self.assertIsNotNone(self.executor.settled_since)
        self.link.armed = False
        self.heartbeat(system_status=mavutil.mavlink.MAV_STATE_BOOT)
        self.executor.tick()
        self.assertEqual(self.executor.state, "interrupted")
        self.assertIsNone(self.executor.settled_since)
        self.assertIsNone(self.executor.position)
        self.assertIsNone(self.executor.mission)
        self.assertNotIn(("mode", 5), self.link.commands)

    def test_stale_telemetry_fails_without_claiming_stop(self):
        self.running()
        self.link.time += 6
        self.executor.tick()
        self.assertEqual(self.executor.state, "failed")
        self.assertFalse(self.link.commands)

    def test_other_vehicle_cannot_change_progress(self):
        self.link.put("MISSION_ITEM_REACHED", seq=2, source_system=2)
        self.executor.receive()
        self.assertIsNone(self.executor.reached)

    def test_ignored_packets_do_not_stall_receive_queue(self):
        self.link.put("MISSION_ITEM_REACHED", seq=99, source_system=2)
        self.link.put("MISSION_CURRENT", seq=2)
        self.executor.drain()
        self.assertEqual(self.executor.current, 2)
        self.assertIsNone(self.executor.reached)


if __name__ == "__main__":
    unittest.main()
