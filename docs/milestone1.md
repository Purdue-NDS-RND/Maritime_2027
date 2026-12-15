# Milestone 1: camera-free slalom through the web GCS

Status: complete for the selected simulator acceptance on 2026-10-28. Three
consecutive browser-started full slaloms passed at a commanded 2.0 m/s target
with frozen scene, map, mission, profile and settings. Minimum independent
whole-hull clearance was 1.26091 m; all passage/side/stern, contact and finish
checks passed. GCS backend loss/reconnect also passed during the third run.
This establishes simulator acceptance; physical-boat performance is unverified.
See [recorded results](#recorded-simulator-results) below and
[boat execution](boat_execution.md) for interfaces and fault behavior.

Armed Loiter uploads and flight modes (2026-11-10, feature branch): the header
now provides a Rover mode dropdown and explicit Set mode, with actual mode and
heartbeat-confirmed operation results. Upload/readback and explicit Start accept
an armed boat in LOITER; disarmed upload outside AUTO remains available. Upload
preserves arming and the Loiter target. AUTO uses the reviewed Start path;
other mode changes cancel older commands and require fresh upload/start.
Normal completion verifies finish settling in HOLD and then confirms LOITER.
Stop remains priority HOLD; Disarm still requires HOLD and low reported speed.
Returns use the same armed-Loiter/disarmed upload choice after review/approval.

All **175 GCS tests** and **37 boat tests** pass, including ROS construction,
armed Loiter upload/start without arm/disarm commands, takeover during transfer,
readback/speed failures, unconfirmed mode rejection, command cancellation and
return replacement. Frontend readiness/render checks, production build and
separately tagged boat/GCS review image builds pass; all 37 boat tests also pass
from the packaged image without source overlays. An isolated instance of the
retained Rover SITL firmware, using its builtin
motorboat model plus standard Rover calibration defaults and the unchanged
project parameter file, completed two 6 m supplied missions: the second was
uploaded/read back and explicitly started while remaining armed in LOITER.
Both verified finish settling and ended armed in LOITER; Manual/Loiter switching
and final HOLD/disarm cleanup were confirmed. No force-arm or disabled checks
were used. Chrome loaded the full 23-buoy/6-prop map in the isolated 8088 synthetic
preview and verified Manual → Loiter selection and confirmed results.

Revalidation on the same branch found and fixed an upload-authority edge case:
re-selecting current LOITER now preserves the uploaded mission/Start authority;
requesting a different mode after upload clears GCS approval and requires a new
Validate/Approve/Upload identity, avoiding replay of a historical upload receipt.
Both regression tests failed before the fix and pass afterward. The fresh full
175-test GCS suite, packaged 37-test boat suite, frontend checks/build, separate
review image builds, Python compilation and whitespace checks pass.

A fresh real boat HTTP server/serialized command queue against isolated Rover
SITL completed two 6 m missions, including armed LOITER replacement upload/start
without any arm/disarm command in the second cycle. Armed HOLD upload was refused;
re-selecting LOITER after upload preserved Start and its target, with 0.0131 m
reported GPS drift over a one-second wait. Manual/LOITER mode confirmations and
final HOLD/disarm cleanup passed. Chrome on the synthetic 8088 preview exercised
full-map manual generation, validation, approval and armed upload; same-mode
selection kept Start enabled, different-mode selection cleared approval, and
Validate/Approve/new Upload restored Start. No Start was sent by that browser.
Fresh evidence uses `recheck-*` under the same ignored evidence directory.

These are protocol, builtin-SITL movement and browser checks, not a new Gazebo
full-course/hull-clearance acceptance or physical station-keeping qualification.
Loiter permits drift inside its configured radius and propulsion outside it;
no radius or firmware tuning was changed. Armed Start enters AUTO before the
immediately following speed acknowledgement, so initial navigation can use the
firmware's initial waypoint speed briefly. Normal runtime containers were retained;
rebuild/restart both boat and GCS to deploy this branch. Evidence is under ignored
`simulation/logs/loiter-upload/`; commands and operating limits are maintained in
the [GCS guide](../gcs/README.md#boat-controls-and-return-now) and
[boat execution reference](boat_execution.md).

Manual field-map capture (2026-11-10): the standalone Linux Python helper
`gcs/scripts/record_buoys.py` records a selected color and fresh boat GPS position
on Space into an importable simple points JSON. It reuses `GET /api/telemetry`,
requires a fresh 3D-or-better fix, saves each capture atomically, resumes existing
files and limits undo to this invocation. No vehicle commands or planner changes
are made. Six focused tests cover quality/freshness rejection, full 29-object
map append/import, failed/external writes, writer exclusion, resume/undo and real
pseudo-terminal Space/color/undo interaction with a synthetic HTTP source,
including GPS and HTTP failures. Python compilation and whitespace checks pass.
These are helper/file/protocol checks; outdoor GPS/radio operation and
antenna-to-buoy offset accuracy remain unverified. Commands and review limits are
in the [field capture guide](../gcs/README.md#capture-a-field-buoy-map-with-space).

Field connection configuration (2026-11-09) adds a startup-selected Jetson
HTTP URL, boat IPv4 bind interface/port, serial baud/device overrides and
separate mission/telemetry connection diagnostics. RFD remains passive map
telemetry; mission commands/status use private Wi-Fi/Ethernet to the boat app.
Loopback simulator defaults and boat command ownership are retained. See the
[GCS field guide](../gcs/README.md#field-connections-rfd-telemetry-and-jetson-mission-api).

All 134 GCS tests and 26 boat tests passed, plus frontend workflow/render checks,
the production frontend/image builds, isolated packaged-image startup,
Compose default/serial configuration, Python
compilation and whitespace checks. An additional ROS wiring check verified
explicit baud and HTTP interface settings. An isolated real HTTP server and
pseudo-terminal MAVLink stream demonstrated independent API/telemetry loss and
recovery, plus import of the full 23-buoy/6-prop competition map. Its request
audit contained only boat status GETs, with no vehicle commands. Raw evidence is
under ignored `simulation/logs/deployment-connections/` in the main workspace.
Browser automation had no available browser, so live visual/layout validation
remains outstanding. These are configuration/protocol checks; physical RFD,
network coverage, Jetson deployment and real-boat behavior remain unverified.

Main-workspace review (2026-11-09): the connection branch now includes GPS
planner commit `8af16aa`, including the separate Gate/Slalom changes, through
merge `417b8a0`. Revalidation passed all 137 GCS and 26 boat tests, frontend
workflow/render checks and build, default/serial Compose settings, Python/Bash
checks and the separate production image build. The isolated 8086 review demo
uses synthetic serial telemetry and a status-only mock boat API; it is not the
live simulator/boat connection. Its HTTP/serial checks cover independent link
loss/recovery and full 29-object map import without vehicle commands. Browser
automation remains unavailable. Evidence is in the same log directory under
`workspace-review/`. GPS planner and the normal runtime remain unchanged pending
operator review; no deployment-connection merge into GPS planner is recorded.

The subsequent Chrome check exposed a blank preview: its browser origin was
8086 while the backend still allowed only 8080, rejecting module/style requests
with 403. Recreating only the review container with
`GCS_ORIGIN=http://localhost:8086` restored the page. Compose now forwards that
setting and the GCS guide documents alternate-port setup. Browser-origin asset
requests return 200 while an unrelated origin remains rejected with 403.
Chrome loaded the full 23-buoy/6-prop map and displayed the run builder; no
approval/upload/start occurred. This supersedes the unavailable-browser limit
for the initial map-loading check only. Physical acceptance remains open.

Editable browser connections (2026-11-09) add a **Connections** dialog with
Simulator/Field profiles, status-only API testing, visible saved-versus-active
settings, container-visible serial discovery and live passive-reader replacement.
Only connection settings/selection persist atomically in `/data/connections.json`;
new pages/restarts still have empty maps, runs, approvals and return targets.
Invalid saved settings require explicit recovery without opening another target.
Mission-target changes expire every tab's planning/mission authority; telemetry
changes retain it. Fresh old-boat status must be disarmed/stopped/outside AUTO,
otherwise switching is blocked or requires explicit unknown-state acknowledgment
when freshness is unavailable. Commands in flight, queued or unresolved block
Apply. Read-only boat operation summaries support lost-receipt reconciliation
across GCS restarts. Target generations isolate late responses and operation IDs.
Fresh identity mismatches block Upload/Start; passive-link absence alone does not.

All **164 GCS tests** and **27 boat tests** pass, including profile/restart
persistence, corrupt files, failed atomic writes, concurrent edits, safety gates,
command/apply races, unknown outcomes, late operation isolation, occupied ports,
real UDP/pseudo-terminal serial switching, disconnect/replug, cache clearing
before shutdown and replacement-reader following by an existing stream. Frontend
request/readiness/render checks, production frontend/full-image builds, Python
compilation, whitespace and default/serial GCS/boat Compose checks pass.

Chrome on the explicitly labeled **isolated localhost:8087 review demo** loaded
the full 23-buoy/6-prop map and exercised editing, Test API, save without apply,
Cancel, two-tab revision conflicts, all-tab target invalidation, identity mismatch,
telemetry-only map retention, missing-device/permission guidance, UDP/serial
reconnect and independent API/telemetry loss/recovery. Restart retained active
profiles while reopening empty planning. The final packaged demo has matched,
live synthetic vehicle-2 links and no Chrome console errors. Asset requests with
its exact 8087 origin return 200; an unrelated origin returns 403. The HTTP audit
contains only status GETs and passive UDP/serial probes recorded no transmissions.

The separately tagged `maritime-gcs:editable-connections-review` image/container
and its private mock boats are available for operator review. The normal 8080
GCS, boat, simulator and earlier 8086 preview were retained. Source integration
into GPS planner does not deploy the normal runtime. These are
software/protocol/browser checks; physical RFD, USB hotplug through real Docker
device mappings, Jetson compatibility, radio/network performance and real-boat
acceptance remain unverified. Raw evidence is under ignored
`simulation/logs/deployment-connections/`: `editable-backend-final.log`,
`editable-profile-tests.log`, `editable-boat-final.log`,
`editable-frontend-final.log`, `editable-image-build.log`,
`editable-origin-audit.json`, `editable-request-audit.json`,
`editable-demo-final-state.json`, `editable-final-dom.txt` and
`editable-connections.jpg`.

Read this alongside the [system design](design.md). This document defines the
current first milestone and supersedes the earlier plan to defer the custom
GCS until after boat-only development. Boat-only testing remains the first
implementation step and must remain possible without the GCS or drone.

## Outcome

Start the retained slalom simulation, import the true buoy locations into a
minimal web GCS, manually prepare and approve a GPS route, send it to the boat
application, and have ArduPilot execute it without boat-camera input. Observe
progress and independently verify correct passage and clearance.

Simulator truth substitutes for the drone's object map in this milestone.
Automatic route generation comes after this milestone; initially the operator
places and edits waypoints in the GCS.

## Scope and boundaries

- Use the existing fixed slalom scene in calm water. It contains entrance and
  exit gates and four alternating red/green turn buoys. Its dimensions are
  provisional simulator geometry, not official competition dimensions.
- The GCS is a browser application, with React and FastAPI as the provisional
  stack. Keep the interface limited to map import, route preparation, mission
  approval/upload/start, and boat progress.
- Mission speed and minimum clearance are configurable. Reject routes that
  fail the selected clearance check; do not silently shrink the margin.
- The boat application coordinates the mission and communicates with ArduPilot.
  ArduPilot follows the uploaded waypoint mission. The GCS does not bypass the
  boat application to control the Pixhawk.
- Simulation, boat and GCS remain separate application runtimes. Use ROS 2
  within the boat application. Do not restore the removed adapter or make
  cameras, MAVROS, Nav2, onboard mapping or continuous replanning prerequisites.
- Development transport is loopback HTTP from GCS to the boat (8091), with
  ROS 2 retained inside the boat app. The GCS serves React/Leaflet and FastAPI
  together on desktop localhost:8080. A subsequent live-position update adds
  passive MAVLink map telemetry, independently of mission HTTP, with UDP/serial
  configuration and an oriented boat marker. See [live position](../gcs/README.md#live-map-telemetry).
  Physical radio operation and mission networking remain unverified.

## End-to-end flow

1. Start the simulator with `WATER=calm SCENARIO=slalom make -C simulation run`.
   Record the resolved scene and run identity for later evaluation.
2. A simulation-only export tool obtains the resolved buoy positions and types
   and produces an object map with GPS coordinates for GCS import. Use the
   resolved scene rather than assuming an arbitrary source file matches the
   running world. The current scene renderer already records local model
   positions in a generated manifest; export and multi-position geographic alignment
   are implemented and have live evidence in the recorded results below.
3. Verify the local-world-to-GPS conversion against ArduPilot's geographic
   reference and the simulator's axes. Check more than a single origin point:
   scale, direction and heading errors must not create a plausible-looking but
   misplaced map. Do not assume local X is north or east without verification.
4. Import the map into the GCS and display labeled buoys and the boat's reported
   position. Object coordinates describe buoy locations, not boat waypoints.
5. The operator identifies the gates and passing order/sides, places and edits
   route waypoints, and selects speed, clearance and a finish area. Show the
   route and clearance margins and rerun checks after edits.
6. The operator approves the route. The GCS sends the complete mission to the
   boat application, which uploads it to ArduPilot and confirms acceptance
   before execution. Approval freezes the complete inputs; Upload and Start are
   separate operator actions. Each returns a boat operation ID whose confirmed
   result is distinct from transmission receipt.
7. ArduPilot executes the route. The boat reports mission progress and vehicle
   status to the GCS. The boat needs neither simulator object truth nor
   continuing movement commands from the GCS.
8. After clearing the exit gate, the boat stops in the designated finish area
   and waits for the operator. Verify the actual ArduPilot stopping behavior;
   do not assume station keeping or automatically return to the dock.
9. An independent simulation evaluator records the actual trajectory, passage
   order, buoy contacts and minimum whole-hull clearance.

## Implementation order

- [x] Establish a boat-only execution path for a manually supplied GPS mission,
  including upload acceptance, start, progress and completion. Keep this path
  usable independently of the web GCS. The first open-water example passed;
  this is not gate/slalom or whole-hull acceptance. See [runtime evidence](boat_execution.md#runtime-evidence).
- [x] Export the resolved simulator object map and verify its GPS alignment.
  Four live positions/two headings passed; maximum error 0.015 m.
- [x] Build the minimal GCS map view and manual waypoint editor, configurable
  speed/clearance, and route clearance checks.
- [x] Connect GCS mission approval/upload/start and progress reporting through
  the boat application.
- [x] Demonstrate simple gate passage before attempting the complete slalom.
  A live browser mission passed at 0.5 m/s with independent whole-hull evaluation;
  backend loss did not interrupt execution and reconnect did not restart it.
- [x] Evaluate the full slalom, repeat the run, and record measured results.
  Three consecutive frozen 2.0 m/s target passes are recorded below.

These are steps within one milestone, not additional applications or services.
Implement only the definitions and interfaces needed for these steps.

## Acceptance

The milestone is complete only when the end-to-end run demonstrates:

- The imported buoy map agrees with the running scene and ArduPilot's GPS
  frame within an explicitly selected conversion tolerance.
- A route can be manually prepared, edited, checked and approved in the GCS;
  a route that violates the selected clearance is rejected.
- The boat receives the complete approved mission, confirms ArduPilot upload
  acceptance, and provides meaningful execution progress and final status.
- The entire hull passes both gates in order, takes the intended side of each
  turn buoy, makes no buoy contact, and maintains the selected minimum clearance
  along the executed trajectory, including turns and stern passage.
- The boat reaches the finish area and stops within agreed position/speed
  tolerances, without automatically proceeding elsewhere.
- Execution uses no camera input or simulator-truth subscriptions in the boat
  application. Simulator truth is confined to map export and evaluation tools;
  the GCS consumes the exported map, not a live truth-based steering feed.
- After upload/start, losing the GCS connection alone does not stop or redirect
  the mission. Preserve a manual takeover/stop path for testing; this does not
  establish acceptance of physical RC hardware.
- The result is repeatable with the same recorded scene, mission and settings.

The approved acceptance settings are:

| Criterion | Required value |
| --- | --- |
| Mission speed target | 2.0 m/s |
| Minimum complete-footprint to buoy-collision clearance | 0.25 m |
| Coordinate conversion/alignment error against truth | At most 0.10 m |
| Finish position error from selected centre | At most 1.0 m |
| Finish speed and settling | At most 0.2 m/s continuously for 5 s |
| Full-course execution timeout | 300 s |
| Repeatability | Three consecutive full passes with frozen inputs/settings |

Develop at 0.5, 1.0 and 1.5 m/s before attempting 2.0 m/s. Lower-speed
success does not complete this milestone. Report actual speed, elapsed course
time and tracking error separately from the commanded speed. Record the
conservative collision-mesh footprint, settings and empirical positioning/
tracking allowance (including an additional 0.10 m reserve).
Measure actual passage independently of ArduPilot waypoint-reached events;
waypoint acceptance or a healthy container alone does not prove completion.

Keep the input map, approved mission, configuration, reported progress and
evaluation results together under ignored `simulation/logs/`. Document exact
reproduction settings, outcomes and limitations in this document; keep raw
per-run evidence in the ignored logs rather than creating task handoffs.

## Deferred work and limits

The separate 2026-11-04 drone portable milestone now supplies a tested synthetic
pixel/state-to-GPS demonstration with uncertainty and identities; see
[drone commands](../drone/README.md). It does not change this historical boat milestone,
its perfect simulator-map assumption or its acceptance results. No boat motion/simulator
trial was rerun for the drone implementation. Real sensing and GCS map import remain open.
Portable evidence: 74 drone tests and 11 unchanged GCS workspace tests passed; both
demonstrations and independent recorded replay ran. Three same-class identities persisted
with zero synthetic identity errors, and configured shared GNSS variance was retained.
Python package build/install and a packaged analytic demo passed. ROS/Docker/Jetson,
trained inference and physical acceptance were not exercised.

The separate 2026-11-08 IMU review/integration adds lossless IMU recording, an exact-time
navigation bridge and replay support on the same drone branch. All 104 drone tests pass
(30 new IMU cases); analytic heading/ENU projection and shared-error retention are checked.
Both synthetic demos remain passing. ROS lifecycle/QoS is checked with structural doubles,
not a live DDS/MAVROS/FCU connection. Real heading, clocks, position/height and joint error
models are still required. This does not change or rerun boat motion/simulator acceptance.

No drone application, detection model, geolocation from images, marker landing,
automatic route generation, Evade detector strategy, stitched aerial imagery,
or other competition task mechanisms are required here.

The 2026-11-08 camera extension adds configurable Arducam/Argus image capture,
historical CUASC intrinsics, consistent raw/rectified/resize geometry, recording and
optional ROS publication. Validation: 147 drone tests (43 new camera cases) and 11 GCS
workspace tests pass. Camera/GStreamer/ROS behavior uses structural doubles; real GI,
Argus/Jetson, lens/mode calibration and exposure/rolling-shutter timing remain untested.
This work neither changes boat execution nor repeats the historical simulator trial.

The subsequent asynchronous bench harness and completion-plan update add normalized
input buffering, controlled delay/loss replay, ROS test endpoints and a bag audit.
Validation: 160 drone tests and 11 GCS workspace tests pass. The normal analytic arrival
test produced 4 reports/12 observations; complete state loss produced zero observations.
Native ROS/bag tests and physical sensing remain unexecuted; boat acceptance is unchanged.

The Python 3.10 host install blocker is corrected with version-selected dependency
pins and portable timestamp/checksum handling. Both Python 3.10 and 3.12 pass 161
drone tests; 11 GCS workspace tests pass on 3.10. Analytic/delay/loss and camera dry-run
checks pass; ARM64 binary-wheel resolution succeeds. Native ROS/GI/Argus/Jetson
execution remains unverified. The higher-Python pins and boat behavior are preserved.

This uses a perfect simulator map and does not establish camera-free feasibility
on the real boat. Subsequent experiments introduce survey/GPS errors and buoy
movement, evaluate clearance limits, and compare with physical route following.
The retained BlueBoat dynamics are not calibrated competition-boat dynamics.

## Implementation and reproduction

### Current mission workflow

Boat/GCS mission authorization no longer requires navigation profiles, geometry
hashes, calibrated speed/turn envelopes or active gain readback. GCS speed and
total point-to-buoy-surface clearance buffer are operator settings. No hidden hull
or tracking allowance is added. ArduPilot tuning is separate simulator/vehicle
configuration; simulation experiment tools live under `simulation/scripts/`.
Fresh telemetry, explicit approval, upload/readback, speed acknowledgement before
arming, STOP/takeover and finish checks remain. Existing profile-based drafts
retain their route with a backup, but require a new total buffer and reapproval.

The results below predate this simplification and remain historical evidence for
the recorded frozen settings. They do not validate arbitrary speeds/buffers or
establish a new full-course acceptance for the changed application workflow.
See the [GCS guide](../gcs/README.md) for current operation.

Simplification validation: 23 boat, 27 GCS and 4 relocated simulation-profile
tests passed; boat/GCS images and React built; simulator static/Compose/SDF checks
passed. Live Chrome confirmed the profile selector was removed and the retained
seven-waypoint draft requires a new total buffer and reapproval. Rebuilt boat/GCS
services started; the simulator was stopped, so no new motion/slalom run was
performed. Runtime build/test logs are `simulation/logs/point-buffer-*.log`.

The shared simulator defaults now include the previously measured controller
settings in `simulation/config/blueboat.parm`, used by every world/scenario.
Pivot turns are enabled at 30 degrees with a 60 degrees/s limit. This changes the
simulator's starting configuration; it does not add any boat/GCS tuning dependency
or establish a new full-course run. See the simulator guide for EEPROM precedence.

Shared-default verification: cached rebuild and simulator static/Compose/SDF
checks passed. All 12 configured parameters matched independent readback after
restart in run `20261028T235904-95001`, disarmed at 0.0 m/s. Existing EEPROM was
backed up before startup and the eight tuning settings explicitly saved/read
back; evidence is under `simulation/logs/slalom-defaults-20261028T235627Z/`.
No mission or new movement test was run. The verification simulator was stopped
and the previously running boat service restored. Normal source snapshot creation
also now handles tracked files deleted in an uncommitted working tree.

### Historical acceptance setup

The boat owns serialized HTTP/ROS mission commands and a single MAVLink worker;
see [boat execution](boat_execution.md). The [GCS guide](../gcs/README.md)
documents manual editing, immutable approval, separate Upload/Start and passive
map telemetry. Measured profiles and their source evidence are local files under
`simulation/logs/profiles/`. The maintained simulator-only tuning helper is
`simulation/scripts/profile_settings.py`; a fresh checkout still needs its own
measured settings/evidence to reproduce a characterized controller configuration.

Simulator runs retain immutable resolved worlds, models/meshes, source and image
identities, baseline parameters and per-step physics/contact streams. The map
exporter rejects unsupported transforms/geometry, modified snapshots, mismatched
active images and displaced/missing buoys. Stable physical scene identity is
separate from the per-run snapshot hash. Object marker faces are distinct from
buoy centres.

World X is east, Y is north; heading is 90 degrees minus world yaw. The pinned
bridge reports the IMU-link pose (no mounting translation in this model), not
the inertial centre of mass. Geographic conversion uses the pinned ArduPilot
mean-latitude longitude scaling. Four live positions, three non-collinear
locations and two headings established at most 0.01495 m conversion error;
run `20261028T014500-383985` subsequently measured 0.01472 m.

The independent evaluator projects a conservative collision prism under full
roll/pitch/yaw, including propulsor bounds. Missing pose, height, physics steps
or contact evidence is inconclusive. Buoys are conservative infinite vertical
cylinders. Empty contact arrays count only with a qualified recorder: deliberate
hull-shell contact was recorded outside mission windows. The planned-path
validator uses a full-attitude enclosing sphere of radius 0.76735 m.

To reproduce the accepted profile:

1. Build the current canonical images using each app's `make build`; simulator
   `make build-cached` is an alternative with verified source pins and an existing
   base image, not proof of a clean dependency build.
2. Start a fresh simulator from `simulation/` with
   `MAVLINK_STREAMRATE=20 CAMERAS=off WATER=calm SCENARIO=slalom WIPE_PARAMS=1 make run`.
   Plain `make run` defaults to 4 Hz and does not stage measured gains.
3. With the boat service stopped and disarmed, use simulation-only
   `profile_settings.py apply <profile> --state <new-state-file> --baseline-position-hz 20`
   from the boat image with `simulation/` mounted at `/simulation`. Save original
   parameters before mutation. Use `sim-slalom-2_0-p16-20hz-v2` for the
   recorded tuning configuration. The simulator-only helper verifies gains;
   current boat/GCS operation does not check them.
4. Verify the active scene/image/buoy coordinates and fresh stationary alignment.
   Keep the original multi-position/two-heading conversion proof with the map.
   Import the manually prepared workspace, then explicitly Validate, Approve,
   Upload and Start in the browser. Record operation confirmation separately
   from HTTP receipt. Use fresh session/output identities and preserve journals.
5. Record raw observations and independent evaluation; after completion confirm
   disarm, stop the boat service, and use `profile_settings.py restore <profile> --state <saved-state-file>`
   with the same profile and saved state. Independently verify every original parameter's readback.

Tool ownership and precautions:

- `alignment_probe.py` runs inside the simulator while disarmed with the boat
  stopped. It moves/restores the model; never run during a mission. Use a fresh
  simulator after pose experiments to avoid estimator-convergence artifacts.
  `alignment_report.py` assesses saved SIMSTATE/physics samples.
- Host `export_active.py` needs the active run's alignment report. `make_course.py`
  defines evaluation roles, not waypoints. `evaluate_run.py` needs explicit
  mission start/end simulation times. `plot_evidence.py` needs host Matplotlib.
- `calibrate.py` uses exclusive UDP 14551 ownership with the boat app stopped.
  Use new mission/output identities and active truth recordings, never archived
  run paths. It saves/restores supported waypoint/steering/speed overrides;
  restoration failures block subsequent experiments. Failed calibration is
  rejected by default; `--diagnostic` keeps measurements with
  `calibration_usable: false`. Pre-arm failures must not be bypassed.

## Default competition scene extension

The default simulator course is now `competition`; explicitly select
`SCENARIO=slalom` to reproduce the historical acceptance layout below.
The larger scene adds all reference stations and fixed physical props, exports
version 2 obstacle maps and supports manually authored custom GCS routes.
The GCS validates segments and finish areas against every collision footprint
using the operator's total buffer. Geometry estimates are recorded in
`simulation/scenarios/competition.json` and the scenario guide.

This extension does not transfer the old slalom acceptance to the new course.
Full-course navigation, Identify contact, deployment, detection avoidance, launch,
recovery, docking actions, Receive communication and scoring remain unverified
or deferred. Physical boat/radio performance remains unverified.

Verification on 2026-10-28 (UTC evidence dated 2026-10-29): simulator static,
Compose and Gazebo SDF checks passed, along with 72 simulator container tests
(one automatic-NVIDIA-host test skipped without GPU device passthrough) and
28 GCS container tests. React and GCS builds passed; simulator rebuilds used the
verified pinned dependency cache rather than a clean network dependency build.
Tests cover feet conversion, station/color completeness, deterministic output,
legacy rendering/imports, invalid footprints, version 2 persistence, immutable
export identity and segment/finish rejection at all 29 physical objects.

Runtime `20261029T004128-174602` passed the normal movement/HOLD/RTL/disarm
smoke. A separate browser-approved custom route to world (-5, 0), commanded at
0.5 m/s with a 1.8 m total buffer, uploaded/read back, started and completed with
finish settling and HOLD confirmed; explicit disarm then succeeded. The saved
map/draft survived reload. Full-course GCS orientation, colors, station labels,
Zebra pattern, docks and deployment overlay were visually checked against the
reference. Native Gazebo-window visual comparison was unavailable through the
session's UI tools; its live scene description, complete fixed-object roster,
poses and SDF were checked instead. This is short-route integration evidence,
not independent whole-hull/full-course or competition-task acceptance.

Fresh run `20261029T004835-203334` retained the same physical scene identity.
Its first physics pose was within 0.000001 m of (0, 0), facing west; the spawn
probe measured SITL heading 269.9999975 degrees. Multi-position/two-heading
alignment passed at 0.01585 m maximum position error and below 0.000001 rad
heading error. Active-scene exports included all 23 buoys and six props. Final committed-source
run `20261029T005141-211122` also passed alignment at 0.01572 m, retaining the
same physical scene and exactly matching exported objects, stations and start pose.
Raw evidence is ignored under `simulation/logs/competition-*`, including
`competition-custom-result.json`, alignment reports, live scene description,
container/static/build logs and `competition-gcs-overview.png`; immutable scenes
and per-step truth remain under their run directories. The existing `output/`
and prior GCS/boat data were preserved. Test runtimes were stopped after capture.

## Recorded simulator results

These are historical measurements from 2026-10-28, not a fresh validation run.
Raw files are ignored local artifacts under `simulation/logs/`; another checkout
must generate its own evidence. Current runtime tags are `maritime-sim:latest`,
`maritime-boat:latest` and `maritime-gcs:latest`; historical image identities remain
in each evidence inventory and do not imply those old tags are still installed.

### Development and qualification

Boat-only entrance-gate evaluation passed at 0.5 m/s (1.208 m minimum clearance).
The live browser gate run `20261028T021354-409912` exercised import, drag/exact
edits, save/reload, unsafe-route rejection, approval invalidation, separate
Upload/Start, progress, backend loss/reconnect and explicit disarm. Its
full-attitude re-evaluation (`gcs-gate-prism-*`) passed at 1.06113 m clearance.

Early turn profiles did not fit the fixed gates or failed finish settling;
none authorized a slalom. Failed trials and rejected routes remain under
`simulation/logs/milestone1-followup/` (`turn-both-*`, `open-turn-*`,
`manual-slalom-flat-validation.json`). The flat route missed the conservative
margin by 0.239 m. DataFlash `simulation/logs/state/logs/00000110.BIN` and the
matching MAVProxy log confirmed steering lag/oscillation rather than a map-frame
error. Bounded steering feedforward tuning to 0.8 enabled measured qualification
without changing protected dynamics or default parameters.

The selected 2.0 m/s profile uses steering FF=0.8, speed P=1.6 / I=0.05,
WP_RADIUS=0.2, PIVOT_ANGLE=30, PIVOT_RATE=60, ACCEL=0.5 and JERK=1.
The 2.0 m/s P=1.2 probe's 0.65788 m allowance exceeded the approximately
0.64265 m gate budget and was rejected. P=1.6 measured 0.52157 m in the probe.
The first full-course observation then required increasing the retained allowance
to **0.640 m**, with the separate **0.10 m reserve and 0.25 m clearance** unchanged.
That earlier pass was excluded from the final sequence after the profile change
(`series1-reclassified.json`); measured error was never reduced to admit a route.

| Development stage | Run | Min hull clearance | Elapsed | Actual mean / peak |
| --- | --- | --- | --- | --- |
| Boat-only 0.5 m/s | `20261028T041811-626990` | 1.25485 m | 134.532 s | 0.39805 / 0.68655 m/s |
| Browser 1.0 m/s | `20261028T044511-677325` | 1.24567 m | 86.522 s | 0.62581 / 1.05716 m/s |
| Browser 1.5 m/s | `20261028T045817-704630` | 1.22079 m | 76.459 s | 0.72044 / 1.55506 m/s |

Each passed all six passage/side/stern checks, contacts, clearance and independent
finish settling. Files use `slalom-0.5*`, `gcs-1.0*` and `gcs-1.5*` under the
follow-up directory. A matched DataFlash POS/SIM diagnostic found 26,329 identical
geographic pairs: this simulator uses `AHRS_EKF_TYPE=10` (native state).
Reported-position/latest-physics separations include transport age and do not
measure real GPS error. Existing allowances were retained.

### Final simulator acceptance: three consecutive passes

The final frozen approval is `745d25d7-c924-41f7-bbd1-2399bffb05fe`, revision
`f6bdffc1214d2f2c6c0ea574c1fd720b44e46604e8e2480674562b14d62bace3`.
All three runs used this same manually prepared mission, imported map, physical
scene, collision geometry, measured profile and controller/telemetry settings.
No edits or reapproval occurred between the three runs. The 0.640 m empirical
allowance, separate 0.10 m reserve and required 0.25 m clearance were frozen.

| Repeat | Simulator run | Min hull clearance | Elapsed | Actual mean / peak | Max finish error | Max observed lateral / position separation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `20261028T051356-744247` | 1.26219 m | 74.350 s | 0.73236 / 1.91687 m/s | 0.58532 m | 0.44493 / 0.18986 m |
| 2 | `20261028T051705-753649` | 1.26221 m | 74.337 s | 0.73251 / 1.91685 m/s | 0.58654 m | 0.44666 / 0.16844 m |
| 3 | `20261028T052009-763074` | 1.26091 m | 74.462 s | 0.73127 / 1.91663 m/s | 0.58727 m | 0.44446 / 0.13766 m |

The commanded target was 2.0 m/s; actual mean speed includes deliberate braking,
pivot turns and final stopping. The actual peak was about 1.917 m/s on this
short-leg route. This is target-speed acceptance, not a claim of continuous
2.0 m/s travel. All six passage-order/side/stern checks passed without contacts.
The evaluator processed 74,351 / 74,338 / 74,463 consecutive physics samples,
respectively, including full-attitude conservative collision-prism clearance.
All three independently settled within 1 m and at or below 0.2 m/s for 5 s;
window peak speeds were 0.19975 / 0.19981 / 0.19951 m/s. No evidence was missing.

The lateral and position-separation columns use the recorded 10 Hz HTTP/status
and physics observations; they are separate from every-step clearance checks.
Each run's maximum lateral error plus maximum position separation remained
within the frozen 0.640 m bound. These separations include transport age and do
not establish real GPS error. The initial observed positions differed by at
most 0.0000101 m; initial yaw spread was below 3e-10 rad. Each fresh run's
stationary alignment error was at most 0.00140 m, with the unchanged inherited
full multi-position/two-heading conversion proof. There were no failed full
missions between these three final passes.

During repeat three, the GCS backend container was stopped after waypoint 1
was reached. The live browser correctly showed stale/unavailable telemetry and
disabled Upload/Start. The boat application continued through the remaining
course and independently completed in HOLD while the backend remained stopped.
Restarting the same GCS container reconnected to the completed mission without
restarting it. Browser Disarm then succeeded. The frozen workspace was checked
unchanged after reconnection. This is local process/backend-loss acceptance,
not physical radio-link or RC hardware acceptance.

All three final sessions have confirmed explicit disarm and complete original
parameter restoration/readback. Persistent journals are retained; temporary
runtimes were stopped after evidence capture. Later runtime maintenance removed
obsolete containers. The default parameter file, dynamics, source pins and
MAVLink ports remain unchanged. No boat camera or simulator-truth subscription
was introduced. The boat-only path remains available.

Primary evidence under `simulation/logs/milestone1-followup/`:

- `final-2.0-series2-summary.json`: aggregate results, observed errors, initial
  spread and rollback verification; `three_consecutive_passes: true`.
- `final-2.0-series2-frozen-workspace.json` and `*-input-manifest.json`:
  approved map/mission/profile plus image identities and input hashes.
- `final-2.0-series2-repeatN-observation.jsonl`, `.evaluation.json`,
  `.evaluation.course.json`, `-session.json`, `-settings.json`, `-disarm.json`:
  raw observations, independent checks, journal/run identity and rollback.
- `final-2.0-series2-repeat3-gcs-loss.json`: outage, completion and reconnection.
- `final-2.0-browser-disarmed.png`: live browser after confirmed final disarm.
- Each simulator run directory retains its immutable resolved scene, per-step
  physics/contact stream, frozen-map check and alignment observation.

### Fresh canonical-runtime integration check

A subsequent single integration pass used normal launcher/Compose paths and
canonical image tags in run `20261028T175441-1211274`. Evidence is under
`simulation/logs/canonical-runtime/`. It is separate from three-pass acceptance.
The scene and buoy centres matched the frozen map exactly; fresh stationary
alignment passed, retaining the original multi-position proof. Profile staging,
20 Hz telemetry and geometry identity were explicit as described above.
The seven-waypoint workspace was imported without approval; browser Validate,
Approve, Upload and Start were separate confirmed actions. Approval was
`eff52d5f-39ca-4c99-9bcd-f835396ab011`, with the same revision as the final series.
The oriented map marker and changing heading were observed in Chrome.

Independent evaluation passed with 73,621 contiguous physics samples:
1.26141 m minimum clearance, 73.620 s, 0.73935 / 1.91754 m/s mean/peak speed,
0.56826 m maximum finish error and 0.19969 m/s peak speed during 5 s settling.
The auxiliary HTTP observer exited before HTTP readiness, so this run has no
complete HTTP tracking-error observation. `evaluation-driver.py` derives the
start one second before first 1 cm motion from the alignment-verified stationary
pose; `evaluation-extended-hold.json` also passes with a longer stopped tail.
Contact qualification reuses deliberate-contact proof for the same physical
scene. HOLD, browser disarm and all restored parameter readbacks were confirmed;
the prior GCS workspace was restored. A separate plain launch
`20261028T175956-1230599` confirmed calm/slalom/cameras off at 4 Hz.

Historical verification passed simulator static checks (including 13 menu,
15 evaluator and 6 calibration qualification tests), 26 boat and 25 GCS tests,
normal boat/GCS and React builds, and a simulator cached rebuild after pin checks.
Source/image inventories are `integration-containers.json`, `candidates.json`
and `canonical-images.json`. A fresh network dependency build was not tested.
Earlier run `20261028T014500-383985` passed movement/HOLD/RTL/disarm smoke,
3,499 buoy-facing checks and an isolated real-physics recorder/contact test.

Browser checks also covered same-scene import resets, invalid passage JSON
revoking/blocking approval, and external tile-image failure while draft editing
remained usable (`tiles-blocked-browser.png` in the follow-up directory).
This is resource-load failure, not physical internet-outage acceptance.

Obsolete Docker images/containers were later removed without pruning volumes or
shared build cache; bind-mounted evidence and journals were retained. Cleanup
inventory, exact removed tags and output remain in `canonical-runtime/`
(`removed-image-tags.json`, `image-removal.log`); the legacy container export is
`legacy-gcs-container.tar.gz`. Measured net host space recovered was 7.98 GB,
subject to unrelated host activity. Historical tags/containers are not runtime
dependencies. Physical boat/radio behavior remains unverified.

## GPS assisted planner extension

This subsequent scope adds separate gate/slalom/channel planning, independent
retries and persistent reviewed course roles. It does not change the historical
Milestone 1 acceptance above. Live GPS JSON/CSV imports preserve original values
and corrections separately, use explicit editable size assumptions and never
inherit simulator verification. See the GCS guide for setup and operations.

A* uses required clearance as a hard constraint and preferred clearance as a
reported, locally yielding preference. Each task has confirmed direction,
entry/exit, finish, bounds and ordered roles or channel containment; searches
refine 0.25/0.10/0.05 m and distinguish blocked gate proofs from exhaustion.
Simplified GPS drafts receive full segment/course/finish validation. Manual and
boat-only route interfaces remain available. Map/setup/settings changes and task
switching revoke approval. Upload/start retain actual-position checks.

Automated planner, workspace and API checks and simulator evidence are recorded
under ignored `simulation/logs/gps-planner/`. Browser acceptance is currently
blocked: the computer-use service reports no available browsers/apps. This must
be completed before claiming the requested full setup/edit/retry workflow.
Physical boat/radio, detection avoidance and controller tracking at arbitrary
settings remain unqualified. Final measured task results are recorded below.

### GPS planner simulator results (2026-10-29)

Base run `20261029T182329-8355` executed three consecutive separate missions for
each task using generated drafts from `gps-only-base.json` (only GPS points,
anonymous point IDs and physical radii; no colors, station/start metadata,
alignment or simulator identity). Missions alternate reviewed travel directions
and regenerate from actual stopped starts, with separate approval/upload/start
and confirmed disarm after each. These are independently regenerated missions,
not three repetitions of one frozen approval. Map and task drafts remain saved.
Channel retries start at different safe ends without replaying earlier tasks.

| Task | Independent outcomes | Minimum hull clearance per pass (m) |
| --- | --- | --- |
| Gate | 3 passed | 1.24376 / 1.04769 / 1.01178 |
| Slalom | 3 passed | 0.93195 / 0.65918 / 0.80005 |
| Channel | 3 passed | 0.80380 / 2.04582 / 2.33873 |

All passed contiguous physics-step evidence, ordered/side/stern gate/slalom
checks, full-attitude collision-prism clearance, no contacts, containment inside
operator-selected planning/channel polygons, and independent finish settling
within 1 m at <=0.2 m/s for 5 s. The channel fixture is an operator-bounded polygon
in the slalom scene, not qualification of the competition Evade station or detector
coverage. Contact-recorder qualification reuses the independently verified
same-scene deliberate hull-contact proof; the source/image/scene remain recorded.

Test settings explicitly select 0.5 m/s, 1.5 m required and preferred planned
point buffers and a 0.25 m independent hull-clearance threshold. Defaults remain
0.5 m/s and 1.8 m required; preferred initializes equal to required. The default
1.8 m cannot fit the 3.52 m gate surface opening and is correctly rejected; it
was not reduced by the planner. An initial gate finish disk beside the next
slalom buoy was rejected before upload and moved to clear space without changing
buffers. Actual tracking consumes the chosen allowance; these runs do not prove
that physical or higher-speed error stays inside it. Preferred shortfall and
detector constraints/preferences have automated coverage, not detector runtime
qualification. No controller parameters, dynamics or firmware pins changed.

Verification: 41 GCS/API/planner/workspace/telemetry tests and 16 independent
evaluator tests pass; React and production image `maritime-gcs:gps-planner` build,
Python compilation and simulator static/configuration checks pass. Saved base
routes also pass final-source revalidation. Browser setup/edit/retry acceptance
remains blocked by the unavailable browser surface and is not claimed.

Additional run `20261029T184525-41988` used a 0.5 rad rotated slalom with
alternating 0.05 m lateral perturbations, freshly exported and stripped to GPS
points. The production GCS image generated ten waypoints; all six actual
passages, full-hull clearance, contacts and stopped finish checks passed over
124,438 contiguous physics samples. Minimum hull clearance was **0.91670 m**.
The active recorder was qualified by deliberate disarmed contact after the
mission window, then the original pose was restored. A first normal start was
rejected during gyro/EKF initialization; retry after initialization used normal
pre-arm checks. No force-arm or parameter bypass occurred. Fixture coordinates
use the renderer's six-decimal precision to satisfy strict manifest/SDF equality.
The tracked scene was restored byte-for-byte; temporary runtimes are stopped,
and the original stopped main-checkout simulator container name is restored.

Raw evidence includes task `*-generated.json`, `*-approval.json`,
`*-observation.jsonl`, `*-session.json`, `*-evaluation.json`, operation results,
contact proofs, source/image inventories, build/test logs and both immutable
run directories. `final-source-revalidation.json` checks all ten saved generated
routes. Existing `output/` and the main checkout remain untouched. Full browser
setup/correction/retry acceptance remains outstanding; backend/API tests and
HTTP-driven simulator runs do not substitute for that browser check.

### Full competition map and guided GCS redesign (2026-10-29)

The full competition scene is now the primary development/operator test target;
the eight-buoy map remains regression coverage. The normal GCS uses three panels:
Map → Task setup → Route review. Map inspection is the default click mode,
drawing/editing tools are explicit and cancellable, and advanced controls are
collapsed. The bundled full GPS practice map includes all 23 buoys and six props,
without simulator run/start/alignment requirements or a simulator-verified label.
Normal workspace replacement archives the previous map and drafts first.

Full-map failures were traced to mixed-station suggestions, northbound defaults,
return markers misidentified as slalom turns, and channel/task constraints applied
before entry. Task suggestions now use the available imported task/object labels;
Dodge is westbound and Evade southbound. They remain unconfirmed. Complete
approaches enforce physical clearance and planning bounds; task passage planes
and channel containment activate at the finite entry. Final validation checks
the complete generated route. Precomputed metric obstacle geometry, conservative
bounds and a next-opening heuristic reduce full-map planning work without dropping
obstacles or reducing required clearance. The default 1.8 m gate rejection is
shown as a 3.52 m opening versus 3.60 m needed; no allowance is silently changed.

Run `20261029T225445-98188` executed **one separate generated mission per task**
on the actual full competition scene, through normal GCS/boat APIs, at an
explicitly selected 0.5 m/s and 1.5 m required/preferred test buffer. All three
uploaded/read back, completed in HOLD and explicitly disarmed. Slalom started
from the gate finish, including its return approach to entry; channel started
from the slalom finish without rebuilding the map or replaying prior tasks.

| Task | Independent result | Minimum whole-hull clearance, including props |
| --- | --- | --- |
| Gate | passed | 1.29242 m |
| Slalom / Dodge | passed | 0.83310 m |
| Channel / Evade | passed | 2.75838 m |

Independent evaluation covers contiguous physics, full-attitude collision prisms,
all circle/polygon obstacles, approach clearance, active passage order/sides/stern,
channel containment, contacts and finish settling within 1 m at <=0.2 m/s for 5 s.
The active contact recorder was qualified after mission windows using disarmed
deliberate contact and pose restoration. The independent hull threshold was
0.25 m. No tuning, dynamics, firmware pins, direct ports or boat interface changed.
This is one-pass integration per full-map task, not three-pass full-map
qualification, physical/radio acceptance or detector-avoidance proof.

Verification: all 49 backend/planner/workspace/telemetry/API tests, 17 evaluator
tests, four frontend workflow assertions and server rendering of all three
panels pass. Production/React builds, Python compilation and simulator static
checks pass. Live browser interaction/visual acceptance remains unavailable
because the computer-use service reports no browsers/apps; server-rendered checks
are not a substitute. Raw inputs, approvals, operations, physics evaluation,
contact proof and build/test logs are under ignored `simulation/logs/gcs-redesign/`.
Normal operator settings were restored with the full competition map and no
approval. The GCS remains available for review; simulator/boat tests are stopped.

### Channel planning recovery (2026-11-01)

Live Chrome inspection found an edited channel entry beside the right boundary:
its entire crossing window violated the selected 2 m channel inset. Generation
searched for minutes without explaining the conflicting setup. Convex-channel
entry feasibility now rejects that conflict before search; other searches share
a 60-second time budget and return explicit exhaustion without relaxing buffers.
The production GCS was rebuilt/restarted with saved drafts retained. Chrome
confirmed immediate actionable rejection and an enabled Generate button for the
same failing input. All 51 containerized GCS tests pass, including full-course
generation, entry rejection and deadline coverage. The test image now includes
the full-map example fixture. This is planner/UI recovery evidence, not a new
boat execution or physical acceptance run. Raw evidence is retained under
`simulation/logs/channel-planner-fix/`.

### Manual waypoint movement (2026-11-01)

Manual move is a visible task option with a separate saved waypoint queue,
fresh-start capture, editable speed/buffer and last-waypoint finish. Gate,
slalom and channel drafts survive switching. Existing validation, approval,
upload and explicit Go/start remain separate; no boat interface changed.
Chrome checks on the full competition map queued two waypoints, validated the
direct route and verified that Upload/Go stayed disabled before approval.
The test queue was cleared afterward, leaving an empty saved manual draft for
the operator. No movement was commanded in this UI check. All 52 containerized
backend tests, frontend workflow/render checks and production builds pass.
Evidence is under `simulation/logs/channel-planner-fix/manual-*`. Actual motion
reuses the existing supplied-route executor and was not requalified in this check.

### Boat controls visibility (2026-11-01)

A persistent Boat controls panel shows armed state, mode, speed and GPS fix,
with Hold / Stop and Disarm available across planning steps. Disarm is enabled
only with fresh armed status in Hold at reported speed ≤ 0.20 m/s. Upload is
disabled while armed or in Auto, with recovery guidance. Arming remains part of
the existing verified mission Start/Go path. Historical command results are
labeled separately from live status. Frontend render checks cover offline,
moving, wrong-mode, settled and disarmed states plus armed-upload blocking;
frontend checks and production build pass. Chrome verified live armed/Hold/
zero-speed presentation and availability of Disarm. No vehicle command was
sent as part of this UI check; the approved route was retained. Evidence is
under `simulation/logs/channel-planner-fix/controls-*`.

### Buffer preview (2026-11-01)

A visible Show buffers toggle works before confirmation/validation and updates
from current draft settings. It covers circle/polygon obstacles, convex boundary
insets, start clearance and finish allowance, plus larger preferred buffers.
Unsupported concave boundary previews and collapsed insets are identified. Entry
is drawn as its finite crossing window; setup copy distinguishes it from saved S
and live boat position. Geometry/frontend render checks and production build pass.
Chrome verified the toggle on the full competition map in Map review before
validation, then Channel setup with the same preview enabled. Saved geometry
and settings were retained; no vehicle commands were sent. Screenshot/build
evidence is under `simulation/logs/channel-planner-fix/buffers-*`. This is a
visual debugging aid, not new route or vehicle acceptance.

### General-course planning (2026-11-01)

Version 2 task geometry separates reviewed setup from attempt start/scope.
Normal operation uses Live boat and Full task; Generate captures position and
heartbeat no older than three seconds. Remaining section suggestions require
operator confirmation and label the result as partial, without credit for
excluded passages. Local finite crossings replace a mandatory manual Entry.
Channels follow all chain points, reject invalid section connections and support
safe inside starts. Approval freezes the selected progress and route; actual
Upload/Start positions cannot silently change that selection. Workspace migration
backs up existing state and preserves maps, routes and manual queues for review.

Full-map Chrome checks exercised all three task generations, gate assignment
correction, buffers before confirmation, the unchanged blocked-opening warning,
ambiguous and explicitly confirmed Remaining section selection, partial labels,
slalom validation/approval, and armed-upload blocking. The checks used an isolated
workspace on port 8082; the operator's normal workspace was not replaced.
Automated verification passed 68 GCS tests, frontend workflow/render/buffer checks,
19 independent evaluator tests, production builds and simulator static checks.
Raw inputs, build/test logs and runtime evidence are under ignored
`simulation/logs/general-course/`. Independent simulator movement qualification is recorded below; HTTP completion
alone was not used as acceptance.
Physical boat/radio performance, detector avoidance, drone mapping, unexpected
obstacle avoidance and continuous replanning remain unverified or deferred.


One separate mission per task ran on each physical Gazebo fixture in run
`20261101T182911-12690`, using isolated GCS workspaces and disarmed position
resets. Target speed was **0.5 m/s**, required/preferred point buffers **1.5 m**,
and independent minimum whole-hull clearance **0.25 m**. These test settings do
not replace the operator's saved 2 m/s / 2 m settings or the application defaults.
Actual speed includes pivots and stopped settling; this is not continuous-speed
qualification. The rotated fixture turns all objects/footprints by **0.47 rad**.
The bent fixture also staggers Dodge turns/the final gate and shifts both middle
channel-chain points by 3 m, retaining all reviewed boundary vertices.

| Fixture | Gate min hull clearance | Slalom min hull clearance | Channel min hull clearance |
| --- | ---: | ---: | ---: |
| Baseline | 1.286408 m | 1.032169 m | 5.243459 m |
| Rotated | 1.260925 m | 0.952706 m | 5.191515 m |
| Bent | 1.273973 m | 0.974589 m | 2.906822 m |

All nine independently passed contiguous every-step physics evidence, finite
local passage order/passing sides/stern clearance, whole-hull clearance against
all circular and polygon objects, permitted-water containment, no contacts, and
finish settling within 1 m at ≤0.2 m/s for 5 s. This is **one pass per task and
fixture**, rather than three repeats of a frozen approval. Dynamic Gazebo pose
fixtures were checked against frozen GPS maps at every recorded physics step;
no simulator truth was used by boat steering or route generation.

Two additional baseline-channel attempts started safely inside: Full task and
an explicitly confirmed Remaining section. Both passed immediate containment,
clearance, no-contact and stopped-finish evaluation, with minimum hull clearance
**5.150066 m** and **5.392722 m**, respectively. The partial attempt excluded
prior sections without changing the full setup or claiming competition completion.
Moving the disarmed boat outside the approved full attempt's progress region
caused Upload to return HTTP 409; the approval remained unchanged.
Restoring a safe actual position allowed that same approved route to execute.

The active contact recorder was qualified by deliberate disarmed contact after
mission windows. One channel start was rejected by normal ArduPilot pre-arm
checks after a test heading teleport (`DCM Yaw inconsistent 81 deg`). Subsequent
resets preserved heading; no force-arm or parameter bypass occurred. A rotated
channel setup rejection exposed near-duplicate normalized fractions after GPS
round trips; numerical coalescing and a full-map rotation regression fixed it.
Transient Gazebo reset-service timeouts received bounded, idempotent retries.
Rejected inputs/operations remain archived separately from successful missions.

All **11** saved GPS routes pass final-source segment/course/finish revalidation.
Original static object poses were restored exactly; final boat position was
within **0.033 m** of its original position, disarmed in HOLD at reported zero
speed. No tuning, dynamics, firmware pins, camera assets, direct MAVLink ports
or boat mission envelope changed. The normal GCS was updated locally; migration
created a byte-exact workspace backup and preserved the reviewed/original maps,
all saved routes, settings and manual queue while requiring renewed planner review.
Chrome confirmed Live boat / Full task, unchanged saved 2 m/s / 2 m settings,
live boat marker, buffers before review, and disabled generation until confirmation.

Primary evidence: `qualification-summary.json`, `*-generated.json`,
`*-approval.json`, `*-observation.jsonl`, `*-physics.jsonl.gz`, `*-evaluation.json`,
`contact-proof.json`, `final-source-revalidation.json`,
`operator-migration-verification.json`, `frozen-scene-verification.json` and
`restoration-verification.json` under
`simulation/logs/general-course/`. Physical boat/radio operation, arbitrary
speed/error allowances, detector avoidance and continuous replanning remain
unqualified. No Git commit or push was performed.

### Shared course settings and tower zones (2026-11-03)

The GCS now uses Map → Configure → Task setup → Route review. Shared speed,
required/preferred obstacle clearance and tower hard/soft surface distances
persist across tasks, with explicit task and individual-tower overrides. The
configuration map previews the zones immediately. Invalid distances prevent
saving. Settings changes revoke approval and require generation/review; the
boat mission envelope and controller remain unchanged.

New browser sessions hide saved course paths and disable Route review until
explicit task generation. Saved maps, assignments, routes and manual queues are
retained; adding settings creates a byte-exact workspace backup. Manual moves
remain explicitly selectable. Tower hard zones are checked on every segment,
actual-position connection and finish disk; soft-zone traversal is reported.
Cost-preserving simplification retains avoidance detours. Bounded weighted A*
uses the existing shared 60-second deadline and distinguishes search exhaustion
from a proven hard blockage; fallback effort is identified during route review.

Full-map browser verification covers shared and individual tower controls,
invalid-distance blocking, persistence after a preview-container restart,
clicking the purple tower, explicit gate generation and hiding that generated
route again after reload. The preview uses a copied workspace on port 8082 and
sends no vehicle commands. Configured gate/slalom/channel routes on the full
competition map pass final segment/course/finish validation at 0.5 m/s, 1.5 m
ordinary required/preferred buffers and tower 1.5 m hard / 10 m soft distances.
A separate channel check with a 30 m soft distance also generates and validates,
using fallback search effort, without reducing hard clearance.

Automated verification passes 76 backend tests, frontend workflow/settings/
render checks, production builds and simulator static checks. The open-browser
backend-restart check also hides a generated route and disables Route review.
Normal-workspace migration preserves every existing field and has a byte-exact
backup; the updated local GCS is running without sending vehicle commands.

Raw test/build output, generated routes, workspace snapshots and configuration
checks are under ignored `simulation/logs/course-configuration/`. These checks
establish planning/UI behavior, not actual movement with the new preferences.
Earlier simulator movement evidence remains limited to its recorded settings.
Detector coverage, physical boat/radio operation and continuous replanning remain
unqualified. No vehicle tuning, simulator pins/dynamics or MAVLink ports change.

### GCS operator feedback experiment (2026-11-03)

After committing/pushing shared course settings as `58edab5`, a separate local UI
pass adds actionable Generate prerequisites, per-button blocking reasons,
persistent progress/errors, scoped configuration errors and located diagnostics.
Soft preferences are grouped separately from mandatory failures. Current-session
asynchronous command failures/unknown outcomes now surface without opening the
command log first; receipt remains distinct from acknowledgement/readback.

Frontend regression/render/build checks cover stale telemetry, explicit manual
starts, blocked openings, partial confirmation, armed-upload blocking, pending
operations and structured failures. Full-map Chrome checks use a copied workspace
and a controlled status/operation fixture that cannot forward vehicle commands.
They exercise a stale start and recovery link, invalid tower distances, the
3.52 m / 3.60 m gate conflict, unsafe-start location, safe generation/validation/
approval, armed-upload explanation, and a synthetic pending upload followed by
a readback failure and direct navigation to Command results. Raw evidence and
fixture inputs are under ignored `simulation/logs/ui-feedback/`. Backend/planner
and vehicle behavior are unchanged; this is UI evidence, not new actual-motion
or physical/radio qualification. The UI experiment remains separate from the
already-pushed course-settings commit. Normal-workspace verification also exposed
and fixed a startup error when browser-restored operation IDs precede their
polled results; regression rendering now covers that exact state. The updated
normal GCS is running with byte-exact preserved workspace data and no vehicle
commands sent.

### Centre-based GPS object buffers (2026-11-03)

Normal live imports and the full competition practice map now use object GPS
points without physical radii, heights or footprints. Hard and soft distances
are measured directly from each point; the hard distance must include object
size, boat size and positioning/tracking allowance. Explicit
`"object_type": "unknown"`, omitted types and omitted IDs are supported. Native
simulator map formats and physical collision/evaluation geometry remain intact.
The GCS retains point identification symbols, including purple tower squares,
and metric buffer previews; map review replaces the old size-review wording.

Existing live workspaces receive a byte-exact point-migration backup and retain
original observations, settings, task assignments, routes and manual queues.
Approval and map/task confirmation are revoked. Planner routes need regeneration
and manual routes need revalidation after reviewing the centre-based allowances.
An isolated copy of the actual operator workspace verified all 29 point objects,
preserved observations/routes/queues and revoked approval; the source workspace
was untouched.

All 82 containerized backend tests pass, including centre-based hard clearance,
decreasing tower soft costs, unknown imports, stopping regions and migration.
The production image generates and validates full-map gate/slalom/channel
routes at 0.5 m/s, 1.8 m hard / 3 m preferred distances and tower
1.8 m hard / 10 m soft distances (strength 10). Frontend
workflow/render checks, production build and simulator static checks pass.
Browser interaction could not be checked because no browser surface was available.
Raw evidence is under ignored `simulation/logs/point-objects*`. No boat movement
or physical/radio acceptance is claimed; historical whole-hull results remain
limited to their recorded physical-map geometry and settings.

### Imperfect surveys and continuous competition runs (2026-11-03)

Implemented optional Single task / Competition run planning. Runs consume
reviewed complete task setups, select any nonempty subset in Gate → Slalom →
Channel order, and use one common boundary, speed and avoidance configuration.
One shared 60-second generation/simplification deadline publishes the complete
route atomically. Task/block joins remain fixed; every emitted GPS segment and
its task/connector range is revalidated. Matching Gate/Slalom entrance crossings
share a full Slalom block only after explicit confirmation. Opposite or
incompatible crossings cannot share; unconfirmed requirements retain a return
approach. Sharing records planned semantics, not official scoring credit.

Approval freezes map, complete task setup, settings, fresh start, sharing and
route. Upload/Start recheck actual position/initial progress. Start consumes run
authority; Stop or GCS restart requires renewed generation/approval of complete
tasks. Single tasks and manual routes retain their ordinary mission interface
and five-minute timeout. Runs flatten into the same ≤500-waypoint mission with
one speed and one editable 10–7200 s execution budget. Only the final finish
stops. Nominal time and the suggested budget are shown during review.

Developer tools generate seeded imperfect point surveys and execute them in
isolated workspaces/private simulator networks. They refuse active operator
runtimes, retain original observations, and never repair assignments from hidden
truth. Source capture time and import time are separate; legacy/unknown survey
times are unverified, with no age-based expiry. Physical evaluation independently
checks all 29 true objects, including polygon props, the projected whole hull,
ordered passages, contact evidence, channel containment and stopped settling.
Missing physics or fresh recorder qualification remains inconclusive.

The exploratory sweep covers offsets and bounded point errors at 0, 0.25, 0.5,
1 and 2 m, seeds 0–2: **30 cases**, **17 map-valid routes**, **12 planning
rejections** and **one search exhaustion**. All 17 generated paths pass final
source revalidation. Channel test inputs explicitly use reviewed ordered chain
IDs to derive permitted water; the common boundary and finish remain fixed.
These inputs do not estimate hardware accuracy. Rejected cases were retained
without forcing execution or reducing hard clearance. Separate evaluator tests
prove that a map-valid route can fail against omitted true obstacles and polygon
props, and that missing contact evidence produces an inconclusive result.

Three consecutive baseline combined runs, a representative 0.25 m common offset
and bounded 0.25 m independent point errors passed actual-motion evaluation:

| Run | Minimum hull clearance | Maximum error during final settling | Peak settling speed |
| --- | ---: | ---: | ---: |
| Baseline 1 | 0.986867 m | 0.416444 m | 0.199534 m/s |
| Baseline 2 | 0.986551 m | 0.411981 m | 0.199801 m/s |
| Baseline 3 | 0.987009 m | 0.413306 m | 0.199953 m/s |
| 0.25 m common offset, seed 1 | 1.096295 m | 0.431647 m | 0.199897 m/s |
| Bounded 0.25 m point errors, seed 0 | 1.076120 m | 0.455534 m | 0.199636 m/s |

Each run passed all nine ordered whole-hull events (the confirmed shared entrance
is one event), no contacts, continuous channel containment, ≥0.25 m independent
hull clearance, and settling within 1 m at ≤0.2 m/s for at least 5 s. Observed
settling windows were 5.648–5.878 s. No intermediate HOLD was observed. All three
baseline runs completed with the GCS disconnected. A separate interruption run
confirmed HOLD/continued stopped state and rejection of repeated Start until a
new complete run is generated and approved; it is not counted as task completion.
Every accepted run has fresh per-runtime deliberate-disarmed-contact proof.
Preliminary pre-arm/evidence failures and two unqualified diagnostic movement
windows are retained separately and excluded from consecutive acceptance.

Development settings were **0.5 m/s**, **1.8 m hard / 3 m preferred** point
buffers, tower **1.8 m hard / 10 m soft, strength 10**, and a **1500 s** run
execution budget. Controller tuning, dynamics, source pins, calibration assets,
MAVLink ports and normal `make run` behavior were unchanged. The actual operator
workspace was untouched. Copy-based migration verified exact backups and
preservation of all existing fields after the pre-existing point-map migration;
new run state defaults to Single task and retains maps, drafts, manual queues
and historical approvals.

Verification passed **92 backend tests**, **25 boat tests**, **8 survey-tool
tests**, **19 evaluator tests**, frontend workflow/render/build checks, all seven
full-map task selections and simulator static/SDF checks. Browser interaction
could not be qualified: browser automation APIs failed before page inspection.
The UI has render/build coverage, without a claimed interactive-browser pass.
Physical boat/radio operation, turn qualification, curve smoothing, drone flight
automation, detector effectiveness and official scoring remain deferred.

Evidence: `simulation/logs/survey-competition/qualification-summary.json`,
`planning-reviewed-chains/summary.json`, `full-map-final-selections.json`,
`final-source-sweep-validation.json`, `operator-run-migration-verification.json`,
and each run's inputs, change records, source/image identities, approval,
acknowledgements, physics recording, contact proof and evaluation. The accepted
baseline artifacts are `baseline-4` through `baseline-6`; `offset-025` and
`point-025` are the error cases. No commit or push was performed.

### Channel approaches from outside permitted water (2026-11-08)

Fixed a channel approach failure when reviewed permitted water extends upstream
of the beginning buoy pair. The old approach checks sealed off that extension
at its outer boundary, leaving an otherwise valid outside start to exhaust the
search. Upstream approach edges now allow access to the selected beginning;
downstream side/exit entry, physical obstacles, overall planning-boundary buffers
and subsequent channel containment remain enforced. No margins are reduced.
The browser also aborts stalled generation response waits after 75 seconds and
releases the busy controls with an explicit error, without retrying or issuing
vehicle commands. The shared backend search/validation budget remains 60 seconds.

All **94 backend tests**, frontend request/workflow/render checks and the
production image build passed. New coverage includes extended and rotated
channels, starts around the full competition map, forbidden downstream side
entry, and stalled request/response bodies. A copy of the operator's actual
reviewed setup generated a validated ten-waypoint route from the boat's sampled
position outside the channel in **2.08 s**, preserving 2 m required/preferred
buffers and tower settings. The packaged application independently passed HTTP
Generate → Validate → Approve in **2.12 s**, using copied data and no container
network access to the boat.

The local GCS was updated after these checks. Its previous image is retained as
`maritime-gcs:before-channel-planning-20261108`; a byte-exact workspace backup
and comparison confirm every pre-existing field was preserved. Existing
competition-run initialization added only its three default state fields, with
Single task selected. No vehicle command was sent; boat and simulator containers
were retained. Interactive browser verification was unavailable because browser
automation failed before page inspection. These are planning/API/render checks,
without new actual-motion, whole-hull or physical-boat acceptance.
Evidence is under ignored `simulation/logs/channel-planning-approach/`.

### Channel finish beyond the final gate (2026-11-08)

New channel suggestions stop beyond the final buoy pair, starting at a 4.5 m
offset along its local forward normal and retaining room for the required
buffer/stopping radius. An exit finish uses the actual final finite opening,
rather than an inset crossing. Channel containment applies through that ordered
crossing; the subsequent exit leg and stopping disk retain overall course and
physical-object checks. No permitted polygon is enlarged. This first version
still accepted legacy inside-channel finishes; the enforcement correction below
removes that fallback.

All **96 backend tests** and frontend request/workflow/render/build checks
passed. Bent/rotated exit routes, outside stopping regions, too-close finish
rejection, forbidden early side exits and a final-section partial attempt are
covered. A final preparation guard also rejects coincident exit-pair points.
The operator's copied full-map setup generated a six-waypoint validated route
in **2.16 s**, ending **4.5 m beyond the third gate**, outside its channel polygon.
The final packaged image passed HTTP Generate → Validate → Approve in **2.23 s**
with copied data and no network access to the boat.

The local GCS image and saved Channel finish were updated. Its former image is
retained as `maritime-gcs:before-channel-exit-20261108`, with a byte-exact workspace
backup. The changed channel route/approval were cleared and task confirmation
revoked for fresh operator review; maps, configuration and other saved waypoint
queues were preserved. Restart preserved the updated workspace exactly. Boat
mission/state/mode/armed status were unchanged and no vehicle command was sent.
These are planning/API/render checks; no new interactive-browser or actual-motion
acceptance is claimed. Evidence is under ignored `simulation/logs/channel-exit/`.

### Enforce the channel exit finish across saved browser drafts (2026-11-08)

An operator screenshot and live workspace exposed an approved finish **3.2 m
before** the actual third gate after the prior update. Supporting legacy inside
finishes let an older draft be saved and generated again. GPS channel task
geometry now requires the stopping region beyond the actual final gate; workspace
saves also reject that old finish, even when its setup is unconfirmed. Failed
stale saves preserve the current workspace exactly. Manual routes retain their
independent behavior. The Task setup button **Finish past last gate** suggests
the finish from the reviewed final pair without replacing course assignments,
boundaries or buffers; it requires renewed setup confirmation and generation.

All **97 backend tests**, frontend workflow/render/request checks and production
build passed. The exact screenshot workspace was checked in a packaged GCS with
no boat network access: its old route could not be approved, the corrected route
generated/validated, and both confirmed and unconfirmed stale saves returned
HTTP 422 without restoring the old finish. The updated normal GCS independently
rejected the actual old browser payload with HTTP 422 and preserved its saved
state exactly. Its finish is **4.5 m past gate 3**, outside the channel polygon;
the old route/approval were cleared for operator review.

Workspace backups and the preceding image
`maritime-gcs:before-channel-finish-enforcement-20261108` were retained. Maps,
settings and other saved waypoint queues were preserved; no boat commands were
sent. Browser automation again failed before page inspection, so this establishes
API/persistence/render behavior, without an interactive-browser or new movement
acceptance claim. Raw checks, generated GPS route and a plotted finish comparison
are under ignored `simulation/logs/channel-finish-enforcement/`.

### Competition mode selection in Chrome (2026-11-08)

Live Chrome inspection reproduced a mode selector that reverted to Single task
after saving: the handler read the controlled select value after awaiting the
save. It now captures the requested mode before saving. Frontend tests/render
checks and production build passed, and the normal GCS was rebuilt/restarted.
The operator workspace was backed up before run setup; boat/simulator services
were retained and no vehicle command was sent.

In a separate Chrome tab, the full-map Gate → Slalom → Channel run was selected,
given one four-corner boundary and reviewed assignments, and generated with the
operator-confirmed shared entrance. Generate → Validate passed for **18 GPS
waypoints / 96.3 m**, retaining the operator's **2 m/s / 1.5 m hard buffer**
settings and 300 s execution budget. Fourteen preferred-clearance notes remain
for review. The route was left unapproved, unuploaded and unstarted. This is
interactive planning evidence, not new movement acceptance at those settings.
The screenshot and saved run are under ignored
`simulation/logs/competition-ui-help/`.

### Fresh-session Run builder and reviewed return (2026-11-08)

Run builder replaces the Single task / Competition run selector with ordered,
independent Gate, Slalom, Channel and Manual waypoint cards, including repeats.
One-card runs cover individual tasks. Shared settings/boundary/start precede the
cards; duplicate/reorder/remove revoke generated results and sharing. Manual
waypoints remain exact inputs. Only adjacent compatible Gate → Slalom instances
can share a crossing after explicit instance-bound confirmation. Generation
retains one 60-second deadline, atomic publication, exact final segment checks,
500-waypoint limit and one ordinary boat upload/start with a final stopped finish.

Planner state is now page-session memory only. New run, reload, tabs and backend
restart start empty; imports reset assignments and shipped defaults even with
reused object IDs. Existing workspace files, approval journals and local data
are untouched and never restored as planner inputs. Revision/interruption checks
discard delayed results. Reset never commands or clears an uploaded boat mission.
The independent boat-only supplied-waypoint interface remains unchanged.

Return now freezes the approved run's captured start only after successful Start.
It sends priority Stop, consumes outbound authority, requires confirmed HOLD,
fresh telemetry and reported speed ≤0.20 m/s, then independently plans from the
sampled actual position. Reviewed channel water constrains escape through its
beginning opening. Return target and current reviewed inputs are approval-bound.
Validate → Approve, explicit Disarm, Upload/readback and Start remain separate.
The return finishes within 1 m at ≤0.20 m/s for at least 5 s and remains in HOLD.
No interrupted task resumes automatically. Repeated Return uses current explicit
builder inputs, including later boundary/settings/map review changes.

Verification passes **112 backend test executions**, **25 boat tests**, frontend
request/workflow/render checks, production builds and simulator static/evaluator
checks. Planner fixtures cover all six Gate/Slalom/Channel permutations, repeats,
manual-only/mixed runs, Channel before another card, sharing invalidation, blocked
joins, deadlines and overflow. Session/API checks include reused IDs, reset/restart,
late generation, stale telemetry, HOLD failure/timeout, unsafe targets, failed
replacement readback, actual-position changes and interrupted Start rejection.
Chrome exercises the full competition map, one-card Generate/Validate/Approve,
duplicated/reordered Gate generation/validation and empty reload. An altered,
unlabeled course requires explicit pair, direction, finish and boundary assignment
before Generate/Validate. These preview interactions sent no vehicle commands.

Two private simulator stacks additionally exercise Gate → Manual completion and
Return after completion, and interruption safely inside Channel followed by
Return through its beginning. The interrupted outbound Channel run is **not**
counted as task completion. The interrupted mission's repeated Start is rejected.
Fresh deliberate-disarmed contact proof qualifies each runtime's recorder.
Independent physics checks all true physical objects, projected whole hull,
contacts, instance passages, reviewed water and final settling:

| Mission window | Minimum hull clearance | Maximum settling error | Peak settling speed |
| --- | ---: | ---: | ---: |
| Gate → Manual | 1.292857 m | 0.338607 m | 0.199486 m/s |
| Return after Gate → Manual | 1.280413 m | 0.307590 m | 0.199964 m/s |
| Return from inside Channel | 0.785137 m | 0.427885 m | 0.199481 m/s |

All three windows pass without contacts or boundary violations. The initial
Channel-return evaluation window ended at GPS-reported completion, leaving only
4.431 s of independently measured settling and correctly failing that check.
Six additional seconds of continuous recorded HOLD, before the contact probe,
establish the required interval. The initial result is retained separately;
the harness now records that extra observation window without changing control
or thresholds. Final-source regeneration reproduces the exact outbound/return
waypoints for both runtimes and passes final validation; subsequent state/UI
refinements have regression coverage.

Movement settings were 0.5 m/s, 1.5 m required / 3 m preferred point buffers,
tower 1.8 m hard / 10 m soft / strength 10, and a 1500 s execution budget.
This is evidence for these cases and settings, not physical qualification of
arbitrary orders, repeats, speeds or errors. Simulator pins, dynamics, parameters,
calibration and direct MAVLink ports are unchanged. Operator GCS/boat/simulator
services and their files were retained; movement stacks cleaned up only their
own containers. The separate `maritime-gcs:mission-run-builder` image and isolated
preview on port 8082 leave the normal operator runtime unchanged. No commit or
push was performed. Physical boat/radio operation, per-card speeds, saved presets,
partial recovery, controller tuning and drone automation remain outside scope.

Raw evidence: `simulation/logs/mission-run-builder/verification-summary.json`,
`backend-final.log`, `boat-tests.log`, `frontend-final.log`,
`simulator-static-final.log`, `permutations.json`, `final-source-revalidation.json`,
and the `movement-gate-return/` and `movement-channel-return/` inputs, operations,
source/image identities, physics, fresh contact proofs and evaluation windows.

#### Dedicated configuration and task workspaces (2026-11-08)

The operator workflow now uses Map → Configure → Build run → Review & execute.
Configure has full-width, color-coded obstacle/tower settings and shared
start/boundary/budget controls. Build run replaces the task dropdown with four
direct add buttons and separates the ordered sequence from the selected task's
editor. A collapsible map preview opens for drawing and geometry review; task
accents match selected geometry while actual buoy colors and purple tower zones
retain their meanings. Settings and task selection survive navigation within
the page session. Configuration file save/load remains deferred.

Frontend request/workflow/render checks and the production build passed. Chrome
on the isolated localhost:8082 preview loaded the full 23-buoy/6-prop competition
map and exercised all four task buttons, duplicate instances, reordering,
geometry preview, manual waypoint placement and settings navigation with retained
inputs. The observed desktop layout had no horizontal overflow and provided a
1214 px selected-task editor with the map collapsed. Raw build/test output and
screenshots are under `simulation/logs/mission-run-builder/`. These are UI
checks; no new boat commands or movement acceptance runs were performed for this
presentation change. The normal 8080 runtime was not replaced.


#### Persistent builder map and gate inspection (2026-11-08)

Build run now keeps a roughly 60/40 map/editor workspace with an expanded-map
mode and a compact horizontal task sequence above it. Task selection frames
geometry; gate rows focus their named pair and crossing arrow. Explicit endpoint
replacement uses map clicks, rejects duplicate endpoints and towers/polygons,
and clears task review, derived geometry, sharing and generated authority.

Frontend checks include instance-isolated endpoint replacement and authority
invalidation; request/workflow/render checks and the production build passed.
Chrome on the isolated 8082 preview verified the full competition map, named gate
pairs, row focusing, expanded-map mode, replacing an endpoint with Dodge Turn 1,
restoring the original pair and geometry review becoming required again. Raw
logs and `gate-map-workspace.png` are under `simulation/logs/mission-run-builder/`.
These are UI checks; no boat commands or new movement acceptance runs were
performed, and the normal 8080 runtime was not replaced.

#### Fixed-window operator workspace (2026-11-08)

The application now occupies the browser viewport without document scrolling.
Compact vehicle/navigation bars and a neutral gray presentation leave the map
and workflow editor in the remaining space. Long settings/forms scroll inside
their panel, the task sequence scrolls horizontally, and Generate remains pinned
below the task editor. Phone layouts divide the available height between map and
editor. Routine updates use the status bar; progress/errors use a bounded message
dock instead of covering controls. Connection details open above the status bar.

Frontend request/workflow/render checks, the production frontend build and full
GCS image build passed. Chrome verified the full competition map, all four task
buttons, configuration/map preview, expanded task forms and offline Gate route
review. At 1640×750, 1024×768, 800×600 and 390×844, document dimensions equaled
the viewport and Generate stayed inside it. Scrolling the expanded editor from
0 to 270.5 px left page position, map bounds and Generate bounds unchanged.

The running 8080 and isolated 8082 frontends were updated without backend/boat/
simulator restart. The normal image was repackaged using its exact previous
backend plus compiled UI; the previous image is retained as
`maritime-gcs:before-fixed-shell-20261108`. A separate new Chrome tab on 8080
shows the updated workspace; existing operator tabs/sessions were retained.
No vehicle commands were sent and movement was not requalified. Raw build/test
logs, layout measurements and `fixed-window-workspace.png` are under ignored
`simulation/logs/mission-run-builder/`.

#### Compact configuration and task editing (2026-11-08)

Configure now places speed/clearance, tower avoidance and navigation limits in
three compact columns. Narrow panels switch to explicit categories, including
when the map preview is open; selecting a tower opens its category. Context help
is collapsible, validation remains visible and Continue stays below the content.
The builder uses short task chips and one toolbar for the selected instance.
Assignments, finish/water and advanced controls occupy separate views, with local
headings in Advanced. Passage names, sides and endpoint actions share compact
rows. Geometry review, task confirmation and Generate stay outside the content
scroller. Vehicle readiness help moves into its compact toolbar.

Frontend request/workflow/render checks and production frontend/full-image builds
passed. Chrome exercised setting validation, tower overrides and map preview,
local headings, passing sides, duplicate/reorder, manual waypoint placement and
Channel geometry review. Default Configure fits without internal scrolling at
1640×750, 1280×720, 1024×768 and 800×600 (categories at the smallest size).
All six Slalom passage rows fit without scrolling at the first three sizes.
Channel chains/sections also fit at 1280×720 on the connected runtime. At
1640×750 the map gains about 72 px of height over the first fixed-window layout.
Small windows and expanded advanced/manual content retain internal scrolling;
the page stays fixed and review/generation controls remain reachable.

The 8080/8082 frontend assets and normal/full image tags were updated without
backend, boat or simulator restart. The preceding normal image is retained as
`maritime-gcs:before-compact-workspace-20261108`. Existing operator tabs/sessions
were preserved. No vehicle commands or new movement acceptance were performed.
Evidence: `compact-workspace-tests.log`, `compact-workspace-build.log`, image
build logs, `compact-layout-checks.json`, `compact-configuration.png` and
`compact-builder.png` under ignored `simulation/logs/mission-run-builder/`.

Task review control update (2026-11-10): task and manual-card checkboxes are
replaced with full-width **Mark task as reviewed** toggle buttons. Reviewed
state shows a green checkmark and **Task reviewed**; clicking again undoes it.
Existing prerequisites and edit invalidation are retained. Frontend checks,
production build and GCS image build passed. Chrome on localhost:8080 loaded
the full 23-buoy/6-prop map and verified task confirmation, Space/Enter support,
undo, geometry-review prerequisites, empty manual-card blocking and manual
waypoint edit invalidation. The reviewed target measured 631 × 58 px at
1640 × 750. Frontend assets were applied without restarting the GCS, boat or
simulator, and the existing operator tab was preserved. No route was generated
or executed. Screenshot: ignored `simulation/logs/task-review-button/`.

#### Map cleanup and course compilation (2026-11-08)

Map now supports cleanup, bulk navigation-buoy classification, additions,
remove/undo/redo and an original-observation overlay. A pure bounded Python
compiler matches the versioned reference course using local relationships,
returns ranked joint/partial proposals, and accepts optional role pins. Accepted
per-task assignments supply unconfirmed builder templates without changing GPS
positions or creating a run sequence. Course JSON retains original/cleaned maps,
profile, hints and roles; reimport requires fresh review and carries no route or
execution authority. See [map compiling](map_compiling.md) for scoring assumptions,
search limits, file/API details and operator instructions.

All **131 backend/API tests**, frontend request/workflow/render checks, production
frontend build, Python compilation and whitespace checks passed. Full-map
fixtures cover row/ID independence, rotation, curves/stagger, skewed/variable-width
geometry, arbitrary task connections, absent/extra towers, unspecified gate
widths, competing patterns, missing observations, pins and structural conflicts.
Session checks cover edit history/original preservation, settings versus map
invalidation, file reference/geometry checks, stale publication and atomic task
selection. Compiled opaque-ID GPS assignments for Gate, Slalom and Channel each
reach Generate → Validate at an explicitly selected 1.5 m required/preferred
buffer without moving observations or relaxing clearance.

Chrome on the isolated localhost:8083 preview exercised the unlabeled 29-object
full-course import, bulk typing, object correction/add/remove/undo/redo, original
overlay, ranked alternatives, a pinned role, per-task selection, actual JSON
download/reimport and renewed review. A restored Gate template generated and
validated a **2-waypoint / 42.1 m** route at the unchanged **0.5 m/s / 1.8 m
required and preferred** settings, with an explicit manual start and four-corner
boundary. It was left unapproved, unuploaded and unstarted. A subsequent edit
cleared recognition/overlays; undo required fresh compilation. The final preview
shows five interpretations and accepted task templates with map/card review
still required. Boat connectivity is isolated, and no vehicle commands were sent.

Search truncation is explicit, including per-task candidate pool limits; costs
are not probabilities and neither uniqueness nor optimality is asserted. These
checks establish compilation and planning behavior, not measured survey-error
tolerance, physical-boat performance or radio acceptance. Simulator pins,
dynamics, parameters, calibration and direct MAVLink ports remain unchanged.
Raw logs, downloaded JSON, DOM and screenshots are under ignored
`simulation/logs/map-compiling/`. The operator runtime was not replaced; no
commit or push was performed.

The usability follow-up replaces the long Map form with **Clean up → Find
course → Review tasks** and a fixed next-action footer. Unknown red/green
detections get an explicit bulk-label prompt; compilation is unavailable until
navigation buoys are typed and the map is reviewed. Each task has one confirmation
row. Object corrections, hints, measurements, source metadata and saving stay in
secondary controls. Manual assignment remains explicit. Frontend checks and
production build pass; Chrome follows the unlabeled full map through classification,
compilation, three confirmations and an unconfirmed Gate card with the expected
objects. All three Map confirmation buttons and Continue fit at 1640×750 without
page scrolling. Changing a preview does not transfer confirmation to different
objects. The prior tab is retained; a separate preview shows the simpler flow.
This presentation change adds no new route or movement acceptance. Evidence is
`ux-frontend-tests.log`, `ux-frontend-build.log`, `ux-cleanup.png`, `ux-review.png`,
`ux-final-dom.txt` and `ux-layout.json` in the same ignored evidence directory.

#### Automatic common planning boundary (2026-11-09)

Map import/load now suggests a four-corner boundary fitted to the entire course's
orientation, with 10 m editable padding on all sides. It encloses observations,
native physical footprints, stations and a known start; Map confirmation reviews
that outline alongside the detections. Map and Configure offer regeneration,
corner dragging, manual replacement and undo. Invalid outlines block map/config
continuation; outlying positions/endpoints are flagged. Reviewed boundaries stay
fixed as telemetry/tasks change, and edits revoke route/sharing authority.

All 131 existing backend/API tests passed, as did frontend geometry/render tests,
the production build and whitespace checks. Geometry fixtures cover rotated,
translated, sparse, collinear, repeated and outlying points, the full competition
map at multiple angles, native obstacle surfaces and invalid manual polygons.
Chrome on an isolated localhost:8084 preview checked full-map loading, padding,
corner dragging and carryover to Configure, then imported the full map rotated
37 degrees. Its automatic boundary supported compiled Gate setup and Generate
→ Validate at unchanged 0.5 m/s and 1.8 m required/preferred clearance: one GPS
waypoint, 15.2 m route. No approval, upload or start was performed. This is map/UI
and planned-route evidence, with no new movement or physical-water acceptance.
Raw evidence is under ignored `simulation/logs/planning-boundary/`.

The same version was then built as `maritime-gcs:latest` and deployed to the main
localhost:8080 GCS. Chrome verified the 29-object map's automatic boundary with
fresh boat position and connected HOLD/zero-speed status. The running container
matches the new image. GCS `make run` now uses Compose `up --build`, so startup
rebuilds from current source using Docker's cache. Boat/simulator containers were
not restarted, and this deployment sent no boat commands. Build/start logs and
the connected-browser screenshot are in the same ignored evidence directory.

#### Separate starting Gate and Slalom tasks (2026-11-09)

The starting pair now belongs only to Gate. Slalom suggestions contain four
turns and the exit gate, and Slalom can run on its own. Add Gate then Slalom to
include both in a combined run; each produces a separate block without a shared
crossing or required return through the starting gate. Map previews and object
lists reflect this split. Recognition retains its existing reference roles and
saved course format. Legacy Slalom cards beginning with a gate and requests to
merge shared crossings require correction and renewed review.

All 134 backend/API tests, frontend workflow/render checks, production build and
whitespace checks passed. Full competition-map planning covers labeled and
compiled assignments at an explicitly selected 1.5 m required/preferred buffer,
with distinct Gate/Slalom blocks and no return across the starting gate. A
focused final full-map check also passed. Standalone Slalom and Gate → Slalom
both reach Generate → Validate through the session API. Default clearance is
unchanged.

Follow-up validation exercised the current branch through a real headless Chrome
session on isolated localhost:8085. The normal Map → Configure → Build run flow
compiled and confirmed the full map, reviewed Gate then Slalom, and generated
and validated a **15-waypoint / 64.06 m** route with separate blocks. Removing
Gate in the builder produced a valid standalone **15-waypoint / 63.88 m** Slalom
from the same manual start. Chrome recorded zero JavaScript exceptions.
A real HTTP check starting at Gate's finish produced a valid standalone
**14-waypoint / 48.84 m** Slalom; every route point stayed at least **4.5 m**
beyond the starting-gate plane. These runs explicitly selected 0.5 m/s and
1.5 m required/preferred clearance. A 2.1 m required buffer was correctly
rejected at the 4 m exit opening without reducing clearance or retaining an
executable route. A legacy Slalom setup still containing the starting gate was
also rejected with correction instructions.

Browser requests and server logs were audited for vehicle commands; no approval,
upload or start occurred. The isolated browser/server were stopped after the
checks. These establish browser/planning behavior, without new movement or
physical-boat acceptance; the normal localhost:8080 GCS was not replaced.
Raw evidence is under ignored `simulation/logs/separate-gate-slalom/`.

#### Seeded full-course layout testing (2026-11-08)

`simulation/` now offers `make random-course SEED=45` for repeatable full-course
preview bundles and `SCENARIO=competition COURSE_SEED=45 make run` for matching
Gazebo geometry. Mild/moderate/strong development bounds vary rotation, local
spacing/bends/stagger, gate skew/width, channel widths and connection angle.
All 23 buoys and six props remain, with rotated footprints/stations. Samples
with overlap, insufficient surface/spawn separation or invalid progression are
rejected within 100 attempts. The boat spawn/heading, fixed default course,
source pins, parameters, dynamics, calibration and MAVLink ports are preserved.

Generated GPS observations have shuffled opaque IDs, colors/types and no task
assignments; separate truth is used only for optional `CHECK=1` recognition
evaluation. Bundles record generator version/source hash and refuse overwrite.
See [random course testing](../simulation/docs/USING_THE_SIM.md#random-full-course-layouts)
for commands, bounds and the distinction from fixed-truth survey-error tests.

Simulator `make validate` passed, including Gazebo SDF validation for a strong
random course. Nine generator tests cover 90 full-course layouts across presets,
physical/role geometry, source preservation, arbitrary rotation, shuffled
observations, rendered/exported footprints, deterministic CLI-to-launch replay,
overwrite refusal and unhinted recognition. All nine existing compiler
regressions also pass. Chrome imported seed 43 / strong / 73 degrees on isolated
8083 and showed all three tasks in the intended first interpretation, with
review still required and no console errors. The prior operator tab and running
simulator were retained. No new motion or physical-boat acceptance is claimed.
Raw logs, generated examples, DOM and screenshot are under ignored
`simulation/logs/random-courses/`.

## Standalone Iris survey simulator

The Gazebo Harmonic scene uses ArduCopter SITL, a stock Iris with a fixed downward
camera, and the full-course buoy coordinates as ground ArUco tags. All 24 generated
textures decoded in OpenCV, and all tag placements matched the source coordinates.
The six competition props are present. In a headless flight, the Iris climbed 4.94 m
above its initial ground estimate, and its Gazebo camera decoded takeoff ID 0 and
course ID 1. After flying 10.61 m west and 1.97 m north by SITL's local odometry,
it decoded course IDs 2 and 3, then landed and disarmed. The final image repeated
the flight with the X11 viewer connected, reaching 10.59 m west and 1.96 m north
and decoding the same IDs. The camera published 1280×960 intrinsics, and a host
MAVLink client received the Iris heartbeat on TCP 5764. Compose, generated SDF,
and all 64 existing simulator tests passed. Flight evidence is in ignored
`simulation/logs/drone-sitl/20261125T193954Z-xrRMP4/` and
`simulation/logs/drone-sitl/20261125T194213Z-cGEHMK/`.

This flight covered the takeoff area and first Dodge gate. Full-course survey
flight, marker-based landing, and physical camera or navigation accuracy remain
unverified. See the [SAM drone simulator guide](SAM_Drone_Sim_Usage.md).

The course markers were resized to the simulated buoy diameter (0.48 m with
the white margin). Both Evade detector towers now carry roof tags. The generated
world and all 26 tag textures passed placement and decoding checks. In a
separate SITL flight at 5 m above takeoff, the downward camera decoded the
resized Dodge gate tags and both tower IDs (24 and 25). All 64 existing simulator
tests passed. Evidence is in ignored `simulation/logs/drone-sitl/tower-marker-check/`.

The drop pad carries ArUco ID 26 inside an amber ring. In a separate Iris
SITL flight, the downward camera decoded ID 26 at about 5 m above takeoff
and captured the complete ring. The Iris then landed and disarmed. Evidence
is in ignored `simulation/logs/drone-sitl/20261206T190855Z-ozW34c/`.

The 609.6 mm square takeoff platform carries a 300 mm tag (ID 0) and a
100 mm tag (ID 1). The generated tag patterns and orientation match the
supplied layout cell for cell. The first course buoy now carries ID 27.
The simulated camera decoded both takeoff tags at about 1.4 m above takeoff.
Evidence is in ignored `simulation/logs/takeoff-platform-check/20261206T194716Z-1A80ZR/`.

The precision flight runs on the full competition scene. The Iris flew to
within 2.17 m of drop ID 26 using GPS, then held 5 m altitude and centered
within 0.01 m using Precision Loiter. Native RTL returned to a 4 m hover.
During LAND, the camera tracked both pad IDs, and the Iris disarmed within
0.01 m of the platform center by Gazebo ground truth. ArduPilot DataFlash
recorded target acquisition in both LOITER and LAND and confirmed disarm.
Evidence is in ignored `simulation/logs/drone-precision/flight-FPHNEk/`.
In a second trial with GPS home deliberately shifted, the Iris hovered
0.91 m from the platform center after RTL and corrected that offset during
LAND. It tracked both pad tags and disarmed within 0.01 m of the center.
Evidence is in ignored `simulation/logs/drone-precision/offset-home-qRMlvr/`.
The `make drone-precision-gui` run opened the same Gazebo scene on the RTX 4050,
completed the automated flight, and disarmed within 0.01 m of the pad center.
Its window capture and flight logs are in ignored
`simulation/logs/drone-precision/flight-d7A1lw/`.

Full-course runs in steady 4 m/s wind and in a repeatable 2–6 m/s gust cycle
both completed Precision Loiter, RTL, and LAND. The Iris used both pad tags
and disarmed within 0.01 m and 0.02 m of the platform center, respectively.
DataFlash attitude showed the Iris leaning into the wind, with a periodic
response in the gust trial. The gust run included the Gazebo GUI. Evidence
is in ignored `simulation/logs/drone-precision/flight-f19RtF/` and
`simulation/logs/drone-precision/flight-YlLSeC/`. These results apply to the
stationary tags, idealized camera, and uncalibrated simulator wind force.
Physical flight and landing accuracy remain unverified.

A follow-up GUI run with the stronger 3–9 m/s gust preset held within 0.01 m
of the drop target center at the end of Precision Loiter, then returned and
landed within 0.01 m of the pad center. It tracked both pad tags and disarmed.
Mean westward thrust tilt during the last three seconds of Precision Loiter
rose from 0.07° in the earlier 2–6 m/s trial to 0.25° in this run. Evidence is
in ignored `simulation/logs/drone-precision/flight-xNhBg8/`.

Gazebo Harmonic squared the scalar wind-force setting, so the earlier runs
used an effective coefficient of 0.0144. An explicit constant field now gives
0.12. In a steady-wind physics check, a free body moved 0.36 m in four seconds
with the earlier configuration and 2.63 m with the corrected one. A second
body with wind disabled stayed in place. The precision flight now uses
vehicle attitude when calculating horizontal marker error during a tilted hover.
In the rerun of the 3–9 m/s preset, mean westward thrust tilt during the last
three seconds of Precision Loiter rose from 0.25° to 2.20°. The Iris finished
loiter 0.13 m from the drop tag and touched down 0.15 m from the pad center.
The corrected steady-wind test landed within 0.01 m of the center. Both runs
tracked both pad tags and disarmed. Evidence is in ignored
`simulation/logs/drone-precision/flight-sXdOxS/` and
`simulation/logs/drone-precision/flight-mBXEXV/`.

The optional moving recovery deck drifted 1.10 m east and back after takeoff.
In a calm full-course GUI run, the Iris returned to GPS home by RTL, tracked
both deck tags in LAND, and touched down 0.12 m from the live deck center.
Gazebo ground truth showed the disarmed Iris still resting on the deck as it
moved another 0.39 m. Evidence is in ignored
`simulation/logs/drone-precision/flight-gx3aGJ/`. A second run combined the
deck with 3–9 m/s gusts. Touchdown error was 0.13 m and the disarmed Iris
rode the deck for a further 0.66 m. Evidence is in ignored
`simulation/logs/drone-precision/flight-ZFzhAM/`.

After extracting the landing vision, regression tests confirmed that IDs 0 and 1
resolve to the same pad center, forward and right offsets have the expected
signs, and missing, repeated, or stale frames produce no landing measurement.
In one saved Gazebo image, the two independently solved offsets differed by
0.003 m horizontally and 0.010 m in depth. On the full competition scene, the
stationary-pad rerun tracked both IDs during LAND and disarmed within 0.001 m
of the pad center. Evidence is in ignored
`simulation/logs/drone-precision/flight-97kWko/`.
The moving-deck rerun with gusts also tracked both pad IDs, disarmed 0.158 m
from the deck center, and stayed on the deck as it moved a further 0.099 m.
Evidence is in ignored `simulation/logs/drone-precision/flight-RrFol6/`.

## Standalone Wild Thumper simulator

The Wild Thumper image passed Gazebo SDF validation and started with the
RTX 4050 as the OpenGL renderer. Its readiness check observed advancing
Gazebo physics, an ArduPilot ground-rover heartbeat, and a fresh GPS fix.
BlueBoat rejected a launch while the rover held the shared simulator ports.
Evidence is in ignored `simulation/logs/rover-sitl/20261206T185606Z-kOpPIC/`.
This check covers simulator startup and the port guard. Use an external MAVLink
ground station for the standalone rover.
