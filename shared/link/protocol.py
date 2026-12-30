"""Version 1 wire limits, recording layout and LAN export policy."""

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

MAX_REPORT = 8 * 1024 * 1024
MAX_CONTROL = 65536
# Topic suffix -> competition and debug Hz. Event topics have separate bounded queues.
RATES = {
    "heartbeat": (1, 1),
    "status": (1, 2),
    "position": (2, 5),
    "survey/progress": (1, 2),
    "survey/objects": (1, 2),
    "perception/diagnostics": (0, 2),
    "camera/preview": (0, 1),
}
EVENTS = ("survey/events", "alerts")
TOPICS = (*RATES, *EVENTS)
BOAT_TOPICS = ("heartbeat", "diagnostics")
PROFILES = {"competition": 250_000, "debug": 2_000_000}


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def new_run():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex[:12]


def identifier(value, limit=96):
    if (
        not isinstance(value, str)
        or len(value) > limit
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value)
    ):
        raise ValueError("Invalid identifier")
    return value


def encode(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def atomic(path, value, *, immutable=False):
    """Commit complete files only, including when another worker won a retry."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value, bytes) else encode(value)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            if immutable:
                try:
                    os.link(tmp, path)
                except FileExistsError:
                    if path.read_bytes() != data:
                        raise ValueError("Different content for immutable revision")
            else:
                os.replace(tmp, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as out:
        out.write(encode({"recorded_at": utc(), **value}) + b"\n")


def session(root, device, run_id=None, **metadata):
    if device not in {"drone", "gcs", "boat"}:
        raise ValueError("Unknown recorder")
    run_id = identifier(run_id or new_run(), 64)
    folder = Path(root) / run_id / device
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "manifest.json"
    if not manifest.exists():
        atomic(
            manifest,
            dict(
                run_id=run_id,
                device=device,
                started_at=utc(),
                build=os.getenv("MARITIME_SOURCE_REVISION", "unknown"),
                clock_status=os.getenv("MARITIME_CLOCK_STATUS", "unknown"),
                free_bytes=shutil.disk_usage(folder).free,
                **metadata,
            ),
        )
    return folder


def transfer_id(item):
    return sha(encode([item[k] for k in ("run_id", "survey_id", "revision", "sha256")]))


def report_identity(report):
    survey = identifier(report["survey_id"])
    revision = report["revision"]
    if type(revision) is not int or not 0 < revision < 2**64:
        raise ValueError("Invalid revision")
    return survey, revision


def snapshot(run_id, report):
    survey, revision = report_identity(report)
    objects = []
    if len(report["tracks"]) > 128:
        raise ValueError("Preview exceeds 128 objects")
    for track in report["tracks"]:
        gps = track["position_wgs84"]
        ellipse = track["uncertainty"]["ellipse_en"]
        angle = ellipse["angle_ccw_from_east_rad"]
        obj = {
            key: track[key]
            for key in (
                "id",
                "class_id",
                "observation_count",
                "last_observed_at",
                "estimate_status",
                "association_status",
            )
        }
        if (
            any(len(obj[key].encode()) > 64 for key in ("id", "class_id"))
            or obj["observation_count"] >= 2**32
        ):
            raise ValueError("Oversized preview field")
        objects.append(
            dict(
                obj,
                latitude_deg=float(gps["latitude_deg"]),
                longitude_deg=float(gps["longitude_deg"]),
                semi_major_m=float(ellipse["semi_major_m"]),
                semi_minor_m=float(ellipse["semi_minor_m"]),
                has_angle=angle is not None,
                angle_ccw_from_east_rad=float(angle or 0),
            )
        )
    return {
        "run_id": run_id,
        "survey_id": survey,
        "revision": revision,
        "state_at": report["state_at"],
        "synthetic": report["synthetic"],
        "objects": objects,
    }


class Budget:
    """Token bucket on serialized bytes. Reserve capacity for state and alerts."""

    def __init__(self, bits_per_second):
        self.rate = bits_per_second / 8
        self.available = self.rate
        self.last = time.monotonic()

    def allow(self, size, optional=False):
        now = time.monotonic()
        self.available = min(self.rate, self.available + (now - self.last) * self.rate)
        self.last = now
        if size > self.available - (self.rate * 0.2 if optional else 0):
            return False
        self.available -= size
        return True
