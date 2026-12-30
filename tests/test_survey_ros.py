"""Opt-in native two-domain ROS 2 smoke. Use localhost discovery and unused domains."""

import json
import os
import time

import pytest

from shared.link.protocol import read

pytestmark = pytest.mark.skipif(os.getenv("MARITIME_TEST_ROS") != "1", reason="opt-in ROS 2 integration")


def test_drone_to_shore(tmp_path):
    from rclpy.context import Context
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.node import Node
    from sensor_msgs.msg import Image, NavSatFix, NavSatStatus
    from std_msgs.msg import String

    from drone.link.ros import Gateway
    from drone.link.survey import Survey
    from shared.link.ros import BoatPublisher, Receiver

    contexts, nodes, executors = [], [], []
    try:
        for domain in (81, 82, 82):
            context = Context()
            context.init(args=[], domain_id=domain)
            contexts.append(context)
            node = Node("survey_test_" + str(len(nodes)), context=context)
            nodes.append(node)
            executor = SingleThreadedExecutor(context=context)
            executor.add_node(node)
            executors.append(executor)
        local, lan, shore = nodes
        survey = Survey(tmp_path / "air", preview=True)
        report = read("gcs/tests/fixtures/drone-track-report-v1-synthetic.json")
        survey.command(
            {"request_id": "1", "action": "start", "survey_id": report["survey_id"], "run_id": "test"}
        )
        gateway = Gateway(survey, local, lan)
        Receiver(tmp_path / "shore", shore)
        source = local.create_publisher(String, "/drone/perception/report", 1)
        fix = local.create_publisher(NavSatFix, "/mavros/global_position/global", 1)
        base = tmp_path / "shore/.live/drone"
        start = time.monotonic()
        while time.monotonic() - start < 10:
            if source.get_subscription_count() and not survey.latest:
                source.publish(String(data=json.dumps(report)))
            fix.publish(NavSatFix(status=NavSatStatus(status=0), latitude=42.0, longitude=-88.0))
            for executor in executors:
                executor.spin_once(timeout_sec=0.01)
            if all(
                (base / name).exists() for name in ("survey/objects.json", "position.json", "heartbeat.json")
            ):
                break
        assert read(base / "survey/objects.json")["objects"][0]["id"] == report["tracks"][0]["id"]
        assert read(base / "position.json")["payload"]["latitude_deg"] == 42
        assert read(base / "heartbeat.json")["payload"]["profile"] == "competition"
        assert "/drone/perception/report" not in dict(shore.get_topic_names_and_types())
        frame = Image(encoding="bgr8", step=6, width=2, height=2, data=bytes(12))
        gateway.preview(frame)
        assert "camera/preview" not in survey.samples
        assert not (base / "camera/preview.json").exists()
        survey.command(
            {
                "action": "configure",
                "request_id": "2",
                "run_id": "test",
                "survey_id": report["survey_id"],
                "profile": "debug",
            }
        )
        boat = BoatPublisher(lan, "test", tmp_path / "water")
        assert not boat.publish("diagnostics", {"example": True})
        start = time.monotonic()
        while time.monotonic() - start < 6:
            gateway.preview(frame)
            boat.publish("heartbeat", {"example": 1})
            for executor in executors:
                executor.spin_once(timeout_sec=0.02)
            if (base / "camera/preview.json").exists() and (base.parent / "boat/heartbeat.json").exists():
                break
        assert read(base / "camera/preview.json")["payload"]["jpeg"].startswith("/9j/")
        assert read(base.parent / "boat/heartbeat.json")["payload"]["example"] == 1
        survey.command(
            {
                "action": "configure",
                "request_id": "3",
                "run_id": "test",
                "survey_id": report["survey_id"],
                "profile": "competition",
            }
        )
        assert "camera/preview" not in survey.samples
    finally:
        for executor in executors:
            executor.shutdown()
        for node in nodes:
            node.destroy_node()
        for context in contexts:
            context.try_shutdown()


def test_rosbag_lifecycle(tmp_path, monkeypatch):
    from drone.link.survey import Survey

    monkeypatch.setenv("ROS_DOMAIN_ID", "83")
    survey = Survey(tmp_path, bag=True)
    base = {"run_id": "test", "survey_id": "bag"}
    try:
        survey.command(dict(base, action="start", request_id="start"))
        start = time.monotonic()
        while not list(survey.folder.glob("bag_*/*")) and time.monotonic() - start < 8:
            time.sleep(0.1)
        assert survey.status()["bag_running"]
        survey.command(dict(base, action="cancel", request_id="cancel"))
        assert not survey.status()["bag_running"]
        assert list(survey.folder.glob("bag_*/metadata.yaml")), (survey.folder / "recorder.log").read_text()
    finally:
        survey.close()
