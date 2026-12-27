from dataclasses import replace

import numpy as np
import pytest

from maritime_perception.contracts import Observation
from maritime_perception.multiview import Bearing, Survey, fit, geometry
from maritime_perception.validation import Unavailable


def view(x, stamp, target=(0.0, 0.0, 0.0), shift=(0.0, 0.0, 0.0), common=0.25):
    camera = np.array([x, 0.0, 5.0])
    direction = target - camera
    direction /= np.linalg.norm(direction)
    camera += shift
    hit = camera - camera[2] * direction / direction[2]
    observation = Observation(
        str(stamp),
        "buoy",
        stamp,
        hit[:2],
        np.eye(2) * 0.001,
        {"navigation:common": np.eye(2) * common},
        str(stamp),
        "cam",
    )
    return Bearing(
        observation,
        camera,
        direction,
        np.zeros(2),
        np.eye(2),
        None,
        "water_centre",
        0.0,
    )


def bundle(**kwargs):
    return [view(x, i, **kwargs) for i, x in enumerate(range(-3, 4))]


def test_common_translation_and_height_prior():
    views = bundle(shift=(0.5, 0, 0.2))
    for mode in ("ls", "free"):
        result = fit(views, mode)
        np.testing.assert_allclose(result.point, [0.5, 0, 0.2], atol=1e-9)
        assert result.covariance[0, 0] >= 0.25**2
        assert result.details["above_plane"]
    assert 0 < fit(views, "hybrid").point[2] < 0.2
    assert fit(views * 3).covariance[0, 0] >= 0.25**2


def test_outlier_and_angular_bias():
    views = bundle()
    views[2] = view(-1, 2, (0, 1, 0))
    robust = fit(views)
    assert abs(robust.point[1]) < 0.01 < fit(views, "ls").point[1]
    assert robust.details["downweighted"] == ["2"]
    tilted = [
        replace(
            v,
            direction=np.array([v.direction[0], 0.02, v.direction[2]])
            / np.sqrt(1.0004),
        )
        for v in bundle()
    ]
    assert fit(tilted).point[1] > 0.09


def test_gates():
    views = bundle()
    for bad, reason in [
        (views[:2], "few_views"),
        (views[:1] * 4, "weak_geometry"),
        ([replace(v, direction=views[0].direction) for v in views], "weak_geometry"),
        ([replace(v, direction=-v.direction) for v in views], "behind_camera"),
        ([replace(v, direction=v.direction * 2) for v in views], "invalid_bearing"),
    ]:
        with pytest.raises(Unavailable, match=reason):
            fit(bad)
    # Large baseline and angle separately, but no pair with both.
    a = view(0, 0)
    b = view(0.1, 1, target=(0.7, 0, 0))
    c = view(2, 2, target=(2.3, 0, 0))
    assert geometry([a, b, c])["pairs"] == 0


def test_revisit_capacity_and_exclusive_assignment():
    mapper = Survey("free", 1)
    mapper.step(1, [view(-1, 1)])
    assert mapper.step(2, [view(-1, 2)])[0]["reason"] == "redundant_view"
    assert mapper.step(3, [view(0, 3, (4, 0, 0))])[0]["reason"] == "track_capacity"
    mapper.step(4, [view(0, 4)])
    mapper.step(20_000_000_000, [view(2, 20_000_000_000)])
    tracks, info = mapper.finish()
    assert len(tracks) == 1 and len(info[tracks[0].track_id]["views"]) == 3
    with pytest.raises(Unavailable):
        mapper.step(4, [])


def test_close_pair_conflict_and_fallback():
    mapper = Survey("fallback")
    mapper.step(1, [view(0, 1, (-0.05, 0, 0)), view(0, 1, (0.05, 0, 0))])
    assert mapper.step(2, [view(0, 2)])[0]["status"] == "ambiguous"
    tracks, details = mapper.finish()
    assert len(tracks) == 2 and all(t.ambiguous for t in tracks)
    assert all(x["fallback"] == "plane" for x in details.values())


def test_history_bound():
    mapper = Survey("free")
    for i, x in enumerate(np.linspace(-5, 5, 41)):
        mapper.step(i, [view(x, i)])
    assert len(mapper.landmarks[0].views) == 16
    assert geometry(mapper.landmarks[0].views)["baseline_m"] > 8
