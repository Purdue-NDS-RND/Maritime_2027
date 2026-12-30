"""Drone-owned survey lifecycle. No flight commands or planner dependencies."""

import shutil
import signal
import subprocess
import threading
import time
from collections import deque
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from shared.link.protocol import (
    MAX_REPORT,
    PROFILES,
    append,
    atomic,
    encode,
    identifier,
    new_run,
    read,
    report_identity,
    session,
    sha,
    transfer_id,
    utc,
)

ASSETS = Path(__file__).resolve().parents[1] / "maritime_perception"


@lru_cache(maxsize=1)
def validator():
    return Draft202012Validator(
        read(ASSETS / "schemas/track_report_v1.schema.json"), format_checker=FormatChecker()
    )


class Survey:
    def __init__(self, root, *, bag=False, preview=False, minimum_free=256 * 1024**2):
        self.root = Path(root)
        self.path = self.root / ".drone.json"
        self.lock = threading.RLock()
        self.bag, self.preview, self.minimum_free = bag, preview, minimum_free
        self.process = None
        self.state = (
            read(self.path)
            if self.path.exists()
            else {
                "run_id": new_run(),
                "survey_id": "",
                "phase": "idle",
                "profile": "competition",
                "revision": 0,
                "record_sensors": False,
                "receipts": {},
                "finals": [],
            }
        )
        self.events = deque(maxlen=64)
        self.samples = {}
        self.fault = None
        self.dropped = 0
        session(root, "drone", self.state["run_id"], profile=self.state["profile"])
        atomic(self.path, self.state)
        self.latest = None
        if self.state["phase"] == "collecting":
            if self.state["revision"]:
                self.latest = read(self.folder / "latest.json")
                self.state["revision"] = self.latest["revision"]
            self.start_bag()

    @property
    def folder(self):
        return self.root / self.state["run_id"] / "drone" / "surveys" / self.state["survey_id"]

    def status(self):
        with self.lock:
            s = self.state
            recording = self.process is not None and self.process.poll() is None
            if self.process is not None and not recording:
                self.fault = "Sensor recorder exited"
            return {
                k: s[k] for k in ("run_id", "survey_id", "phase", "profile", "revision", "record_sensors")
            } | {
                "bag_running": recording,
                "bag_available": self.bag,
                "preview_allowed": self.preview and s["profile"] == "debug",
                "fault": self.fault,
                "dropped": self.dropped,
                "free_bytes": shutil.disk_usage(self.root).free,
                "pending": [item for item in s["finals"] if not item.get("ack_at")][-16:],
            }

    def start_bag(self):
        if not self.state["record_sensors"]:
            return
        if not self.bag:
            self.fault = "Local recorder disabled"
            return
        roles = read(ASSETS / "config/mavros_imx519_topics.json")["roles"]
        topics = [item["topic"] for item in roles.values()] + ["/drone/perception/report"]
        self.folder.mkdir(parents=True, exist_ok=True)
        output = self.folder / ("bag_" + new_run())
        try:
            with (self.folder / "recorder.log").open("ab") as log:
                self.process = subprocess.Popen(
                    ["ros2", "bag", "record", "-o", str(output), *topics],
                    stdout=log,
                    stderr=log,
                    start_new_session=True,
                )
        except OSError as exc:
            self.fault = str(exc)

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.send_signal(signal.SIGINT)
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.fault = "Sensor bag shutdown timed out. Verify recording."
        if self.process and self.process.poll() not in (None, 0):
            self.fault = "Check recorder.log and bag completeness"
        self.process = None

    def command(self, request):
        with self.lock:
            rid = identifier(request["request_id"])
            action = request["action"]
            run = identifier(request["run_id"], 64)
            survey = identifier(request["survey_id"])
            receipt = self.state["receipts"].get(rid)
            if receipt:
                if receipt["request"] != request:
                    raise ValueError("Request ID reused")
                return receipt
            if set(request) - {
                "action",
                "request_id",
                "run_id",
                "survey_id",
                "profile",
                "record_sensors",
                "expected_revision",
            }:
                raise ValueError("Unknown command field")
            s = self.state.copy()
            profile = request.get("profile", "competition" if action == "start" else s["profile"])
            if profile not in PROFILES:
                raise ValueError("Unknown profile")
            if "expected_revision" in request and (
                action != "finish"
                or type(request["expected_revision"]) is not int
                or request["expected_revision"] != s["revision"]
            ):
                raise ValueError("Survey revision changed")
            if action == "start":
                if s["phase"] == "collecting":
                    raise ValueError("Finish or cancel current survey first")
                recording = request.get("record_sensors", self.bag)
                if type(recording) is not bool or (recording and not self.bag):
                    raise ValueError("Sensor recording unavailable")
                if shutil.disk_usage(self.root).free < self.minimum_free:
                    raise ValueError("Insufficient disk space")
                folder = session(self.root, "drone", run, profile=profile) / "surveys" / survey
                if folder.exists():
                    raise ValueError("Survey ID already used in run")
                folder.mkdir(parents=True)
                s.update(
                    run_id=run,
                    survey_id=survey,
                    phase="collecting",
                    revision=0,
                    profile=profile,
                    record_sensors=recording,
                )
            else:
                if s["phase"] != "collecting" or (run, survey) != (s["run_id"], s["survey_id"]):
                    raise ValueError("Inactive survey")
                if "record_sensors" in request or (action != "configure" and "profile" in request):
                    raise ValueError("Invalid command options")
                if action == "configure":
                    if "profile" not in request:
                        raise ValueError("Missing transmission profile")
                    s.update(profile=profile)
                elif action == "finish":
                    if not self.latest or not self.latest["tracks"]:
                        raise ValueError("No nonempty report to finalize")
                    data = encode(self.latest)
                    atomic(self.folder / "report.json", data, immutable=True)
                    item = {
                        "run_id": run,
                        "survey_id": survey,
                        "revision": s["revision"],
                        "sha256": sha(data),
                        "size": len(data),
                        "finished_at": utc(),
                    }
                    item["transfer_id"] = transfer_id(item)
                    s.update(phase="complete", finals=[*s["finals"], item])
                elif action == "cancel":
                    s.update(phase="cancelled")
                else:
                    raise ValueError("Unknown survey command")
            receipt = {"request": request, "phase": s["phase"], "revision": s["revision"], "at": utc()}
            s["receipts"] = {**s["receipts"], rid: receipt}
            atomic(self.path, s)
            self.state = s
            if action == "start":
                self.latest = self.fault = None
                self.events.clear()
                self.samples.clear()
                self.start_bag()
            elif action in ("finish", "cancel"):
                self.close()
                atomic(self.folder / "summary.json", dict(receipt, fault=self.fault, dropped=self.dropped))
            if profile != "debug":
                self.samples.pop("camera/preview", None)
            self.event("survey/events", receipt)
            return receipt

    def event(self, topic, value):
        with self.lock:
            if len(self.events) == self.events.maxlen:
                self.dropped += 1
            self.events.append((topic, value))
            if self.state["survey_id"]:
                append(self.folder / "events.jsonl", {"topic": topic, "payload": value})

    def ingest(self, report):
        data = encode(report)
        if len(data) > MAX_REPORT:
            raise ValueError("Report too large")
        error = next(validator().iter_errors(report), None)
        if error:
            raise ValueError("Invalid report at " + error.json_path)
        survey, revision = report_identity(report)
        if len({t["id"] for t in report["tracks"]}) != len(report["tracks"]):
            raise ValueError("Duplicate track")
        with self.lock:
            s = self.state
            if s["phase"] != "collecting" or s["survey_id"] != survey:
                raise ValueError("Report outside active survey")
            if revision == s["revision"] and report == self.latest:
                return
            if revision <= s["revision"]:
                raise ValueError("Old or conflicting report")
            if self.latest and (
                any(report[k] != self.latest[k] for k in ("source_mode", "synthetic", "frame"))
                or report["state_at"] < self.latest["state_at"]
            ):
                raise ValueError("Inconsistent survey source or time")
            append(self.folder / "reports.jsonl", {"report": report})
            atomic(self.folder / "latest.json", data)
            atomic(self.path, dict(s, revision=revision))
            self.latest = report
            s["revision"] = revision
            self.samples["report_time"] = time.monotonic()

    def final(self, identity, *, ack=False):
        with self.lock:
            item = next((x for x in self.state["finals"] if x["transfer_id"] == identity), None)
            if not item:
                raise ValueError("Unknown report")
            if ack and "ack_at" not in item:
                updated = dict(item, ack_at=utc())
                s = dict(self.state, finals=[updated if i is item else i for i in self.state["finals"]])
                atomic(self.path, s)
                self.state = s
                item = updated
            path = self.root / item["run_id"] / "drone" / "surveys" / item["survey_id"] / "report.json"
            return item, path
