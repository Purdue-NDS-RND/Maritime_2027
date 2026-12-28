"""Fail-closed v1 survey evidence. This module grants no field qualification."""

from datetime import datetime, timezone
import math
import os
import re

from shared.geometry import finite, segment_distance, to_local
from shared.run_builder import digest


def ecef(point):
    # Independent WGS84 check of the producer's topocentric conversion.
    lat, lon = map(math.radians, (point["latitude_deg"], point["longitude_deg"]))
    h = point["ellipsoid_height_m"]
    e2 = 6.6943799901413165e-3
    radius = 6378137 / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    r = (radius + h) * math.cos(lat)
    return r * math.cos(lon), r * math.sin(lon), (radius * (1 - e2) + h) * math.sin(lat)


def check_position(origin, enu, point):
    a, b = map(math.radians, (origin["latitude_deg"], origin["longitude_deg"]))
    dx, dy, dz = [x - y for x, y in zip(ecef(point), ecef(origin))]
    radial = dx * math.cos(b) + dy * math.sin(b)
    actual = (
        -dx * math.sin(b) + dy * math.cos(b),
        dz * math.cos(a) - radial * math.sin(a),
        radial * math.cos(a) + dz * math.sin(a),
    )
    if not all(math.isfinite(v) for v in actual) or math.dist(actual, enu) > 1e-4:
        raise ValueError("Inconsistent ENU and WGS84 coordinates")


def close(x, y):
    return math.isclose(x, y, rel_tol=1e-7, abs_tol=1e-10)


def check_track(track, origin, state_at):
    check_position(origin, track["position_enu_m"], track["position_wgs84"])
    last = track["last_observed_at"]

    def ns(value):
        return int(
            datetime.fromisoformat(value[:19] + "+00:00").timestamp()
        ) * 10**9 + int(value[20:29])

    age = (ns(state_at) - ns(last)) * 1e-9
    if not close(age, track["age_s"]) or (track["estimate_status"] == "observed") != (
        last == state_at
    ):
        raise ValueError("Inconsistent observation age or status")
    u = track["uncertainty"]
    a, s, i = [
        u[k + "_en_m2"]
        for k in ("covariance", "shared_covariance", "independent_covariance")
    ]
    for m in [a, i]:
        if (
            not close(m[0][1], m[1][0])
            or m[0][0] <= 0
            or m[0][0] * m[1][1] <= m[0][1] ** 2
        ):
            raise ValueError("Invalid covariance")
    for x in (0, 1):
        for y in (0, 1):
            value = 0
            for factor in u["shared_factors"].values():
                if len(factor[0]) != len(factor[1]):
                    raise ValueError("Inconsistent factor dimensions")
                value += sum(v * w for v, w in zip(factor[x], factor[y]))
            if not close(value, s[x][y]) or not close(value + i[x][y], a[x][y]):
                raise ValueError("Inconsistent uncertainty components")
    ellipse = u["ellipse_en"]
    angle = ellipse["angle_ccw_from_east_rad"]
    mid = (a[0][0] + a[1][1]) / 2
    radius = math.hypot(a[0][0] - mid, a[0][1])
    if (
        not close(ellipse["semi_major_m"] ** 2, 5.991464547107979 * (mid + radius))
        or not close(ellipse["semi_minor_m"] ** 2, 5.991464547107979 * (mid - radius))
        or (angle is None and 2 * radius > 1e-12 + 1e-7 * (mid + radius))
        or (
            angle is not None
            and not close(
                radius,
                radius * math.cos(2 * angle - math.atan2(a[0][1], a[0][0] - mid)),
            )
        )
    ):
        raise ValueError("Inconsistent uncertainty ellipse")


def has_evidence(m):
    return (
        any(k in m for k in ("track_report", "survey_digest", "distance_fit"))
        or m.get("name") in ("Synthetic drone survey", "Drone survey")
        or any(re.fullmatch(r"object_\d{4,}", b["id"]) for b in m["buoys"])
    )


