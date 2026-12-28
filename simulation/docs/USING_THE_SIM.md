# Using the simulator

## Start and stop

Run from the host terminal (QGroundControl is optional):

```bash
make run
```

The terminal menu first asks for water: **calm** (default), **normal waves**, or
**harsh waves**. Then choose the scene: open water, harbor/dock, single
buoy, red/green gate, multiple buoys, repeated red buoys, slalom regression, competition (default), or camera only. Type
`q` at any prompt to cancel before startup. Invalid answers are re-prompted.
The water choice applies independently to every scene, including buoy scenes.
Presets reuse the existing regular-wave settings: calm amplitude 0 m / period
6 s; normal 0.08 m / 3 s; harsh 0.25 m / 3 s. These are simulation presets,
not calibrated sea-state classifications. Both physics and surface rendering
use the selected parameters. Source world files are never overwritten.

For legacy buoy scenarios, enter an optional integer seed to randomize buoy poses
reproducibly, or leave it blank for the fixed layout. Competition has no jitter; a seed leaves it unchanged. Cameras default to off;
choose on to select single or dual camera layout. The menu also selects telemetry
at 4 (default), 10 or 20 Hz. Environment values skip their corresponding prompts.
The launcher prints all resolved settings before Docker startup. `SIM_GPU` and
`CAMERA_FPS` remain environment controls documented by `scripts/run.sh --help`.
An explicit `BOAT_MODEL=single|dual` enables cameras unless `CAMERAS` is supplied.
See [camera boat selection](DUAL_CAMERA.md).

Competition layout randomization uses the separate `COURSE_SEED` controls below;
the menu's legacy `BUOY_SEED` still leaves the fixed competition layout unchanged.

Commands with an explicit `WORLD` or `SCENARIO` skip the menu. Non-terminal
launches (redirected input or output) use calm water, cameras off and competition and never
prompt. Use `./scripts/run.sh --non-interactive` for default startup without a
menu in a terminal. Builds and `make down` also never prompt.

For explicit launches, combine water with a scene:

```bash
CAMERAS=on BOAT_MODEL=dual WATER=calm SCENARIO=gate make run
WATER=normal SCENARIO=multi make run
WATER=calm SCENARIO=slalom make run
WATER=harsh WORLD=blueboat_harbor.sdf make run
```

Without `WATER`, all launches use calm water. Setting only `WATER` in an interactive terminal
skips the water question and opens scene selection. Generated water worlds live
under `logs/generated-worlds/`; each run records the chosen preset in its separate
`water.json`.
Water rendering and menu behavior are covered by retained simulator tests.

Gazebo starts first. The launcher waits for an advancing world clock and the
BlueBoat odometry topic before starting Rover SITL. QGroundControl receives
MAVLink on UDP `14550`; student software independently receives it on `14551`.

Stop the attached simulation with `Ctrl+C`. If the terminal was closed or the
Compose display was detached, use `make down`.

## Random full-course layouts

From `simulation/`, generate a preview without starting or replacing any runtime:

```bash
make random-course SEED=45
```

Open the printed `preview.html` path in your browser. It shows the full course
with north up and offers the GPS observations download. In the GCS, import
`simulation/logs/random-courses/moderate-seed-45/observations.json`, review the map,
then **Compile course → Confirm tasks**. All 29 objects are retained, with colors
and classifications but shuffled opaque IDs and no task labels or assignments.
The import is synthetic, with unverified survey age and no execution authority.

Change the seed for another repeatable layout, or choose a variation level:

```bash
make random-course SEED=46 VARIATION=mild
make random-course SEED=47 VARIATION=strong CHECK=1
make random-course SEED=48 VARIATION=moderate ROTATION=73
```

`CHECK=1` also writes `compile-check.json`: unhinted compiler output, the rank
of the intended joint interpretation and per-task ranks, and search limits.
A missing rank means the intended assignment was absent from the returned set;
it does not prove an impossible layout. Truncated searches do not establish
uniqueness or optimality. The generator does not consult the compiler when
accepting a layout. Separate `truth.json` is for evaluation only.

