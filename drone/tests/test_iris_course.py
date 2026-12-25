import csv
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from maritime_perception.validation import Unavailable
from perception_synthetic.iris_course import course_inputs, run


SIMULATION = Path(__file__).resolve().parents[2]/"simulation"


def test_all_iris_ground_targets_round_trip_through_pipeline(tmp_path):
    summary = run(SIMULATION, tmp_path)
    assert summary["observed_targets"] == summary["known_targets"] == 23
    assert summary["final_map"]["unique"] == summary["final_map"]["final_m"]["n"] == 23
    assert summary["final_map"]["pair_error_m"]["n"] == 253
    assert summary["accepted_observations"] == summary["injected_detections"] > 23
    assert summary["horizontal_error_m"]["max"] < 1e-6
    assert not summary["replay_errors"]
    with (tmp_path/"target-gps.csv").open() as stream:
        expected = next(csv.DictReader(stream))
    assert expected["marker_id"] == "1"
    assert float(expected["latitude_deg"]) == pytest.approx(51.566151, abs=1e-8)
    assert float(expected["longitude_deg"]) == pytest.approx(-4.0343017, abs=1e-6)
    report = json.loads((tmp_path/"result/reports.jsonl").read_text().splitlines()[0])
    point = report["tracks"][0]["position_wgs84"]
    assert point["latitude_deg"] == pytest.approx(float(expected["latitude_deg"]), abs=1e-10)
    assert point["longitude_deg"] == pytest.approx(float(expected["longitude_deg"]), abs=1e-10)
    assert report["synthetic"]
    config = json.loads((tmp_path/"session/config.json").read_text())
    assert "targets" not in config
    assert not (tmp_path/"session/detection-targets.json").exists()


def test_gazebo_timestamps_between_real_shapes_of_pose_records(tmp_path):
    _, cal, _, hashes = course_inputs(SIMULATION)
    optical_to_body = Rotation.from_quat(cal["optical_to_body_xyzw"])
    np.testing.assert_allclose(optical_to_body.apply([1., 0., 0.]), [0., -1., 0.], atol=1e-12)
    np.testing.assert_allclose(optical_to_body.apply([0., 0., 1.]), [0., 0., -1.], atol=1e-12)
    capture = dict(asset_sha256=hashes,
                   poses=[dict(sim_ns=t, position=[x, 0., 5.], quaternion_xyzw=[0., 0., 0., 1.])
                          for t, x in [(50_000_000, 0.), (100_000_000, .1), (150_000_000, .2)]],
                   frames=[dict(sim_ns=t, width=1280, height=960)
                           for t in (10_000_000, 75_000_000, 125_000_000, 175_000_000)])
    path = tmp_path/"capture.json"
    path.write_text(json.dumps(capture))
    summary = run(SIMULATION, tmp_path/"results", capture_path=path)
    assert summary["source_mode"] == "gazebo"
    assert summary["replay_reports"] == 2
    assert summary["skipped_frames"] == {"pose_not_bracketed": 2}
    assert summary["accepted_observations"] >= 2
    assert summary["horizontal_error_m"]["max"] < 1e-6
    capture["asset_sha256"] = {}
    path.write_text(json.dumps(capture))
    with pytest.raises(Unavailable, match="capture_assets_differ"):
        run(SIMULATION, tmp_path/"bad", capture_path=path)


def test_collector_uses_sim_headers_and_waits_for_final_pose(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("iris_capture", SIMULATION/"drone/record_raycast.py")
    recorder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recorder)
    monkeypatch.setattr(recorder, "ASSETS", tmp_path)
    for asset in recorder.ASSET_FILES.values():
        (tmp_path/asset).write_text("test")
    callbacks, unsubscribed = {}, []

    def message(stamp, **kwargs):
        return NS(HasField=lambda field: field == "header",
                  header=NS(HasField=lambda field: field == "stamp", stamp=NS(sec=1, nsec=stamp)), **kwargs)

    class Node:
        def subscribe(self, kind, topic, callback):
            callbacks[topic] = callback
            if topic == recorder.IMAGE_TOPIC:
                iris = NS(name="iris", id=41, position=NS(x=0., y=1., z=5.),
                          orientation=NS(x=0., y=0., z=0., w=1.))
                for stamp in (0, 10):
                    callbacks[recorder.POSE_TOPIC](message(stamp, pose=[iris]))
                callback(message(5, width=1280, height=960))
                callback(message(15, width=1280, height=960))
                callbacks[recorder.POSE_TOPIC](message(20, pose=[iris]))
            return True

        def unsubscribe(self, topic):
            unsubscribed.append(topic)

    monkeypatch.setitem(sys.modules, "gz.msgs10.image_pb2", NS(Image=object()))
    monkeypatch.setitem(sys.modules, "gz.msgs10.pose_v_pb2", NS(Pose_V=object()))
    monkeypatch.setitem(sys.modules, "gz.transport13", NS(Node=Node))
    capture = recorder.record(2, .1)
    assert [f["sim_ns"] for f in capture["frames"]] == [1_000_000_005, 1_000_000_015]
    assert capture["poses"][-1]["sim_ns"] == 1_000_000_020
    assert unsubscribed == [recorder.IMAGE_TOPIC, recorder.POSE_TOPIC]
