"""Survey inbox independent of planner sessions and boat command ownership."""

import json
import os
import re
import threading
import time
from http.client import HTTPException as ProtocolError
from pathlib import Path
from typing import Literal
from zlib import error as CompressionError

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from shared.link.client import Client
from shared.link.protocol import (
    BOAT_TOPICS,
    TOPICS,
    append,
    atomic,
    identifier,
    new_run,
    read,
    report_identity,
    session,
    sha,
    transfer_id,
    utc,
)

from .imports import import_points

TRANSFER_ERRORS = (
    OSError,
    ValueError,
    KeyError,
    TypeError,
    OverflowError,
    EOFError,
    ProtocolError,
    CompressionError,
    RecursionError,
)
router = APIRouter(prefix="/api/drone", tags=["Survey link v1"])


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["start", "configure", "finish", "cancel"]
    request_id: str = Field(min_length=1, max_length=96)
    run_id: str = Field(min_length=1, max_length=64)
    survey_id: str = Field(min_length=1, max_length=96)
    expected_revision: int | None = Field(default=None, gt=0)
    profile: Literal["competition", "debug"] | None = None
    record_sensors: bool | None = None


class Inbox:
    def __init__(self, root, client):
        self.root, self.client = Path(root), client
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.status = None
        self.error = None
        self.seen = None
        self.index = self.root / ".inbox.json"
        self.items = read(self.index) if self.index.exists() else {}
        self.worker = threading.Thread(target=self.loop, daemon=True)

    def receive(self, item):
        run = identifier(item["run_id"], 64)
        survey = identifier(item["survey_id"])
        checksum = item["sha256"]
        identity = transfer_id(item)
        if (
            identity != item["transfer_id"]
            or not re.fullmatch("[a-f0-9]{64}", checksum)
            or type(item["revision"]) is not int
            or not 0 < item["revision"] < 2**64
        ):
            raise ValueError("Invalid digest")
        with self.lock:
            existing = [i for i in self.items.values() if (i["run_id"], i["survey_id"]) == (run, survey)]
            if any(
                i["revision"] > item["revision"]
                or (i["revision"] == item["revision"] and i["sha256"] != checksum)
                for i in existing
            ):
                raise ValueError("Older or conflicting final report")
            folder = session(self.root, "gcs", run)
            target = folder / "received_surveys" / survey / str(item["revision"]) / "report.json"
            data = target.read_bytes() if target.exists() else self.client.download(item)
            if len(data) != item["size"] or sha(data) != checksum:
                raise ValueError("Bad stored report")
            report = json.loads(data)
            if report.get("schema") != "maritime.track_report" or report_identity(report) != (
                survey,
                item["revision"],
            ):
                raise ValueError("Unexpected survey or revision")
            import_points(data)
            atomic(target, data, immutable=True)
            record = {
                k: item[k]
                for k in ("run_id", "survey_id", "revision", "sha256", "size", "finished_at", "transfer_id")
            }
            record["synthetic"] = report["synthetic"]
            if identity not in self.items:
                updated = {**self.items, identity: record}
                atomic(self.index, updated)
                self.items = updated
                append(folder / "network.jsonl", dict(event="stored", **record))
            ack = self.client.call("ack", record)
            if any(ack.get(k) != v for k, v in record.items() if k != "synthetic") or not ack.get("ack_at"):
                raise ValueError("Unconfirmed storage acknowledgement")
            if "ack_at" not in self.items[identity]:
                updated = {**self.items, identity: dict(record, ack_at=ack["ack_at"])}
                atomic(self.index, updated)
                self.items = updated
            return self.items[identity]

    def tick(self):
        status = self.client.call("status")
        self.status, self.seen = status, time.monotonic()
        errors = []
        for item in status["pending"]:
            try:
                self.receive(item)
            except TRANSFER_ERRORS as exc:
                errors.append(str(exc)[:200])
        # Reconcile a lost ACK response after the drone already marked a report delivered.
        for item in list(self.items.values()):
            if "ack_at" not in item and not any(
                i["transfer_id"] == item["transfer_id"] for i in status["pending"]
            ):
                self.receive(item)
        self.error = " / ".join(errors) or None

    def loop(self):
        delay = 1
        while not self.stop.is_set():
            try:
                self.tick()
            except TRANSFER_ERRORS as exc:
                self.error = str(exc)[:256]
            delay = min(delay * 2, 15) if self.error else 1
            self.stop.wait(delay)

    def report(self, identity):
        item = self.items[identity]
        path = self.root / item["run_id"] / "gcs/received_surveys" / item["survey_id"] / str(item["revision"])
        data = (path / "report.json").read_bytes()
        if sha(data) != item["sha256"]:
            raise ValueError("Stored report changed")
        return json.loads(data)

    def view(self):
        live = {}
        for device, topics in (("drone", TOPICS), ("boat", BOAT_TOPICS)):
            for topic in topics:
                key = device + "/" + topic
                path = self.root / ".live" / (key + ".json")
                if not path.exists():
                    continue
                sample = read(path)
                if (
                    device == "drone"
                    and self.status
                    and any(sample[k] != self.status[k] for k in ("run_id", "survey_id"))
                ):
                    continue
                age = time.time() - sample["received_s"]
                sample["stale"] = not 0 <= age < 4
                if topic == "camera/preview" and (
                    sample["stale"] or not (self.status or {}).get("preview_allowed")
                ):
                    continue
                live[key] = sample
        return {
            "enabled": True,
            "status": self.status,
            "error": self.error,
            "live": live,
            "connected": self.seen is not None and time.monotonic() - self.seen < 5,
            "reports": sorted(self.items.values(), key=lambda i: i["finished_at"], reverse=True),
        }