The same seed, variation, source and generator version reproduce the layout.
Generated bundles refuse to overwrite an existing directory; use another seed
or `python3 scripts/generate_course.py --seed 45 --output logs/random-courses/repeat-45`
to regenerate it separately. The manifest records the source hash, generation
version, accepted sample, rotation and variation parameters. `world.sdf` and
`manifest.json` describe the matching rendered collision geometry; they are not
an active, aligned simulator export.

To run the matching course in Gazebo, stop your current simulation first, then:

```bash
SCENARIO=competition COURSE_SEED=45 COURSE_VARIATION=moderate WATER=calm make run
```

Add `COURSE_ROTATION_DEG=73` only when the preview used `ROTATION=73`.
Otherwise rotation is sampled across 0–360 degrees from the seed. The boat
stays at world (0,0), heading west; its starting heading is independent of course
rotation. Existing cameras, dynamics, firmware parameters, geographic reference
and MAVLink ports are unchanged. The default launch without `COURSE_SEED` is
still the fixed competition map. Do not combine `COURSE_SEED` with `BUOY_SEED`.
Actual movement testing uses the normal active-scene alignment/export workflow;
do not substitute the preview's synthetic observations for verified scene identity.

Variation bounds are exploratory development assumptions, not competition rules,
placement tolerances or measured GPS accuracy:

| Variation | Nominal centreline spacing / channel width variation | Local bend per step | Lateral / along-edge stagger | Gate skew | Connection angle deviation |
| --- | --- | --- | --- | --- | --- |
| mild | ±10% | ±5° | ±0.4 m | ±8° | ±15° |
| moderate | ±20% | ±10° | ±0.9 m | ±18° | ±30° |
| strong | ±30% | ±18° | ±1.5 m | ±30° | ±50° |

Slalom steps and channel sections start from 30 ft; channel widths from 40 ft.
Each gate independently varies the simulator's provisional 4 m width by the
same percentage; this is not a compiler requirement. Stagger can change final
measured distances beyond the centreline sampling percentage. The channel turns
independently relative to the final slalom heading, rather than requiring a
right angle. Towers follow their local channel edges. Other tasks remain rigid
groups attached to the channel exit, and all prop yaw angles/footprints and
station annotations rotate with the scene.

Whole samples are rejected for crossing/degenerate geometry, physical surface
separation below 0.5 m, objects within a 1.5 m spawn envelope plus that separation,
or object centres outside a 120 m radius. Generation tries at most 100 samples
and fails explicitly. These geometric checks do not establish a feasible route
at your selected buffer or dynamic whole-hull clearance. No route, approval,
vehicle command, missing detection or survey error is generated. For observation
error experiments, use the separate survey-error tooling below against fixed
simulator truth.

## Prove autonomous movement

Keep `make run` active and open a second terminal in the project directory:

```bash
make smoke
```

The test runs inside the simulator container and:

1. confirms an ArduPilot surface-boat heartbeat;
2. confirms the official BlueBoat parameters;
3. switches to Guided and arms;
4. commands a target about 12 m north;
5. verifies meaningful motion and arrival;
6. verifies Hold settles the boat;
7. commands RTL, returns to the starting area, and disarms.

The test prints the stage and live distances. A timeout is a failure, not a
pass. On failure it attempts to enter Hold and disarm before returning.

## Keyboard control through pymavlink

Keep `make run` active and run `make teleop` in another host terminal. It uses
UDP `14551` directly and selects ACRO from any starting mode. QGroundControl
is optional; mode changes and arming are handled by the script.

| Key | Action |
| --- | --- |
| R | Select ACRO and request arming, or resume if already armed |
| W / S | Hold to move forward / reverse |
| A / D | Hold to steer left / right; combine with W or S |
| Shift | Hold for higher speed and turn rate |
| H | Enter HOLD and stop keyboard movement; keep the current arming state |
| M | Select ACRO to resume keyboard control; does not arm |
| X | Request HOLD and disarm |
| Q / Ctrl+C | Exit, request HOLD and disarm, then release RC overrides |

