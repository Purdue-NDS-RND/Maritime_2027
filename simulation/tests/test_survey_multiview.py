"""Offline integration tests. Run with the paired survey uv environment."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from survey_departure import screen
from survey_routes import continuous, trajectory
from survey_v3 import read, reconstruct

from gcs.app.course_files import load_course, save_course
from gcs.app.sessions import SessionWorkspace
from gcs.app.survey_review import enforce_survey


def test_hull_after_exit_and_settling():
    def check(tail):
        return screen([(-1, 0), *tail], (0, 0), (1, 0), [(-0.6, 0.3), (0.6, -0.3)], 0.4)

    assert check([(2, 0), (3, 3)])["clear"]
    assert not check([(0.6, 0), (3, 3)])["clear"]
    assert not check([(2, 0), (1.25, 3)])["clear"]
    assert not check([(2, 0), (-1, 2), (2, 3)])["clear"]


def test_continuous_turns():
    total, pose = trajectory([(0, 0), (3, 0), (3, 4)], 2, 1, 5)
    points = np.array([pose(t) for t in np.linspace(0, total, 551)])
    np.testing.assert_allclose(points[-1], [3, 4, 5])
    assert np.linalg.norm(np.diff(points, axis=0), axis=1).max() < 0.020001


def test_no_labels_needed_and_review_is_bound(tmp_path):
    continuous(tmp_path, {"pattern": "parallel"})
    # Only the measurement directory is visible to reconstruction.
    session = tmp_path / "session"
    isolated = tmp_path / "empty/session"
    isolated.parent.mkdir()
    session.rename(isolated)
    dest = tmp_path / "result"
    reconstruct(isolated, dest, ("free",))
    original = read(dest / "free/report.json")
    assert "/v3/free/" in original["survey_id"]
    workspace = SessionWorkspace()
    state = workspace.import_course(load_course(json.dumps(original)), 0)
    m = state["map"]
    m["buoys"][0]["centre"]["latitude"] += 1e-6
    state = workspace.edit({"revision": state["revision"], "map": m})
    edited = load_course(json.dumps(save_course(state)))["map"]
    assert original == edited["track_report"]
    with pytest.raises(ValueError, match="offline planning"):
        enforce_survey(edited, None)


def test_reset_cannot_be_used_for_a_new_bearing(tmp_path):
    continuous(tmp_path, {"pattern": "straight"})
    path = tmp_path / "session/measurements.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    cutoff = rows[4]["data"]["stamp_ns"]
    for row in rows[4:]:
        if row["kind"] == "vehicle_state":
            row["data"]["epoch_id"] = "reconnected"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    _, _, views, _ = reconstruct(tmp_path / "session", tmp_path / "test", ("free",))
    assert views and all(v.observation.stamp_ns < cutoff for v in views)
