from perception_synthetic.map_score import evaluate


def test_unseen_clutter_split_switch_and_mixed():
    ids = ["a", "b", "b", "c"]
    labels = dict(enumerate([1, 1, 2, None]))
    report = dict(
        tracks=[dict(id=k, association_status="tentative") for k in set(ids)],
        diagnostics=[
            dict(status="matched", detection_id=i, track_id=k)
            for i, k in enumerate(ids)
        ],
    )
    result = evaluate({1: [0, 0], 2: [1, 0], 3: [2, 0]}, labels, [report], [])
    assert result["missing"] == [3]
    assert result["duplicates"] == [1]
    assert result["merged"] == ["b"]
    assert result["switches"] == 1
    assert result["false_tracks"] == ["c"]
    assert result["final_m"]["p95"] is None
    assert result["final_m"]["total"] == 3


def test_subset_bias_pair_coverage_and_unchanged_identity():
    tracks = [
        dict(
            id=str(i),
            position_enu_m=[i + 0.5, 0, 0],
            association_status="confirmed",
            uncertainty=dict(
                covariance_en_m2=[[0.25, 0], [0, 0.25]],
                ellipse_en=dict(semi_major_m=1.224),
            ),
        )
        for i in (0, 1)
    ]
    report = dict(
        tracks=tracks,
        diagnostics=[
            dict(status="initiated", detection_id=i, track_id=str(i)) for i in (0, 1)
        ]
        + [dict(status="rejected", detection_id=2, reason="track_capacity")],
    )
    truth = {i: [i, 0] for i in range(3)}
    labels = {i: i for i in truth}
    observations = [dict(detection_id=i, mean_en_m=[i, 0]) for i in truth]
    raw = evaluate(truth, labels, [report], observations)
    fit = evaluate(
        truth,
        labels,
        [report],
        observations,
        {"0": [0.5, 0], "1": [1.25, 0]},
        [("0", "1")],
    )
    assert raw["projected"] == 3 and raw["rejected_detections"] == raw["refusals"] == 1
    assert raw["final_m"]["bias_en_m"] == [0.5, 0]
    assert raw["pair_error_m"]["maximum"] == 0
    assert raw["inside_raw_ellipse"] == raw["unique"] == fit["unique"] == 2
    assert fit["pair_error_m"]["maximum"] == 0.25
    assert fit["pair_error_m"]["coverage"] == 1 / 3
    assert fit["withheld_m"]["n"] == 0 and fit["withheld_m"]["total"] == 2