Begin with R, wait for the printed armed/ACRO confirmation, then press movement
keys. Release and press movement keys again after a mode or arming change.
Releasing all movement keys sends neutral throttle and steering. The script
confirms mode and arming through FCU heartbeats and prints arming rejections and
FCU status messages. Pre-arm checks remain enabled; resolve a rejection and
press R to retry.

WASD drives in ACRO, where steering controls turn rate and throttle controls
speed. An external mode change or disarm pauses keyboard movement; use R or M
to take control again. Losing the FCU heartbeat ends teleop and attempts the
same HOLD/disarm cleanup; the script reports if it cannot confirm that state.
Only one program should use the student UDP endpoint at a time, so exit teleop
before running `make smoke`.

The current keyboard reader uses Linux `/dev/input/event*` devices passed into
the teleop container by the Makefile. Run it on the simulator host with a
connected keyboard.

## Manual control with QGroundControl

QGroundControl should show a surface boat rather than an aircraft. Use its Fly
view to inspect position, heading, speed, arming state, and mode. The simulated
vehicle supports normal Rover/Boat modes such as Manual, Guided, Hold, Auto,
and RTL.

Use the same safety habit as a physical platform: begin disarmed, verify the
selected mode, and keep a clear stop or Hold action available before arming.

## Calm-water troubleshooting

The source waves world uses a regular 0.08 m wave; launches default to calm. To remove wave motion without
removing buoyancy or hydrodynamic forces:

```bash
WORLD=blueboat_calm.sdf make run
```

## Rough-water dock practice

Start the optional harbor world with:

```bash
WORLD=blueboat_harbor.sdf make run
```

This world increases wave amplitude from 0.08 m to 0.25 m and starts BlueBoat
roughly 11 m north of a fixed 18 m dock. The wooden deck and its three pilings
have collision geometry. Yellow edge strips make the dock easier to
distinguish in the Gazebo camera.

Use this world for manual docking, Guided targets near the dock, controller
tuning, or future vision work. Run the automated acceptance test in the
default mild-wave world because its timing and distance thresholds were tuned
for that baseline.

## Logs and state

Historical ROS bag recordings are not required by the current simulator or GCS
and can be deleted when no longer needed. The old Monitor-dependent record/replay
tooling was removed during migration.

Every run writes:

- `gazebo-<timestamp>.log` for physics, rendering, and plugins;
- `sim-vehicle-<timestamp>.log` for SITL/MAVProxy startup;
- `ardurover-<timestamp>.log` for raw Rover controller output;
- `mavlink-<timestamp>.tlog` for MAVLink telemetry;
- `last-run.txt` identifying the active run's files.

`logs/state/eeprom.bin` preserves parameters between containers. Reset it on a
single start with `WIPE_PARAMS=1 make run`.

For storage cleanup, stop the simulator and any recording process first. Old
console logs, MAVLink `.tlog`/`.tlog.raw` files, DataFlash `logs/state/logs/*.BIN`
files and renderer logs/caches are disposable unless needed for an investigation.
Keep the saved EEPROM, GCS data under `logs/gcs/`, calibration/profiles, final
acceptance evidence and the newest course snapshot. Old startup attempts,
exploratory run folders and superseded boat sessions do not all need to be kept,
including historical examples mentioned in `docs/milestone1.md`. The retained
generic runs are the three frozen slalom passes and the newest course snapshot;
final survey/return qualifications remain in their component evidence folders.
Do not delete the entire `logs/` or `logs/state/` directory.

All worlds/scenarios share `config/blueboat.parm`; there is no slalom-specific
parameter selection. It retains boat frame class, 2.0 m/s cruise/default waypoint
speed and 50% cruise throttle, with steering FF=0.8, speed P=1.6 / I=0.05,
WP_RADIUS=0.2 m, WP_ACCEL=0.5, WP_JERK=1, WP_PIVOT_ANGLE=30 degrees and
WP_PIVOT_RATE=60 degrees/s. Sharp heading changes can trigger a pivot turn in
place. Mission target speed remains a separate GCS setting.

