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
