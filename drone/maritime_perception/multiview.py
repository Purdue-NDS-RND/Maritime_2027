"""Experimental static landmark estimators. No scene or identity inputs."""

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

from .contracts import Observation, PoseEstimate
from .tracking import Track
from .validation import Unavailable, difference_factors, factors_covariance


@dataclass(frozen=True)
class Bearing:
    observation: Observation
    centre: np.ndarray
    direction: np.ndarray
    pixel: np.ndarray
    pixel_cov: np.ndarray
    pose: PoseEstimate
    reference: str
    water: float

    def record(self):
        o, p = self.observation, self.pose
        return {
            "detection_id": o.detection_id,
            "frame_id": o.frame_id,
            "stamp_ns": o.stamp_ns,
            "calibration": o.calibration_id,
            "class_id": o.class_id,
            "reference": self.reference,
            "pixel": self.pixel.tolist(),
            "pixel_cov": self.pixel_cov.tolist(),
            "position": p.position.tolist(),
            "attitude_xyzw": p.attitude.as_quat().tolist(),
            "position_reference": p.position_reference,
            "samples": p.sample_stamps,
            "centre": self.centre.tolist(),
            "direction": self.direction.tolist(),
            "water": self.water,
            "mean_en_m": o.mean.tolist(),
            "independent": o.independent_cov.tolist(),
            "factors": {k: v.tolist() for k, v in o.factors.items()},
        }


def geometry(views):
    c = np.array([v.centre for v in views])
    d = np.array([v.direction for v in views])
    if not len(c):
        return {"baseline_m": 0, "angle_deg": 0, "pairs": 0}
    if not np.isfinite(c).all() or not np.allclose(np.linalg.norm(d, axis=1), 1):
        raise Unavailable("invalid_bearing")
    separation = np.linalg.norm(c[:, None] - c, axis=2)
    angles = np.degrees(np.arccos(np.clip(d @ d.T, -1, 1)))
    return {
        "baseline_m": float(separation.max()),
        "angle_deg": float(angles.max()),
        "pairs": int(np.triu((separation >= 1) & (angles >= 5), 1).sum()),
    }


@dataclass
class Solution:
    point: np.ndarray
    independent: np.ndarray
    factors: dict
    details: dict

    @property
    def covariance(self):
        return self.independent + sum(f @ f.T for f in self.factors.values())


def fit(views, method="free"):
    """Perpendicular LS or robust IRLS. Propagate plane-hit errors at nominal range.

    The constrained normal equations use a single shared height prior. Free
    fits cancel the assumed water datum. Frozen-weight covariance is local
    and conditional on correct assignment and the static point hypothesis.
    """
    if method not in ("ls", "free", "hybrid"):
        raise ValueError(method)
    if len(views) < 3:
        raise Unavailable("few_views")
    metrics = geometry(views)
    if not metrics["pairs"]:
        raise Unavailable("weak_geometry")
    d = np.array([v.direction for v in views])
    c = np.array([v.centre for v in views])
    p = np.eye(3) - d[:, :, None] * d[:, None, :]
    water = views[0].water

    # Marginal sample noise sets robust scale. Keep persistent factors
    # separate for the covariance sandwich below.
    def variance(o):
        return (
            np.trace(
                o.independent_cov
                + sum(
                    x @ x.T
                    for k, x in o.factors.items()
                    if k.startswith("pose_sample:")
                )
            )
            / 2
        )

    sigma = np.maximum(0.025, np.sqrt([variance(v.observation) for v in views]))
    weight = np.ones(len(c))
    prior = np.zeros((3, 3))
    if method == "hybrid":
        prior[2, 2] = 1 / 0.16**2
    for iteration in range(1 if method == "ls" else 6):
        a = p * weight[:, None, None]
        normal = a.sum(axis=0) + prior
        condition = float(np.linalg.cond(normal))
        if not condition < 1e4:
            raise Unavailable("ill_conditioned")
        gain = np.linalg.inv(normal)
        x = gain @ (np.einsum("ijk,ik->j", a, c) + prior[:, 2] * water)
        residual = np.linalg.norm(np.einsum("ijk,ik->ij", p, x - c), axis=1)
        weight = 1 / (sigma**2 + (residual / 2.5) ** 2)
    if np.any(np.einsum("ij,ij->i", x - c, d) <= 0):
        raise Unavailable("behind_camera")
    inlier = residual <= 3 * sigma
    if method != "ls":
        reliable = [v for v, ok in zip(views, inlier) if ok]
        if (
            len(reliable) < max(3, math.ceil(0.65 * len(c)))
            or not geometry(reliable)["pairs"]
        ):
            raise Unavailable("residual_or_support")
    independent = np.zeros((3, 3))
    factors = {}
    for v, mat in zip(views, a):
        o = v.observation
        j = (gain @ mat)[:, :2]
        independent += j @ o.independent_cov @ j.T
        for key, b in o.factors.items():
            if not key.startswith("water:"):
                factors[key] = factors.get(key, 0) + j @ b
    if prior[2, 2]:
        factors["water:soft_plane"] = gain[:, 2:3] / 0.16
    result = Solution(
        x,
        independent,
        factors,
        dict(
            **metrics,
            condition=condition,
            residual_m=residual.tolist(),
            height_m=float(x[2] - water),
            downweighted=[
                v.observation.detection_id for v, ok in zip(views, inlier) if not ok
            ]
            if method != "ls"
            else [],
        ),
    )
    cov = result.covariance
    if method != "ls" and (
        cov[2, 2] > 1.5**2 or np.linalg.eigvalsh(cov[:2, :2])[-1] > 1
    ):
        raise Unavailable("uncertain_fit")
    result.details.update(
        point=x.tolist(),
        covariance=cov.tolist(),
        above_plane=bool(x[2] - water > 1.96 * np.sqrt(cov[2, 2])),
    )
    return result