The file supplies simulator defaults; previously saved EEPROM settings can
override defaults. Rebuild after editing the file and explicitly apply/read back
changes to an existing simulator, or reset EEPROM only when intending to discard
its saved settings. Controller tuning is simulation-only and does not qualify
the physical boat. Historical logs retain the configuration used by each run.

### Development telemetry rate

The retained MAVProxy default is 4 Hz. For the measured higher-speed milestone
profiles, explicitly select the matching telemetry rate:

```bash
MAVLINK_STREAMRATE=20 CAMERAS=off WATER=calm SCENARIO=slalom make run
```

Allowed values are 4, 10 and 20 Hz. This changes telemetry delivery, not model
dynamics or controller gains. MAVProxy periodically enforces its launcher rate;
a client message-interval ACK alone does not prove sustained delivery at another
rate. Simulation calibration tools can verify observed source frame spacing. Record
the selected rate with the run and use the profile's measured rate. Physical
vehicle networking and bandwidth acceptance remain outside this simulation test.

Simulation experiment helpers `scripts/calibrate.py` and
`scripts/measured_profiles.py` own tuning measurements and gain/firmware checks.
`scripts/profile_settings.py apply|restore <profile.json> --state <state.json>`
saves/readbacks originals and explicitly applies/restores measured settings;
`apply` also requires `--baseline-position-hz 4|10|20`. Store state under `logs/`.
Run these tools in the boat image with boat source on `PYTHONPATH` and the
simulator scripts/logs mounted; they reuse the executor solely as a MAVLink
test client.
They require exclusive MAVLink ownership with the boat service stopped. They are
not part of mission upload/start. Existing controller defaults are unchanged.

## Test live GCS tracking

This checks simulator → MAVLink → GCS backend → browser movement/heading using
keyboard control. It needs no measured mission profile or route approval.

1. From `simulation/`, run
   `CAMERAS=off WATER=calm SCENARIO=slalom make run` and wait for readiness.
   Use the canonical image built from this checkout; see [setup](SETUP.md).
   Leave the boat app stopped: teleop owns UDP 14551. Close QGC on UDP 14550
   or give it a separate forwarded output; that port belongs to GCS telemetry.
2. From the repository root, run `make -C gcs build` (if needed), then
   `make -C gcs run`. Open <http://localhost:8080>. The boat marker needs no
   imported course map, though manual panning/zooming may be necessary.
   Expect **Live boat position**, an amber boat with bow/arrow and heading label.
   **Boat mission API stale / unavailable** is expected with the boat stopped.
   The symbol has fixed screen size and does not represent hull clearance.
3. Check `curl -s http://localhost:8080/api/telemetry | python3 -m json.tool`
   if needed. Expect `connection_state: live`, `stale: false`, current
   coordinates and fresh heartbeat/position ages. Events stream at 5 Hz from
   `/api/telemetry/events`.
4. From `simulation/`, run `make teleop`. R selects ACRO and requests arming;
   wait for confirmation, then W/S moves and A/D steers. Release for neutral.
   H requests HOLD. Observe position and heading in Gazebo and the browser.
   Unknown heading uses a question-mark circle. The host keyboard reader can
   receive keys with other windows focused: exit with Q before typing elsewhere.
5. Q exits teleop and requests HOLD/disarm; confirm disarm. Run `make down`
   from `simulation/`. Within roughly 3 s the marker should grey at its last
   known position. Restart with the same launch settings; fresh telemetry should
   recover without movement commands, possibly briefly clearing cached position.
6. Stop with confirmed disarm and `make down` in `simulation/`, then
   `make -C gcs down` from the repository root.

