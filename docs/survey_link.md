# Survey link v1

The drone owns observations, track identities, the source clock and the final GPS report.
The GCS owns an inbox, operator edits and mission planning. The boat team owns the
contents of optional diagnostics. The existing boat HTTP and passive MAVLink interfaces
are unchanged. No aircraft commands, flight planning or automatic boat mission generation
are exposed here. The link is opt-in.

| Integration point | Contract |
|---|---|
| Drone HTTP server | [OpenAPI 3.1](survey_link.openapi.yaml), [implementation](../drone/link/http.py) |
| Local GCS API | [FastAPI routes](../gcs/app/drone_link.py), [running documentation](http://localhost:8080/docs), [machine-readable API](http://localhost:8080/openapi.json) |
| Live ROS 2 | [Message definitions](../shared/maritime_interfaces/msg), [topic allowlist and rates](../shared/link/protocol.py) |
| Survey data | [Full JSON schema](../drone/maritime_perception/schemas/track_report_v1.schema.json), [valid synthetic example](../gcs/tests/fixtures/drone-track-report-v1-synthetic.json) |
| Extension examples | [Loopback and retry tests](../tests/test_survey_link.py), [ROS publishers and receiver](../tests/test_survey_ros.py) |

## Try a report without hardware or ROS

Run from the repository root. Use one gateway and one GCS worker per storage root.
The following demo uses a synthetic report, loopback HTTP and an ephemeral token.
Keep tokens and private keys outside the checkout and browser.

```bash
uv venv --python 3.12 .venv-link
uv pip install --python .venv-link/bin/python -r gcs/requirements.txt -r drone/requirements.txt
umask 077
export MARITIME_TOKEN_FILE="$(mktemp)"
openssl rand -hex 32 > "$MARITIME_TOKEN_FILE"
export MARITIME_DRONE_URL=http://127.0.0.1:8092
export MARITIME_RUNS="$PWD/log/runs"
export GCS_DATA="$PWD/simulation/logs/gcs-link-demo"
export GCS_STATIC="$PWD/gcs/frontend/dist"
mkdir -p "$GCS_DATA"
(cd gcs/frontend && npm ci && npm run build)
uv run --no-project --python .venv-link/bin/python python -m drone.link \
  --token-file "$MARITIME_TOKEN_FILE" --http-only \
  --report gcs/tests/fixtures/drone-track-report-v1-synthetic.json &
gateway=$!
uv run --no-project --python .venv-link/bin/python python -m uvicorn gcs.app.main:app \
  --host 127.0.0.1 --port 8080
# After stopping uvicorn, stop the background launcher and check its child has exited.
kill "$gateway"
```

Open [the GCS](http://localhost:8080) and expand **Map → Drone survey**.
Check the saved revision and acknowledgement. **Open for review** uses the existing
course importer. Arrival never changes a planner session. Opening a new report
replaces the selected course after confirmation. Save existing work first.
The v1 report remains ineligible for field approval, upload and start.

## Run over ROS 2 and the router

Build the same message package on both hosts. Use the ROS system interpreter
compatible with that host. Jazzy on desktop is the tested configuration.
The Jetson Humble combination still requires verification. For the GCS host
receiver, the command below needs ROS and the generated types only. The GCS
container remains independent of ROS.

```bash
source /opt/ros/jazzy/setup.bash
uv venv --python /usr/bin/python3 --system-site-packages .venv-link-ros
uv pip install --python .venv-link-ros/bin/python -r drone/requirements.txt
colcon --log-base log/runs/build/log build --base-paths shared/maritime_interfaces \
  --build-base log/runs/build/work --install-base log/runs/build/install
source log/runs/build/install/setup.bash
export MARITIME_SOURCE_REVISION="$(git rev-parse HEAD)"
```

Use a private LAN. Configure name resolution or reserved addresses. The drone
certificate must cover the exact hostname or IP in the GCS URL. Provision a shared
random token file, the signing CA on the GCS and the certificate chain and private
key on the drone. Keep the GCS browser backend on loopback. The drone accepts
plain HTTP only on 127.0.0.1. The LAN ROS traffic is separate from TLS and has
no application authentication. Domain separation limits accidental discovery.
Use network filtering or DDS security for access control. Restrict the existing
boat command port to the GCS. Keep local sensor discovery off the router using
host or middleware rules that still permit LAN domain 42 between the gateways.

On the drone, match ROS_DOMAIN_ID to the local perception and MAVROS nodes.
Choose a different number for the LAN. The example local domain is 17.

```bash
export ROS_DOMAIN_ID=17
uv run --no-project --python .venv-link-ros/bin/python python -m drone.link \
  --domain 42 --host 192.168.50.30 --port 8092 --bag --preview \
  --cert "$HOME/.config/maritime/drone.pem" --key "$HOME/.config/maritime/drone.key" \
  --token-file "$HOME/.config/maritime/token"
```

On the GCS host, start the receiver in one terminal. In another terminal start
the GCS with the optional Compose overlay. The config folder should contain
only the readable files `token` and `ca.pem`. The receiver and GCS share the
same host `log/runs/` directory.

```bash
uv run --no-project --python .venv-link-ros/bin/python python -m gcs.receive --domain 42
# Another terminal from the repository root
export MARITIME_DRONE_URL=https://192.168.50.30:8092
export MARITIME_LINK_CONFIG="$HOME/.config/maritime/gcs"
make -C gcs DRONE=1 build
make -C gcs DRONE=1 run
# After use
make -C gcs DRONE=1 down
```

For a native GCS, set `MARITIME_CA` and `MARITIME_TOKEN_FILE` to those file paths
and use the uvicorn command above. Omit `MARITIME_DRONE_URL` to disable the link.
Set `MARITIME_RUNS` on the backend and pass matching `--root` to the receiver
if relocating logs. A drone can use a different local root. For an isolated
bench test on one machine, set `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` in
both terminals, use the loopback token setup and omit drone TLS flags.

## Control flow and REST API

Use the GCS API for applications on shore. All POST bodies are JSON. The
server authenticates to the drone over HTTPS with `Authorization: Bearer <token>`.
No client-supplied destination, arbitrary shell command or publisher name is accepted.

| Local GCS request | Behavior |
|---|---|
| GET /api/drone/status | Returns enabled, connected, status, error, live samples keyed by device/topic, and stored reports. Disabled returns only enabled=false. |
| POST /api/drone/runs | Creates a UTC run ID with a random suffix. Distribute it to any optional boat recorder. |
| POST /api/drone/commands | Forwards one recording command. Returns the applied request, phase, revision and UTC receipt time. |
| POST /api/drone/sync | Reconciles the complete remote catalog, including previous receipts. Inspect per-item errors. |
| GET /api/drone/reports/{transfer_id} | Returns a locally stored, hash-checked original document, including while the drone is offline. |

Example for an existing GCS. Use a new request ID for every deliberate action.
Retain the exact body on timeout and retry with the same ID. A repeated ID
with changed data conflicts. Identifiers start with an ASCII letter or digit
and allow letters, digits, dots, underscores and hyphens. Run IDs allow 64
characters. Survey and request IDs allow 96.

```bash
base=http://127.0.0.1:8080/api/drone
run=$(curl -fsS -X POST "$base/runs" | jq -r .run_id)
curl -fsS "$base/commands" --json "{
  \"action\":\"start\", \"request_id\":\"$run-start\", \"run_id\":\"$run\",
  \"survey_id\":\"synthetic_analytic\", \"profile\":\"competition\", \"record_sensors\":false}"
curl -fsS "$base/status" | jq .status
```

1. **start** requires a fresh run/survey pair. Default profile is competition.
   `record_sensors` defaults to the local `--bag` option. Remote requests cannot
   enable unsupported local capabilities. A start receipt confirms survey state.
   Check `bag_running`, faults and recording output independently.
2. **configure** changes `profile` to competition or debug for the active pair.
   **cancel** closes collection without producing a final report.
3. **finish** freezes the last nonempty accepted report. Stop producing updates,
   check the observed revision and send it as `expected_revision` to detect races.
   The UI uses this precondition. Multiple surveys can share a run via the API.
   Each UI start creates a new run. Use a unique survey ID in the upstream
   producer for each live survey to avoid accepting delayed data from another flight.
4. For disconnected collection use `--offline-survey SURVEY_ID`. The gateway creates
   a run and can be finished via the API after reconnect. An interrupted
   collecting session resumes from the same storage root on ordinary restart.
   Start the gateway without another offline start argument when resuming.

The remote API exposes GET /v1/status, POST /v1/commands, GET /v1/reports,
GET /v1/reports/{transfer_id} and POST /v1/ack. Command bodies are limited to
64 KiB. Errors use 401 for authentication, 409 for conflicts and 413 for invalid
length. GCS input validation may also return 422. Treat failed requests and
timeouts as unknown outcomes until reconciled.

The GCS polls once per second and retries failures with backoff up to 15 seconds.
A final transfer is a gzip file with at most 8 MiB of uncompressed JSON. SHA-256
and size cover the exact uncompressed bytes. Transfer identity also includes
run, survey and revision. Replaying identical content on a second run keeps two
receipts. The GCS validates the existing report contract and geometry before
atomic storage and acknowledgement. Identical retries are safe. Conflicting
or older revisions cannot overwrite an accepted file. Failed deliveries remain
pending. A storage receipt conveys no operator decision or control authority.

## ROS publisher contracts

On the **local drone domain** publish the existing full `maritime.track_report`
as `std_msgs/msg/String` JSON on `/drone/perception/report`. Match the active survey
ID. Increase revision monotonically, preserve source and origin, and keep the
source clock. The local `/drone/link/survey_state` String delivers run_id,
survey_id, phase, profile, revision and record_sensors at 1 Hz, reliable and
transient local. The gateway consumes existing reports. The perception team's
capture, inference, completeness decision and flight controller remain independent.

| Optional local input | Data |
|---|---|
| /mavros/global_position/global | NavSatFix with valid status. GPS degrees and source stamp in ns. |
| /drone/link/status | String JSON object for optional battery or system status fields |
| /drone/link/progress | String JSON object for coverage, passes or other survey progress |
| /drone/link/diagnostics | String JSON object for debug diagnostics |
| /drone/link/alerts | Reliable String JSON object for urgent events in either profile |
| /camera/preview/image | Existing BGR8 preview, reduced to at most 480 px wide and JPEG encoded |
| /drone/link/preview | Optional alternative CompressedImage JPEG up to 90,000 bytes |

Local status, progress, diagnostics and alerts accept up to 3,072 encoded bytes.
Publish progress reliable and transient local, alerts reliable, and other
inputs best effort or reliable. Enable preview explicitly with `--preview` and
debug together. No preview or debug subscription is needed by the planner.

On the **LAN domain**, only the following application topics are exported.
Objects use SurveySnapshot. Other samples use LinkSample with run_id, survey_id,
sequence, sent_at and payload_json. The receiver decodes payload_json into
`payload`, adds received_s and flags samples stale after four seconds. API
connectivity expires after five seconds. Check source times separately.

| Topic | Competition Hz | Debug Hz | Payload |
|---|---:|---:|---|
| /drone/heartbeat | 1 | 1 | Profile, degraded mode, drop counter, serialized ROS payload bit rate |
| /drone/status | 1 | 2 | Recording state, free bytes, faults and optional telemetry |
| /drone/position | 2 | 5 | GPS and source stamp |
| /drone/survey/progress | 1 | 2 | Phase, revision, input age and optional coverage |
| /drone/survey/objects | 1 | 2 | Full preview of up to 128 tracks during collection |
| /drone/survey/events | On change | On change | Command receipts |
| /drone/alerts | On change | On change | Team-defined critical event |
| /drone/perception/diagnostics | Off | 2 | Team-defined diagnostic object |
| /drone/camera/preview | Off | 1 | Base64 JPEG in jpeg |
| /boat/heartbeat | 1 | 1 | Optional team-defined object |
| /boat/diagnostics | Critical only, up to 1 | 2 | Optional team-defined object |

Snapshot tracks carry WGS84 float64 degrees, IDs, count, source timestamps,
association and estimate status, and unvalidated 95% ellipse semi-axes in metres.
Angles are radians counterclockwise from east. Ignore angle when has_angle is
false. Repeated snapshots can have fresh delivery time and old observations.
Display them as previews only. The full report retains covariance and provenance.

Use `shared.link.ros.qos(topic_suffix)`. Progress uses reliable transient local
depth 1. Events and alerts use reliable volatile depth 10. Other streams use
best effort volatile depth 1. A one-second token bucket limits the drone's
serialized ROS payload to 250 kbps or 2 Mbps and reserves 20% for higher
priority traffic. After three seconds without a matched heartbeat subscriber,
preview and debug exports stop and map rate drops to 0.5 Hz. This detects
subscriber loss. It cannot measure RF quality. HTTP transfers, other devices,
DDS overhead and retransmissions are outside the budget. Measure total traffic
on the actual router before choosing field thresholds.

## Boat and team extensions

Use a dedicated LAN node outside the mission worker. The optional helper below
records every supplied payload locally and returns whether it published it.
No new boat process starts by default. Choose your own payload keys and units.
Keep individual objects below 4,096 encoded bytes. Use existing HTTP for
commands and MAVLink for passive boat position. Do not infer boat readiness
from these heartbeats.

```python
from shared.link.ros import BoatPublisher

boat = BoatPublisher(lan_node, run_id, "log/runs", profile="competition")
boat.publish("heartbeat", {"version": 1, "mission_id": mission_id})
boat.publish("diagnostics", {"version": 1, "reason": "example"}, critical=True)
```

For independent logs call `shared.link.protocol.session(root, device, run_id)`
and `append(folder / "events.jsonl", payload)`. Keep run_id, survey_id and
mission_id distinct. The optional hooks leave boat journal and operator export
policies to the owning teams.

## Storage and verification

Each device stores its own files under `log/runs/<run_id>/<device>/`. Copy the
device folders together after the run if needed. Automatic synchronization
covers final survey reports only. Do not put the live recording root on Wi-Fi.

- Every device folder has a manifest. Set MARITIME_SOURCE_REVISION and
  MARITIME_CLOCK_STATUS externally after checking the host. Unknown values
  stay unknown. Keep clocks synchronized and preserve sensor capture epochs.
- Drone surveys store reports.jsonl, latest.json, events.jsonl, summary.json
  and immutable report.json under surveys/<survey_id>/. With --bag, rosbag2
  records the 13 configured camera/MAVROS topics plus the report topic in
  timestamped segments. Check recorder.log, disk, image counts and gaps.
  Start checks for 256 MiB free. Size storage for the whole run separately.
- GCS stores commands.jsonl, network.jsonl and received_surveys/<survey_id>/<revision>/report.json.
  BoatPublisher writes telemetry.jsonl. Keep .drone.json, .inbox.json and .live/
  under the root for recovery. Do not commit runtime logs or secrets.

Run the following after building the interfaces in a ROS shell with the
test domains 81–83 free. The native test publishes synthetic measurements
and exercises an isolated bag recorder. It does not operate a vehicle.

```bash
uv pip install --python .venv-link-ros/bin/python -r gcs/requirements.txt -r gcs/requirements-test.txt pytest
ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST MARITIME_TEST_ROS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  uv run --no-project --python .venv-link-ros/bin/python python -m pytest -q tests
```

Loopback validation does not establish field Wi-Fi range, radio independence,
real camera throughput, physical GPS accuracy or competition eligibility.