@dataclass
class Landmark:
    plane: Track
    views: list = field(default_factory=list)

    def retain(self, view):
        # Preserve endpoints and distinct viewpoints. Shared sample factors
        # keep their names even across distinct retained rays.
        if any(np.linalg.norm(v.centre - view.centre) < 0.15 for v in self.views):
            return "redundant_view"
        self.views.append(view)
        if len(self.views) > 16:
            centres = np.array([v.centre for v in self.views])
            dist = np.linalg.norm(centres[:, None] - centres, axis=2)
            np.fill_diagonal(dist, np.inf)
            i, j = np.unravel_index(dist.argmin(), dist.shape)
            # Remove the less isolated point within this closest pair.
            index = min((i, j), key=lambda k: np.partition(dist[k], 1)[1])
            self.views.pop(index)
            if index == 16:
                return "redundant_view"
        return "retained"


class Survey:
    """Frame-exclusive assignment. A tentative plane hit seeds a bearing bundle."""

    def __init__(self, method, capacity=32):
        if method not in ("plane", "ls", "free", "hybrid", "fallback"):
            raise ValueError(method)
        self.method = method
        self.capacity = capacity
        self.landmarks = []
        self.last_ns = -1

    @staticmethod
    def cost(track, v):
        o = v.observation
        if track.class_id != o.class_id:
            return np.inf
        delta = o.mean - track.mean
        cov = (
            track.independent_cov
            + o.independent_cov
            + factors_covariance(difference_factors(track.factors, o.factors))
        )
        # Allow modest unmodelled pose variation, with a hard spatial cap.
        cov += np.eye(2) * 0.06**2
        if np.linalg.norm(delta) > 0.85:
            return np.inf
        expected = np.r_[track.mean, v.water] - v.centre
        angle = math.acos(
            np.clip(expected @ v.direction / np.linalg.norm(expected), -1, 1)
        )
        score = (
            float(delta @ np.linalg.solve(cov, delta)) + (angle / math.radians(6)) ** 2
        )
        return score if score < 16 else np.inf

    def step(self, stamp, views):
        if stamp <= self.last_ns or any(v.observation.stamp_ns != stamp for v in views):
            raise Unavailable("out_of_sequence_bearings")
        self.last_ns = stamp
        n = len(views)
        costs = np.full((n, len(self.landmarks) + n), 17.0)
        for i, v in enumerate(views):
            for j, b in enumerate(self.landmarks):
                if np.linalg.norm(v.observation.mean - b.plane.mean) <= 0.85:
                    costs[i, j] = self.cost(b.plane, v)
                else:
                    costs[i, j] = np.inf
        real = costs[:, : len(self.landmarks)]
        conflict = set()

        def close(values):
            choices = np.sort(values[np.isfinite(values)])
            return len(choices) > 1 and choices[1] - choices[0] < 1

        for i, row in enumerate(real):
            if close(row):
                conflict.add(i)
        for col in real.T:
            if close(col):
                conflict.update(np.flatnonzero(np.isfinite(col)))
        candidates = np.isfinite(real).copy()
        for i in conflict:
            for j in np.flatnonzero(candidates[i]):
                self.landmarks[j].plane.ambiguous = True
            real[i, :] = np.inf
        decisions = []
        for i, j in zip(*linear_sum_assignment(costs)):
            v = views[i]
            o = v.observation
            item = {"detection_id": o.detection_id, "frame_id": o.frame_id}
            decisions.append(item)
            if i in conflict or (j >= real.shape[1] and candidates[i].any()):
                item.update(status="ambiguous", reason="competing_bearings")
                continue
            if j < real.shape[1]:
                b = self.landmarks[j]
                b.plane.update(o)
                item.update(status="matched")
            elif len(self.landmarks) >= self.capacity:
                item.update(status="rejected", reason="track_capacity")
                continue
            else:
                b = Landmark(
                    Track(
                        f"object_{len(self.landmarks) + 1:04d}",
                        o.class_id,
                        o.mean.copy(),
                        o.independent_cov.copy(),
                        o.factors.copy(),
                        stamp,
                        stamp,
                        stamp,
                    )
                )
                self.landmarks.append(b)
                item.update(status="initiated")
            item.update(track_id=b.plane.track_id, reason=b.retain(v))
        return decisions

    def finish(self):
        from dataclasses import replace

        tracks = []
        evidence = {}
        for b in self.landmarks:
            t = b.plane
            detail = evidence[t.track_id] = dict(
                views=[v.observation.detection_id for v in b.views],
                **geometry(b.views),
                method=self.method,
            )
            if self.method != "plane":
                try:
                    result = fit(
                        b.views, "hybrid" if self.method == "fallback" else self.method
                    )
                    detail.update(result.details)
                    t = replace(
                        t,
                        mean=result.point[:2],
                        independent_cov=result.independent[:2, :2],
                        factors={k: f[:2] for k, f in result.factors.items()},
                    )
                except Unavailable as exc:
                    detail["deferred"] = str(exc)
                    if self.method != "fallback" or str(exc) not in (
                        "few_views",
                        "weak_geometry",
                        "ill_conditioned",
                    ):
                        continue
                    detail["fallback"] = "plane"
            tracks.append(t)
        return tracks, evidence
