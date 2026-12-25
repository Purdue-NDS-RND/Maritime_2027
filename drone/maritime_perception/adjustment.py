"""Optional, reversible ENU adjustment. No identity inference or implicit anchors."""

from copy import deepcopy
import math

import numpy as np
from scipy.linalg import block_diag
from scipy.optimize import minimize

from .geodesy import GeodeticConverter
from .validation import covariance, finite_nonnegative


def joint_prior(tracks):
    # A common GNSS translation appears once in this joint covariance.
    uncertainty = [t["uncertainty"] for t in tracks]
    matrix = block_diag(
        *(
            covariance(u["independent_covariance_en_m2"], 2, positive=True)
            for u in uncertainty
        )
    )
    factors = {}
    for i, u in enumerate(uncertainty):
        for key, value in u["shared_factors"].items():
            f = np.asarray(value)
            column = factors.setdefault(key, np.zeros((len(matrix), f.shape[1])))
            if f.shape != (2, column.shape[1]):
                raise ValueError("inconsistent shared factor")
            column[2 * i : 2 * i + 2] = f
    for column in factors.values():
        matrix += column @ column.T
    return matrix


def adjust(report, specification):
    """All distances and 1-sigma tolerances in metres. Zero sigma means exact.

    Refuse the entire fit on ambiguity, gross disagreement, or incompatible
    constraints. A failed fit still returns the unchanged points and audit.
    """
    tracks = report["tracks"]
    index = {t["id"]: i for i, t in enumerate(tracks)}
    if not index or len(index) != len(tracks):
        raise ValueError("invalid identities")
    if (
        not specification.get("source")
        or specification["survey_id"] != report["survey_id"]
        or specification["revision"] != report["revision"]
    ):
        raise ValueError("missing distance provenance or wrong survey")
    raw = np.array([t["position_enu_m"][:2] for t in tracks], dtype=float)
    prior = joint_prior(tracks)
    issues, decisions, pairs, anchors = [], [], [], []
    seen = {}
    for item in specification["distances"]:
        a, b = item["ids"]
        distance = finite_nonnegative(item["distance_m"], "distance")
        sigma = finite_nonnegative(item["sigma_m"], "distance_sigma")
        if item["reference"] == "anchors":
            sigma = math.hypot(
                sigma, finite_nonnegative(item["centre_motion_sigma_m"], "motion")
            )
        elif item["reference"] != "centres":
            raise ValueError("unknown distance reference")
        decision = dict(input=deepcopy(item), sigma_m=sigma, accepted=False)
        decisions.append(decision)
        if (
            not distance
            or a == b
            or item.get("confirmed") is not True
            or any(
                k not in index or tracks[index[k]]["association_status"] != "confirmed"
                for k in (a, b)
            )
        ):
            issues.append("unknown or unconfirmed pair")
            continue
        i, j = sorted([index[a], index[b]])
        delta = raw[i] - raw[j]
        length = np.linalg.norm(delta)
        decision["before_m"] = float(length - distance)
        if not length or (i, j) in seen:
            issues.append("duplicate constraint or coincident points")
            continue
        seen[i, j] = distance
        h = np.zeros(raw.size)
        h[2 * i : 2 * i + 2] = delta / length
        h[2 * j : 2 * j + 2] = -delta / length
        if abs(length - distance) > 5 * math.sqrt(h @ prior @ h + sigma**2):
            issues.append("distance outside five-sigma correspondence gate")
            continue
        decision["accepted"] = True
        pairs.append((i, j, distance, sigma, decision))
    for ref in specification.get("references", []):
        i = index.get(ref["id"])
        point = np.asarray(ref["en_m"], dtype=float)
        sigma = finite_nonnegative(ref["sigma_m"], "reference_sigma")
        if (
            i is None
            or tracks[i]["association_status"] != "confirmed"
            or not sigma
            or not ref.get("source")
            or ref.get("confirmed") is not True
            or point.shape != (2,)
            or not np.isfinite(point).all()
        ):
            issues.append("invalid independent reference")
            continue
        anchors.append((i, point, sigma))

    # Solve in whitened displacements; a distance has zero derivative
    # along common translation. No shared GNSS precision is gained.
    root = np.linalg.cholesky(prior)

    def coordinates(z):
        return raw + (root @ z).reshape(raw.shape)

    def loss(z):
        x = coordinates(z)
        return 0.5 * (
            z @ z
            + sum(
                ((math.dist(x[i], x[j]) - d) / s) ** 2 for i, j, d, s, _ in pairs if s
            )
            + sum((math.dist(x[i], p) / s) ** 2 for i, p, s in anchors)
        )

    exact = [(i, j, d) for i, j, d, s, _ in pairs if not s]

    def residual(z):
        x = coordinates(z)
        return [math.dist(x[i], x[j]) - d for i, j, d in exact]

    fitted = raw
    if not issues and (pairs or anchors):
        result = minimize(
            loss,
            np.zeros(raw.size),
            method="SLSQP",
            constraints=[dict(type="eq", fun=residual)] if exact else [],
            options={"ftol": 1e-11, "maxiter": 250},
        )
        candidate = coordinates(result.x)
        if (
            not result.success
            or not np.isfinite(candidate).all()
            or any(
                abs(math.dist(candidate[i], candidate[j]) - d) > max(1e-6, 4 * s)
                for i, j, d, s, _ in pairs
            )
            or any(math.dist(candidate[i], p) > 4 * s for i, p, s in anchors)
        ):
            issues.append("inconsistent fit")
        else:
            fitted = candidate
    for i, j, d, s, decision in pairs:
        decision["remaining_m"] = math.dist(fitted[i], fitted[j]) - d
    geo = GeodeticConverter(report["frame"]["origin"])
    points = []
    for i, t in enumerate(tracks):
        enu = [*fitted[i].tolist(), t["position_enu_m"][2]]
        points.append(
            dict(
                id=t["id"],
                raw_enu_m=t["position_enu_m"],
                raw_wgs84=t["position_wgs84"],
                adjusted_enu_m=enu,
                adjusted_wgs84=geo.to_wgs84(enu),
                displacement_en_m=(fitted[i] - raw[i]).tolist(),
            )
        )
    return dict(
        schema="maritime.distance_fit",
        report=deepcopy(report),
        specification=deepcopy(specification),
        points=deepcopy(points),
        matches=decisions,
        conflicts=issues,
        applied=fitted is not raw,
        absolute_reference=bool(anchors and not issues),
        posterior_coverage_validated=False,
    )
