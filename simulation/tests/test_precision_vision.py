"""Check the simulated pad, body axes, and frame freshness through real tag detection."""

from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import cv2
from cv2 import aruco
import numpy as np
import pytest

SIMULATION = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SIMULATION / "drone"), str(SIMULATION / "scripts")]
from precision_vision import marker_layout, simulator_vision
import render_course


@pytest.fixture
def vision(tmp_path, monkeypatch):
    monkeypatch.setattr(render_course, "ASSETS", tmp_path)
    rows = render_course.add_takeoff_platform(ET.Element("world"))
    layout = tmp_path / "markers.csv"
    layout.write_text(
        "id,source_name,east_m,north_m,tag_side_m,up_m\n"
        "26,launch_target,10,20,0.3,0\n"
        + "".join(",".join(map(str, row)) + "\n" for row in rows)
    )
    _, pad_ids, corners, _ = marker_layout(layout)
    assert pad_ids == (0, 1)
    return simulator_vision(corners, clock=lambda: 10.0)


def image_with_tag(tag_id, *, forward=0, right=0):
    # Place a level, north-aligned pad one meter below the camera. Render
    # from the declared physical layout and pinhole geometry independently.
    side, north = {0: (0.30, 0.1048), 1: (0.10, -0.1452)}[tag_id]
    width_px, height_px = round(369.504172 * side), round(439.838964 * side)
    x = round(640 + 369.504172 * right - width_px / 2)
    y = round(480 - 439.838964 * (forward + north) - height_px / 2)
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    generate = getattr(aruco, "generateImageMarker", None) or aruco.drawMarker
    tag = generate(dictionary, tag_id, 120)
    image = np.full((960, 1280), 255, np.uint8)
    image[y:y + height_px, x:x + width_px] = cv2.resize(
        tag, (width_px, height_px), interpolation=cv2.INTER_NEAREST,
    )
    return image


def test_pad_tags_both_resolve_to_center(vision):
    offsets = []
    for tag_id in (0, 1):
        target = vision.observe(image_with_tag(tag_id), (0, 1), stamp=tag_id, received_at=10.0)
        assert target.tag_id == tag_id
        assert target.camera_relative_frd_m == pytest.approx((0, 0, 1), abs=0.02)
        offsets.append(target.camera_relative_frd_m)
    assert offsets[0] == pytest.approx(offsets[1], abs=0.02)


@pytest.mark.parametrize(("forward", "right"), [(0.2, 0), (-0.2, 0), (0, 0.2), (0, -0.2)])
def test_target_axis_signs(vision, forward, right):
    target = vision.observe(
        image_with_tag(0, forward=forward, right=right), (0,), stamp=1, received_at=10.0,
    )
    assert target.camera_relative_frd_m == pytest.approx((forward, right, 1), abs=0.015)


def test_missed_duplicate_and_stale_frames_yield_no_measurement(vision):
    frame = image_with_tag(0)
    expected = (0, 1)
    assert vision.last_valid_age_s() is None
    assert vision.observe(frame, expected, stamp=1, received_at=9.95) is not None
    assert vision.observe(frame, expected, stamp=1, received_at=10.0) is None
    assert vision.observe(frame, expected, stamp=0, received_at=10.0) is None
    assert vision.observe(frame, expected, stamp=2, received_at=9.7) is None
    assert vision.observe(np.full_like(frame, 255), expected, stamp=3, received_at=10.0) is None
    vision.clock = lambda: 10.5
    assert vision.last_valid_age_s() == pytest.approx(0.55)
    assert vision.observe(frame, expected, stamp=4, received_at=10.5) is not None
    assert vision.last_valid_age_s() == 0


def test_frame_that_expires_during_detection_yields_no_measurement(vision):
    times = iter((10.0, 10.3))
    vision.clock = lambda: next(times)
    assert vision.observe(image_with_tag(0), (0,), stamp=1, received_at=10.0) is None
    assert vision.last_valid_age_s() is None
