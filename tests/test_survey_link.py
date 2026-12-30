"""Loopback acceptance, using the same synthetic fixture as the GCS importer."""

import json
import threading
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from drone.link.http import server
from drone.link.survey import Survey
from gcs.app import drone_link, main
from gcs.app.drone_link import Inbox
from shared.link.client import Client
from shared.link.protocol import Budget, new_run, read, session, snapshot

FIXTURE = Path(__file__).resolve().parents[1] / "gcs/tests/fixtures/drone-track-report-v1-synthetic.json"
TOKEN = "test-token-" * 4


@pytest.fixture()
def link(tmp_path):
    drone = Survey(tmp_path / "air")
    with server(drone, "127.0.0.1", 0, TOKEN) as http:
        worker = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.02})
        worker.start()
        try:
            url = f"http://127.0.0.1:{http.server_port}"
            inbox = Inbox(tmp_path / "shore", Client(url, TOKEN))
            with patch.object(drone_link, "inbox", inbox):
                yield drone, inbox, url
        finally:
            http.shutdown()
            worker.join()
            drone.close()


def request(report, action="start", **options):
    return dict(action=action, run_id="test-run", survey_id=report["survey_id"], request_id=action, **options)


def finish(drone):
    report = read(FIXTURE)
    drone.command(request(report))
    drone.ingest(report)
    drone.command(request(report, "finish"))
    return report


def test_end_to_end(link):
    drone, inbox, _ = link
    report = read(FIXTURE)
    client = TestClient(main.app)
    session_id = client.post("/api/session").json()["session_id"]
    client.headers["X-Planner-Session"] = session_id
    initial = client.get("/api/workspace").json()
    path = "/api/drone/commands"
    assert client.post("/api/drone/runs").json()["run_id"]
    assert client.post(path, json=request(report, "arm")).status_code == 422
    start = request(report, profile="competition")
    first = client.post(path, json=start).json()
    assert first["phase"] == "collecting"
    assert client.post(path, json=start).json() == first
    assert client.post(path, json=dict(start, profile="debug")).status_code == 409
    assert client.post(path, json=request(report, "configure", profile="debug")).status_code == 200
    assert drone.status()["profile"] == "debug"
    assert client.post(path, json=request(report, "finish")).status_code == 409
    drone.ingest(report)
    assert client.post(path, json=request(report, "finish")).json()["phase"] == "complete"
    inbox.tick()
    assert inbox.error is None and not drone.status()["pending"]
    (item,) = client.get("/api/drone/status").json()["reports"]
    assert item["ack_at"]
    assert client.get("/api/workspace").json() == initial
    received = client.get("/api/drone/reports/" + item["transfer_id"]).json()
    assert received == report
    response = client.post(
        "/api/import", json={"content": json.dumps(received), "revision": initial["revision"]}
    )
    assert response.json()["map"]["track_report"] == report
    assert response.json()["approval"] is None
    assert client.post("/api/drone/sync").json() == [item]
    assert len(list(inbox.root.rglob("report.json"))) == 1
    assert Survey(drone.root).command(start) == first
    assert Inbox(inbox.root, inbox.client).report(item["transfer_id"]) == report
    client.close()


def test_untrusted_or_broken_input(link):
    drone, _, url = link
    with pytest.raises(ValueError, match="Authentication"):
        Client(url, "z" * 32).call("status")
    with pytest.raises(ValueError):
        Client("http://192.168.0.1", TOKEN)
    with pytest.raises(ValueError):
        server(drone, "0.0.0.0", 0, TOKEN)
    report = read(FIXTURE)
    for field in ("run_id", "survey_id", "request_id"):
        with pytest.raises(ValueError):
            drone.command(dict(request(report), **{field: "../escape"}))
    drone.command(request(report))
    drone.ingest(report)
    drone.ingest(report)
    for invalid in [
        dict(report, revision=2),
        dict(report, survey_id="wrong"),
        dict(report, tracks=[]),
        dict(report, synthetic=None),
    ]:
        with pytest.raises(ValueError):
            drone.ingest(invalid)
    drone.command(request(report, "cancel"))
    assert not drone.status()["pending"]
    assert not list(drone.root.rglob("report.json"))


