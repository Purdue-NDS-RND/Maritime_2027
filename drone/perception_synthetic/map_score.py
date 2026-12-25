"""Offline, identity-aware survey scoring. Never imported by perception."""

from collections import Counter, defaultdict
from itertools import combinations
import math

import numpy as np


def distribution(values, total):
    values = list(values)
    return dict(
        n=len(values),
        total=total,
        coverage=len(values) / total if total else None,
        median=float(np.median(values)) if values else None,
        p95=float(np.quantile(values, 0.95)) if values else None,
        maximum=max(values, default=None),
    )


def positions(errors, total):
    result = distribution((math.hypot(*v) for v in errors), total)
    result["bias_en_m"] = np.mean(errors, axis=0).tolist() if errors else None
    return result


def evaluate(truth, labels, reports, observations, adjusted=None, fitted=()):
    """truth includes unseen objects. labels maps unique detection IDs to ID or None (clutter).

    Score only surviving tracks. Count switches over all accepted associations,
    including retired tracks. Keep any clutter contamination out of the clean subset.
    adjusted maps track ID to EN; ellipse checks retain the raw uncertainty.
    """
    hits, previous, reasons = defaultdict(set), {}, Counter()
    switches = 0
    final = []
    for report in reports:
        final = report["tracks"]
        for d in report["diagnostics"]:
            if d["status"] in ("initiated", "matched"):
                target, track = labels[d["detection_id"]], d["track_id"]
                hits[track].add(target)
                if target is not None:
                    switches += previous.get(target, track) != track
                    previous[target] = track
            elif d.get("kind") != "survey":
                reasons[d.get("reason", d["status"])] += 1

    projected, seen = [], set()
    for row in observations:
        key = labels[row["detection_id"]]
        if key is not None:
            projected.append(np.subtract(row["mean_en_m"], truth[key]))
            seen.add(key)
    counts = Counter(k for t in final for k in hits[t["id"]] if k is not None)
    points, errors, axes = {}, [], []
    inside = 0
    for t in final:
        key = t["id"]
        if len(hits[key]) != 1 or t["association_status"] != "confirmed":
            continue
        (target,) = hits[key]
        if target is None or counts[target] != 1:
            continue
        point = adjusted[key] if adjusted is not None else t["position_enu_m"][:2]
        points[target] = (key, point)
        residual = np.subtract(point, truth[target])
        errors.append(residual)
        u = t["uncertainty"]
        inside += int(
            residual @ np.linalg.solve(u["covariance_en_m2"], residual) <= 5.991465
        )
        axes.append(u["ellipse_en"]["semi_major_m"])
    distances, withheld = [], []
    fitted = {frozenset(pair) for pair in fitted}
    for a, b in combinations(points, 2):
        i, x = points[a]
        j, y = points[b]
        error = abs(math.dist(x, y) - math.dist(truth[a], truth[b]))
        distances.append(error)
        if frozenset((i, j)) not in fitted:
            withheld.append(error)
    n = len(truth)
    total = math.comb(n, 2)
    return dict(
        targets=n,
        projected_targets=len(seen),
        projected=len(observations),
        projected_m=positions(projected, len(labels)),
        tracks=len(final),
        unique=len(points),
        missing=sorted(set(truth) - counts.keys()),
        not_unique=sorted(set(truth) - points.keys()),
        duplicates=sorted(k for k, v in counts.items() if v > 1),
        merged=[t["id"] for t in final if len(hits[t["id"]] - {None}) > 1],
        false_tracks=[t["id"] for t in final if not hits[t["id"]] - {None}],
        switches=switches,
        refusals=reasons["track_capacity"],
        diagnostics=dict(reasons),
        rejected_detections=len(labels)
        - sum(
            d["status"] in ("matched", "initiated")
            for r in reports
            for d in r["diagnostics"]
        ),
        final_m=positions(errors, n),
        inside_raw_ellipse=inside,
        major_m=distribution(axes, n),
        pair_error_m=distribution(distances, total),
        withheld_m=distribution(withheld, total - len(fitted)),
    )
