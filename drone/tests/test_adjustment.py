from copy import deepcopy
import numpy as np
import pytest
from maritime_perception.adjustment import adjust
from maritime_perception.geodesy import GeodeticConverter


def fixture(settings, sigmas=(0.1, 0.1), sigma=0.0):
    report = dict(
        survey_id="test", revision=3, frame=dict(origin=settings["origin"]), tracks=[]
    )
    geo = GeodeticConverter(settings["origin"])
    for i, s in enumerate(sigmas):
        pos = [0.5 + 4.4 * i, 0.0, 0.0]
        report["tracks"].append(
            dict(
                id=str(i),
                position_enu_m=pos,
                position_wgs84=geo.to_wgs84(pos),
                association_status="confirmed",
                uncertainty=dict(
                    independent_covariance_en_m2=(np.eye(2) * s**2).tolist(),
                    shared_factors={"gps": (np.eye(2) * 0.5).tolist()},
                ),
            )
        )
    pair = dict(
        ids=["0", "1"],
        distance_m=4.0,
        sigma_m=sigma,
        confirmed=True,
        reference="centres",
    )
    return report, dict(
        survey_id="test", revision=3, source="test fixture", distances=[pair]
    )


def test_exact_width_and_shared_shift(settings):
    r, s = fixture(settings)
    original = deepcopy(r)
    fit = adjust(r, s)
    assert [p["adjusted_enu_m"][0] for p in fit["points"]] == pytest.approx(
        [0.7, 4.7], abs=1e-6
    )
    assert r == original and not fit["absolute_reference"]


def test_weights_motion_and_sparse(settings):
    r, s = fixture(settings, (0.1, 0.2, 0.1))
    fit = adjust(r, s)
    x, y, z = [p["displacement_en_m"][0] for p in fit["points"]]
    assert -y > x > 0 and z == pytest.approx(0, abs=1e-6)
    s["distances"][0].update(reference="anchors", centre_motion_sigma_m=0.3)
    assert 0 < adjust(r, s)["points"][0]["displacement_en_m"][0] < x
    s.update(
        references=[
            dict(
                id="2",
                en_m=[8.8, 0.0],
                confirmed=True,
                sigma_m=0.02,
                source="independent",
            )
        ]
    )
    assert adjust(r, s)["absolute_reference"]


def test_refuse_bad_matches(settings):
    r, s = fixture(settings, (0.1, 0.1, 0.1))
    pair = s["distances"][0]
    for change in (
        dict(ids=["0", "2"]),
        dict(confirmed=False),
        dict(ids=["0", "9"]),
        dict(distance_m=50),
    ):
        result = adjust(r, dict(s, distances=[dict(pair, **change)]))
        assert not result["applied"] and result["conflicts"]
    s["distances"].append(dict(pair, distance_m=4.1))
    assert not adjust(r, s)["applied"]


def test_joint_fit_rejects_contradiction_and_keeps_sparse_translation(settings):
    report, spec = fixture(settings, (0.5, 0.5, 0.5))
    pair = spec["distances"][0]
    spec["distances"].extend(
        [dict(pair, ids=["1", "2"]), dict(pair, ids=["0", "2"], distance_m=9)]
    )
    assert adjust(report, spec)["conflicts"]
    spec["distances"].pop()
    solve = adjust(report, spec)
    assert solve["applied"]
    assert np.allclose(
        [p["adjusted_enu_m"][0] for p in solve["points"]], [0.9, 4.9, 8.9], atol=1e-6
    )
    assert [p["raw_enu_m"][0] for p in solve["points"]] == [0.5, 4.9, 9.3]