def test_disconnect_corruption_restart_and_lost_ack(link):
    drone, inbox, _ = link
    report = finish(drone)
    (item,) = drone.status()["pending"]
    with patch.object(inbox.client, "download", return_value=b"partial"):
        inbox.tick()
        assert inbox.error and not inbox.items
    with patch.object(inbox.client, "download", side_effect=TimeoutError("down")):
        inbox.tick()
        assert inbox.error == "down" and drone.status()["pending"]
    call = inbox.client.call

    def lost(path, *args, **kwargs):
        value = call(path, *args, **kwargs)
        if path == "ack":
            raise TimeoutError("lost receipt")
        return value

    with patch.object(inbox.client, "call", side_effect=lost):
        inbox.tick()
        assert inbox.error and not drone.status()["pending"]
    restored = Inbox(inbox.root, inbox.client)
    restored.tick()
    assert restored.view()["reports"][0]["ack_at"]
    assert restored.report(item["transfer_id"]) == report
    for changed in [dict(item, revision=1), dict(item, sha256="f" * 64)]:
        with pytest.raises(ValueError):
            restored.receive(changed)


def test_review_validation_before_ack(link):
    drone, inbox, _ = link
    report = read(FIXTURE)
    report["tracks"][0]["position_wgs84"]["latitude_deg"] += 0.01
    drone.command(request(report))
    drone.ingest(report)
    drone.command(request(report, "finish"))
    inbox.tick()
    assert inbox.error and not inbox.items and drone.status()["pending"]


def test_bounded_preview_and_storage(tmp_path):
    report = read(FIXTURE)
    preview = snapshot("run", report)
    assert preview["objects"][0]["latitude_deg"] == report["tracks"][0]["position_wgs84"]["latitude_deg"]
    assert "shared_factors" not in str(preview)
    budget = Budget(800)
    assert not budget.allow(95, optional=True)
    assert budget.allow(95)
    assert not budget.allow(20)
    assert new_run() != new_run()
    assert session(tmp_path, "boat", "test-run").is_dir()
    with pytest.raises(ValueError, match="disk"):
        Survey(tmp_path, minimum_free=10**18).command(request(report))


def test_same_report_multiple_runs(link):
    drone, inbox, _ = link
    report = finish(drone)
    for action in ("start", "finish"):
        drone.command(dict(request(report, action), run_id="second", request_id="second-" + action))
        if action == "start":
            drone.ingest(report)
    inbox.tick()
    assert not inbox.error and not drone.status()["pending"]
    assert {item["run_id"] for item in inbox.items.values()} == {"test-run", "second"}
    assert len(list(inbox.root.rglob("report.json"))) == 2


def test_active_restart_and_finish_race(tmp_path):
    report = read(FIXTURE)
    survey = Survey(tmp_path)
    survey.command(request(report))
    survey.ingest(report)
    restarted = Survey(tmp_path)
    assert restarted.latest == report
    with pytest.raises(ValueError):
        restarted.command(request(report, "finish", expected_revision=1))
    restarted.command(request(report, "finish", expected_revision=report["revision"]))
    assert restarted.status()["phase"] == "complete"


def test_tls(tmp_path):
    import subprocess

    key, cert = (str(tmp_path / name) for name in ("key", "cert"))
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            key,
            "-out",
            cert,
        ],
        check=True,
        capture_output=True,
    )
    drone = Survey(tmp_path)
    finish(drone)
    with server(drone, "127.0.0.1", 0, TOKEN, cert, key) as http:
        worker = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.02})
        worker.start()
        try:
            client = Client(f"https://127.0.0.1:{http.server_port}", TOKEN, cert)
            inbox = Inbox(tmp_path, client)
            inbox.tick()
            assert not inbox.error and not drone.status()["pending"]
        finally:
            http.shutdown()
            worker.join()


def test_published_contracts(link):
    import yaml
    from jsonschema import Draft202012Validator

    from shared.link.protocol import transfer_id

    drone, inbox, _ = link
    report = finish(drone)
    spec = yaml.safe_load((FIXTURE.parents[3] / "docs/survey_link.openapi.yaml").read_text())
    schemas = spec["components"]["schemas"]
    for name, value in [("Command", request(report)), ("Transfer", drone.status()["pending"][0])]:
        schema = {"components": spec["components"], **schemas[name]}
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(value)
    routes = main.app.openapi()["paths"]
    assert {
        "/api/drone/" + p for p in ("runs", "status", "commands", "reports/{transfer_id}", "sync")
    } <= routes.keys()
    item = drone.status()["pending"][0]
    inbox.receive(item)
    for altered in (dict(item, revision=1), dict(item, sha256="e" * 64)):
        altered["transfer_id"] = transfer_id(altered)
        with pytest.raises(ValueError, match="Older or conflicting"):
            inbox.receive(altered)