inbox = None


def start():
    global inbox
    if url := os.getenv("MARITIME_DRONE_URL"):
        token = Path(os.environ["MARITIME_TOKEN_FILE"]).read_text().strip()
        client = Client(url, token, os.getenv("MARITIME_CA") or None)
        inbox = Inbox(os.getenv("MARITIME_RUNS", "log/runs"), client)
        inbox.worker.start()


def close():
    global inbox
    if inbox:
        inbox.stop.set()
        inbox.worker.join(timeout=2)
        inbox = None


def active():
    if inbox is None:
        raise HTTPException(503, "Drone link disabled")
    return inbox


@router.get("/status")
def status():
    return active().view() if inbox else {"enabled": False}


@router.post("/runs")
def create_run():
    run = new_run()
    session(active().root, "gcs", run)
    return {"run_id": run, "created_at": utc()}


@router.post("/commands")
def command(data: Command):
    link = active()
    try:
        body = data.model_dump(exclude_none=True)
        identifier(data.request_id)
        identifier(data.survey_id)
        folder = session(link.root, "gcs", data.run_id)
        append(folder / "commands.jsonl", {"request": body})
        receipt = link.client.call("commands", body)
        append(folder / "commands.jsonl", {"receipt": receipt})
        return receipt
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (OSError, ProtocolError) as exc:
        raise HTTPException(503, "Outcome unknown. Retry with the same request ID.") from exc


@router.get("/reports/{transfer_id}")
def get_report(transfer_id: str):
    try:
        return active().report(transfer_id)
    except (KeyError, OSError, ValueError) as exc:
        raise HTTPException(404, "Verified report unavailable") from exc


@router.post("/sync")
def sync():
    """Explicit recovery, including a replacement GCS with an empty inbox."""
    link = active()
    try:
        items = link.client.call("reports")
        results = []
        for item in sorted(items, key=lambda i: i["revision"], reverse=True):
            try:
                results.append(link.receive(item))
            except TRANSFER_ERRORS as exc:
                results.append({"error": str(exc)[:200], "sha256": item.get("sha256")})
        return results
    except TRANSFER_ERRORS as exc:
        raise HTTPException(503, str(exc)) from exc