def validate_evidence(m, original=False):
    if not has_evidence(m):
        return
    from .track_reports import track_report_map

    report = m.get("track_report")
    if not report or m.get("survey_digest") != digest(report):
        raise ValueError("Missing or inconsistent drone evidence")
    expected = track_report_map(report)
    dimensions = {}
    for t in report["tracks"]:
        for k, factor in t["uncertainty"]["shared_factors"].items():
            if not k or dimensions.setdefault(k, len(factor[0])) != len(factor[0]):
                raise ValueError("Inconsistent shared uncertainty basis")
    if m["schema_version"] != 3 or any(
        m.get(k) != expected[k]
        for k in ("geographic_reference", "captured_at", "survey_time_source")
    ):
        raise ValueError("Inconsistent drone survey identity")
    if original and (expected["buoys"] != m["buoys"] or m["obstacles"]):
        raise ValueError("Original observations changed")
    if "distance_fit" in m:
        fit = m["distance_fit"]
        spec = fit["specification"]
        if (
            fit["schema"] != "maritime.distance_fit"
            or not spec["source"]
            or type(fit["applied"]) is not bool
            or not isinstance(fit["conflicts"], list)
            or not isinstance(fit["matches"], list)
            or len(fit["matches"]) != len(spec["distances"])
            or (fit["applied"] and fit["conflicts"])
        ):
            raise ValueError("Invalid distance fit audit")
        if fit["report"] != report or any(
            spec[k] != report[k] for k in ("survey_id", "revision")
        ):
            raise ValueError("Adjustment belongs to a different survey")
        if len(fit["points"]) != len(report["tracks"]):
            raise ValueError("Incomplete distance fit")
        for t, p in zip(report["tracks"], fit["points"]):
            if (
                p["id"] != t["id"]
                or p["raw_enu_m"] != t["position_enu_m"]
                or p["raw_wgs84"] != t["position_wgs84"]
            ):
                raise ValueError("Adjusted source mismatch")
            if (
                len(p["adjusted_enu_m"]) != 3
                or p["adjusted_enu_m"][2] != p["raw_enu_m"][2]
            ):
                raise ValueError("Adjustment changed the reference plane")
            check_position(
                report["frame"]["origin"], p["adjusted_enu_m"], p["adjusted_wgs84"]
            )
            delta = [a - b for a, b in zip(p["adjusted_enu_m"][:2], p["raw_enu_m"][:2])]
            if (
                math.dist(delta, p["displacement_en_m"]) > 1e-6
                or (not fit["applied"] or fit["conflicts"])
                and any(delta)
            ):
                raise ValueError("Inconsistent displacement")
        points = {p["id"]: p for p in fit["points"]}
        for match, measurement in zip(fit["matches"], spec["distances"]):
            if match["input"] != measurement or (
                fit["applied"] and not match["accepted"]
            ):
                raise ValueError("Inconsistent distance correspondence")
            if match["accepted"]:
                a, b = measurement["ids"]
                for kind, key in [
                    ("raw_enu_m", "before_m"),
                    ("adjusted_enu_m", "remaining_m"),
                ]:
                    value = (
                        math.dist(points[a][kind][:2], points[b][kind][:2])
                        - measurement["distance_m"]
                    )
                    if not close(value, match[key]):
                        raise ValueError("Incorrect distance residual")


def passage_issues(m, draft, now):
    """Conservative latest closest approach per track including repeat legs."""
    limit = finite(float(os.getenv("GCS_SURVEY_MAX_AGE_S", "120")))
    margin = finite(float(os.getenv("GCS_SURVEY_CLEARANCE_M", "1.5")))
    if min(limit, margin) <= 0:
        raise ValueError("Invalid survey limits")
    ref = m["geographic_reference"]
    route = [to_local(p, ref) for p in [draft["start"], *draft["waypoints"]]]
    speed = finite(draft["speed_m_s"])
    if speed <= 0 or len(route) < 2:
        raise ValueError("No passage estimate")
    issues = []
    points = {b["id"]: to_local(b["centre"], ref) for b in m["buoys"]}
    for t in m["track_report"]["tracks"]:
        key = t["id"]
        if key not in points:
            issues.append(key + " missing")
            continue
        elapsed = 0
        closest = math.inf
        passage = 0
        for a, b in zip(route, route[1:]):
            elapsed += math.dist(a, b) / speed
            distance = segment_distance(points[key], a, b)
            if distance <= closest:
                closest, passage = distance, elapsed
        age = (
            now - datetime.fromisoformat(t["last_observed_at"].replace("Z", "+00:00"))
        ).total_seconds()
        if age < 0 or age + passage > limit:
            issues.append(key + " invalid passage age")
        if closest < margin + t["uncertainty"]["ellipse_en"]["semi_major_m"]:
            issues.append(key + " insufficient clearance")
        if t["estimate_status"] == "stale" or t["association_status"] != "confirmed":
            issues.append(key + " unresolved")
    return issues


def enforce_survey(m, draft):
    if not has_evidence(m):
        return
    validate_evidence(m)
    issues = passage_issues(m, draft, datetime.now(timezone.utc)) if draft else []
    raise ValueError(
        "Unqualified drone surveys are for offline planning only. " + " / ".join(issues)
    )