Autonomous Upload/Start uses the boat app and explicit GCS route approval.
Target speed and total clearance buffer are GCS settings; no profile staging or
geometry identity is required. ArduPilot tuning remains simulator configuration.
Historical measured-profile acceptance used explicit tuning and telemetry; see
[milestone reproduction](../../docs/milestone1.md#implementation-and-reproduction).
Radio setup is in the [GCS guide](../../gcs/README.md#live-map-telemetry);
physical radio operation remains unverified.

## Imperfect-survey and continuous-run developer tools

These tools add no normal GCS controls and leave `make run` unchanged. Run from
`simulation/`. Inputs/outputs belong under ignored `logs/`. Supply a reviewed
competition `run_draft` JSON containing explicit task setups, selected tasks,
common boundary/settings, start, full attempt and execution budget. Do not use
previously generated waypoints as task setup. For offline planning set
`attempt.start_source` to `manual`. After reviewing a run in the GCS, capture its
explicit inputs without sending vehicle commands:

```bash
curl -fsS http://localhost:8080/api/workspace | python3 -c \
  'import json,sys; print(json.dumps(json.load(sys.stdin)["run_draft"], indent=2))' \
  > logs/reviewed-run-input.json
```

The test fixture must explicitly decide
whether a channel polygon is fixed surveyed water or derived from its reviewed
chain IDs (`channel: []`); fixed boundary conflicts are normal rejections.

```bash
python3 scripts/survey_scenarios.py \
  --source ../gcs/examples/competition-gps-map.json \
  --output logs/survey-sweep --sweep
python3 scripts/survey_runner.py plan \
  --surveys logs/survey-sweep --run-input logs/reviewed-run-input.json \
  --output logs/survey-planning
python3 scripts/survey_runner.py execute \
  --case logs/survey-planning/offset-0-seed-0 \
  --output logs/survey-baseline-1 --disconnect-gcs
```

The sweep covers common offsets and bounded independent errors at 0, 0.25, 0.5,
1 and 2 m, each with seeds 0–2 (30 cases). Single scenarios support `--seed`,
`--offset-m`, `--point-error-m`, `--remove-hints`, `--missing ID ...`, and
`--age-s` with an explicit reproducible `--as-of` ISO timestamp. The generator
retains the source, fixed geographic reference, capture time and every applied
change. Missing classification leaves ordinary unknown point obstacles. Missing
assigned objects fail through normal planner validation, without truth-based
repair. These are stress inputs, not expected GPS/drone accuracy claims.

Execution refuses active Maritime/operator containers or native simulator
processes and holds the simulator launcher lock. It starts named private-network
simulator/boat/GCS containers with isolated workspaces/state; only preview port
8082 is published on loopback (`--port` changes it). No physical object moves,
controller parameters, dynamics, source pins or normal workspaces are changed.
It archives source hashes/diff, image identities, inputs, planning outcome,
approval, upload/readback and raw physics evidence. It never forces rejected
planning cases into execution. Use `--interrupt-after-s 20` in a separate run to
exercise Stop and rejection of a repeated Start. Each run cleans up only its own
containers. Keep rejected operation/pre-arm evidence separately from movement.

The independent evaluator consumes physical scene snapshots and explicit task
assignments, including every obstacle footprint and whole-hull passages. It
checks ≥0.25 m hull clearance, no contacts, ordered passages, channel containment
and final position within 1 m at ≤0.2 m/s for 5 s. Missing physics or verified
contact evidence yields **inconclusive**. Unless `--contact-proof` is supplied,
the runner qualifies the recorder after the mission window using deliberate
**disarmed** contact and restores the boat pose before cleanup. This has no
steering role. A map-valid route can fail physical evaluation.

Development acceptance settings are 0.5 m/s; 1.8 m hard / 3 m preferred point
buffers; tower 1.8 m hard / 10 m soft, strength 10. Operator settings are preserved.
Three consecutive baseline combined successes, a representative 0.25 m common
offset and a bounded point-error execution are required for the new movement
acceptance. Read `docs/milestone1.md` for the actual results; static checks or
mission upload alone do not establish acceptance.

### Ordered runs and reviewed return evaluation

The survey runner also accepts Run builder `planning_mode: "run"` drafts with
ordered `steps` and instance IDs. Its session client imports explicitly, saves
the current revision, generates, validates, approves, uploads/readbacks and starts.
Legacy fixed-order case inputs are converted to explicit instances for this
client; the GCS never loads saved planner state. Use the full competition map.

```bash
# From simulation/: CASE contains survey.json and a successful generation.json.
python3 scripts/survey_runner.py execute --case "$CASE" \
  --output logs/run-builder-return --port 8084 --return-after-complete
python3 scripts/survey_runner.py execute --case "$CHANNEL_CASE" \
  --output logs/run-builder-channel-return --port 8085 --return-inside-channel
```

`--return-after-s N` requests a reviewed return during a task;
`--return-inside-channel` triggers from a fresh reported position safely inside
reviewed water. The test sends Stop, proves repeated outbound Start is rejected,
prepares/validates/approves the return, explicitly disarms, uploads/readbacks and
starts it. Outbound interruption is not task completion. Independent evaluation
names passages by card instance, limits containment to each channel's own
entry/exit, and checks return escape/settling separately without awarding task
passage credit. Missing physics or fresh per-runtime contact proof remains
inconclusive. Every result and source/image identity stays under ignored logs.

The default launcher still refuses an active operator stack. For an intentional
parallel test, `--parallel-isolated` uses an output-scoped launcher lock, a fresh
Docker bridge network namespace, unique Gazebo partition, separate ROS process
space and chosen loopback HTTP port. It never attaches to host/operator vehicle
ports or changes the operator stack. Use distinct output paths/ports. The test
cleans up only the containers it created. No controller gains, source pins,
calibration, firmware parameters or normal `make run` defaults change.

## Iris drone over the full course

The standalone Iris simulator runs the full competition course with ground
ArUco tags and roof tags on the Evade towers. See the
[SAM drone simulator guide](../../docs/SAM_Drone_Sim_Usage.md) for startup,
flight controls, marker sizes and camera topics.

### Record an overlapping survey

Start a fresh dedicated Iris simulator and verify its camera. From
`simulation/`, run the following once per flight. This commands simulated
takeoff, a 4.5 m survey and landing. The recorder writes RGB frames,
decoded tags and telemetry under the current `logs/drone-sitl/` run.
Keep the console disconnected from the same MAVLink port.

```bash
docker compose -f drone/compose.yaml exec -T drone python3 - --pattern overlap < drone/survey_strips.py
```

Verify landing and disarm before shutting down the simulator. Use a fresh
run for another pattern (`control` or `dogleg`). Only course buoy IDs count
toward survey coverage. The takeoff markers are excluded.

## Standalone Wild Thumper rover

From `simulation/` on the graphical desktop:

```bash
make rover-build
make rover-run
make rover-logs
make rover-smoke  # with the boat app running from make -C ../boat sim
make rover-down
```

Build the BlueBoat base image with `make build` first if it is missing.
`make rover-run` opens Gazebo on the flat Wild Thumper course and starts
ArduPilot Rover SITL. It prefers NVIDIA when the Docker runtime probe succeeds.
Use `SIM_GPU=mesa make rover-run` for Mesa graphics,
`SOFTWARE_RENDERING=1 make rover-run` for CPU rendering, or
`ROVER_HEADLESS=1 make rover-run` to start without the GUI.

The rover and BlueBoat use the same host physics and MAVLink ports. Stop one
before starting the other. The rover publishes MAVLink on UDP 14550 and 14551
and writes each run under `logs/rover-sitl/`. The boat application also accepts
the ArduPilot ground-rover heartbeat. With the boat API running on loopback
port 8091, `make rover-smoke` runs a short northbound mission in the flat world,
checks GPS and Gazebo displacement, and verifies armed LOITER, replacement
upload and Stop in HOLD. It leaves the rover armed in HOLD. Use `make -C ../boat
disarm` when finished.
