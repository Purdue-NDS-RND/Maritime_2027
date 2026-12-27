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

Existing recordings are retained in `logs/recordings/`; the old Monitor-dependent
record/replay tooling was removed during migration.

Every run writes:

- `gazebo-<timestamp>.log` for physics, rendering, and plugins;
- `sim-vehicle-<timestamp>.log` for SITL/MAVProxy startup;
- `ardurover-<timestamp>.log` for raw Rover controller output;
- `mavlink-<timestamp>.tlog` for MAVLink telemetry;
- `last-run.txt` identifying the active run's files.

`logs/state/eeprom.bin` preserves parameters between containers. Reset it on a
single start with `WIPE_PARAMS=1 make run`.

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

## Paired survey validation

Run from the repository root on a simulator host with Docker Compose, uv,
Node and the [normal image prerequisites](../../docs/SAM_Drone_Sim_Usage.md).
Use a fresh output directory. Keep the raw evidence under ignored
`simulation/logs/`. The [v2 results](../../REVISIONS.md#v2-validation)
used the existing local images. To build missing images use
`make -C simulation build`, `make -C simulation drone-build`,
`make -C boat build` and `make -C gcs build`. Check out the desired revision
before preparing the environments. The baseline below requires its Git object.

```bash
set -e
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r drone/requirements-test.txt -e ./drone \
  -r gcs/requirements.txt -r gcs/requirements-test.txt
export OPENBLAS_NUM_THREADS=1 PYTHONPATH=.
survey_python() { uv run --no-project --python .venv/bin/python python "$@"; }
(cd gcs/frontend && npm ci && npm test && npm run build)
make -C boat validate test
make -C simulation validate drone-validate
docker compose -f gcs/container/compose.yaml config --quiet
survey_python -m pytest drone/tests -q
survey_python -m pytest gcs/tests -q
PYTHONPATH=boat:gcs/tests:. survey_python -m pytest simulation/tests \
  --ignore=simulation/tests/test_contact_recording.py -q
docker run --rm --network none -v "$PWD/simulation/tests:/tests:ro" \
  --entrypoint python3 maritime-sim:latest -m unittest discover -s /tests -p test_contact_recording.py
L=simulation/logs/v2
mkdir -p "$L"
BASE=$(mktemp -d)
git archive a62a2174369c82455c081b2e0e46e95e30b05648 | tar -x -C "$BASE"
```

Use the dedicated Iris simulator only. The following flight commands arm
ArduCopter SITL, fly two strips at a commanded 4.5 m and request LAND.
Wait for the disarm message. The container uses its own Gazebo Python
bindings. Keep the PNGs, tag records, calibration info and SITL navigation
together. Use an existing recording instead by setting `REC` and skipping
the flight block.

```bash
SOFTWARE_RENDERING=1 make -C simulation drone-run
make -C simulation drone-camera
(
  cd simulation
  docker compose -f drone/compose.yaml exec -T drone gz topic -e \
    -t /iris/down_camera/camera_info -n 1 > logs/v2/caminfo
  cp drone/survey_strips.py logs/drone-sitl/flight.py
  docker compose -f drone/compose.yaml exec -T drone python3 /sim/flight.py > logs/v2/flight.log
)
REC=simulation/logs/drone-sitl/$(cat simulation/logs/drone-sitl/latest-run.txt)
make -C simulation drone-down
```

Compare the full RGB dimensions, camera info, zero distortion, SDF extrinsics
and pixel domain before replay. Flight timing, tag visibility and SITL sensor
noise can differ on another run. For the manual comparison replace the seven
picks in `survey_reference.py` with visual picks from the same two saved frames
of your recording and update the image stamps. The checked-in coordinates
are specific to `20261225T175025Z-lABzjZ`. Omit `--recording "$REC"` for
generated pixels only and exclude the two rendered rows from the boat list.

```bash
survey_python simulation/scripts/survey_matrix.py "$L/replays" --baseline "$BASE" \
  --recording "$REC" --workers 3
survey_python simulation/scripts/survey_reference.py "$REC" "$L/replays/rendered/session" > "$L/pixels.json"
survey_python simulation/scripts/survey_compare.py "$L" --plan all ideal > "$L/compare.log"
JOBS=3 simulation/scripts/survey_series.sh "$L" > "$L/series.log"
survey_python simulation/scripts/survey_results.py "$L"
```

The matrix runs the archived and current Python processing cores in separate
worker pools. Inspect each `performance.json` for its module path. The
operator card fixtures contain starts, finishes, assignments and settings.
The planner derives waypoints. The simulated gate sheet and manual prop
measurements are in `survey_compare.py`. Ideal controls use a separate map.
Only the mounted SITL test entrypoint accepts the exact read-only synthetic
fixture in the private simulation stack. Do not mount it in a field service.

The series file specifies port, layout, map, task and water preset. Default
`JOBS=1` is safer on loaded machines. Use only free loopback ports. Inspect
`series.log`, per-port logs and each `motion/*/report.json` even after a normal
batch exit. Existing output directories are skipped, including failures.
Pass an alternate five-column file as the second argument for a subset.
The runner waits for fresh navigation. For Channel on the fixed and held-out
layouts it moves the disarmed boat to the card start in simulation and waits
for the estimate to follow. Only seed 45 Gate and Channel use a live start in
the primary series. Boat control, upload verification and independent physics
checks remain active. The final, disarmed collision probe checks contact
recording outside the scored interval.

The secondary live-start run below keeps the initial harsh-water refusal.
Rerun the last aggregation command after any additional motion trials.

```bash
survey_python simulation/scripts/survey_runner.py execute --parallel-isolated \
  --streamrate 10 --port 18227 --scenario "$L/seed93/scenario.json" \
  --case "$L/seed93/013-adjusted-gate" --output "$L/motion/seed93-013-adjusted-gate-live" \
  --water harsh --synthetic-fixture
survey_python simulation/scripts/survey_results.py "$L"
```

Inspect `replays/<case>/{session,faults.json,scores.json}`, the baseline and
raw report, decision, observation and performance files, and `raw/fit.json`.
Each layout holds the reviewed survey and planned generation for each card.
Each motion directory holds source and image identities, operation results,
vehicle observations and, when available, contact proof, physics evidence
and independent evaluation. Keep these large artifacts local. The aggregated
tables are `paired.csv` and `motion.csv`.

For the original review numbers use the archived files and the same
environment from the first block. This runs the original embedded probe
including its ENU mismatch check.

```bash
VENV="$PWD/.venv"
(
  cd "$BASE"
  sed -n '344,427p' REVISIONS.md | PYTHONPATH=drone:. uv run --no-project --python "$VENV/bin/python" python -
)
```

For the reduced-load repeats and live-start diagnostics, wait for the
primary series to finish. These use distinct output names and keep the
same cards, physics, controller and limits. Only the two held-out Slalom
repeats change the start source from the original series.

One operator intervention matters for reproduction. The harsh live retry
drifted in HOLD without settling. After more than 120 simulated seconds
in that state the operator used `POST /api/stop` on the isolated GCS
at port 18229. Before repeating this intervention, match the current
simulator container ID and published port to `containers.json`, verify
the active mission against the saved approval and confirm the boat
remains outside its finish radius. The saved `operator-stop.json` holds
the status, receipt and HOLD confirmation. The scripts leave the full
timeout active in the absence of this intervention.

```bash
export OPENBLAS_NUM_THREADS=1
L=simulation/logs/v2
secondary_case() {
  local port=$1 layout=$2 case_id=$3 suffix=$4 preset=$5
  shift 5
  echo "Running $layout-$case_id-$suffix"
  uv run --no-project --python .venv/bin/python python simulation/scripts/survey_runner.py execute \
    --parallel-isolated --streamrate 10 --port "$port" --scenario "$L/$layout/scenario.json" \
    --case "$L/$layout/$case_id" --output "$L/motion/$layout-$case_id-$suffix" \
    --water "$preset" --synthetic-fixture "$@" > "$L/$port.log" 2>&1 || echo "Inspect $port.log"
}
secondary_case 18228 built-in 001-raw-channel retry normal --manual-start --spawn-at-start &
secondary_case 18229 seed93 013-adjusted-gate live-retry harsh &
wait
secondary_case 18230 seed72 010-raw-slalom live calm &
secondary_case 18231 seed93 014-raw-slalom live calm &
wait
survey_python simulation/scripts/survey_results.py "$L"
```

The original launcher exited early after it was edited mid-run. For that
session only, the following commands repeated the unfinished Channel pair
after the interrupted directory was preserved with an `-interrupted` suffix.
The seed 93 mission had already finished, disarmed and recorded contact proof.
This is the exact independent rescore over its saved session window. Use
the timestamps of the actual recording for any other trial.

```bash
tail -2 simulation/scripts/survey_series.txt > "$L/repeat-channel.txt"
JOBS=2 simulation/scripts/survey_series.sh "$L" "$L/repeat-channel.txt"
D="$L/motion/seed93-014-adjusted-channel"
survey_python simulation/scripts/evaluate_run.py --recording "$D/physics.jsonl.gz" \
  --footprint "$D/hull-footprint.json" --course "$D/evaluation-course.json" \
  --output "$D/evaluation.json" --start-s 60.899 --end-s 131.882
```

## V3 multi-view experiments

Start in the project root. Use the environment, tests and images in
[paired survey validation](#paired-survey-validation). Stop before setting L.
Run on an idle simulator host. The commands use the recordings from
[the comparison](../../REVISIONS.md#v3-survey-comparison). Choose a fresh
output path. No command here targets a physical vehicle.

```bash
set -e
export OPENBLAS_NUM_THREADS=1 PYTHONPATH=.:boat:gcs/tests
survey_python() { uv run --no-project --python .venv/bin/python python "$@"; }
L=simulation/logs/v3-repeat
mkdir "$L"
BASE=$(mktemp -d)
git archive c47e8d75497a19e6649431025b54a4ab4b7c0f8a | tar -x -C "$BASE"
R=simulation/logs/drone-sitl/20261225T175025Z-lABzjZ
DOG=simulation/logs/drone-sitl/20261227T054704Z-gShJWe
OVER=simulation/logs/drone-sitl/20261227T060137Z-L5WvWA
survey_python simulation/scripts/survey_matrix.py "$L/replays" --baseline "$BASE" --recording "$R" --workers 3
survey_python simulation/scripts/survey_reference.py "$R" "$L/replays/rendered/session" > "$L/pixels.json"
survey_python simulation/scripts/survey_compare.py "$L" --plan all ideal > "$L/compare.log"
survey_python simulation/scripts/survey_v3.py "$L" --workers 2
survey_python simulation/scripts/survey_routes.py "$L/extra"
survey_python simulation/scripts/survey_routes.py "$L/area" --extended
survey_python simulation/scripts/survey_v3.py "$L/live" --dogleg "$DOG" --overlap "$OVER"
survey_python simulation/scripts/survey_sensitivity.py "$L"
survey_python simulation/scripts/survey_sensitivity.py "$L" --budget
for part in extra area sensitivity budget; do
  survey_python simulation/scripts/survey_v3.py "$L/$part" --workers 2
done
# Freeze all choices before opening the final layout.
survey_python simulation/scripts/survey_routes.py "$L/final" --final
survey_python simulation/scripts/survey_v3.py "$L/final"
survey_python simulation/scripts/survey_summary.py "$L"
survey_python simulation/scripts/survey_summary.py "$L" --distance
```

The numbered control is **raw**. The historical matrix name **baseline**
omits the v2 simulation profile. To compare track lists directly to the
archived, profiled interpreter, run the following in the same shell.

```bash
PYTHONPATH="$BASE/drone:$BASE/simulation/scripts:$PYTHONPATH" survey_python - "$L" "$BASE" <<'PY'
import sys,json,shutil
from pathlib import Path
from survey_matrix import run_core
root,base=map(Path,sys.argv[1:])
for name in ('001','024','028','rendered','dogleg','overlap'):
    directory=root/'live' if name in ('dogleg','overlap') else root
    d=root/'independent'/name
    shutil.copytree(directory/'replays'/name/'session',d/'session')
    run_core((d,'raw'))
    assert Path(json.loads((d/'raw/performance.json').read_text())['core']).is_relative_to(base.resolve())
    assert json.loads((d/'raw/report.json').read_text())['tracks']==json.loads((directory/'results'/name/'raw/report.json').read_text())['tracks']
    print(name,'archived v2 identical',flush=True)
PY
```

### New recordings

For a new recording follow the dedicated Iris flight block above. Change
the log destinations to the fresh directory and copy the current
`simulation/drone/survey_strips.py` under an unused name in the shared
`logs/drone-sitl` volume. For each run start a fresh stack, check the
camera, then run one command below from `simulation/` before drone-down.
Supply the resulting directory as R, DOG or OVER. Re-mark the manual pixels
for a new control. Never reuse a recording directory for a second flight.

```bash
docker compose -f drone/compose.yaml exec -T drone python3 /sim/flight.py --pattern control
docker compose -f drone/compose.yaml exec -T drone python3 /sim/v3-flight.py --pattern dogleg
docker compose -f drone/compose.yaml exec -T drone python3 /sim/v3-overlap.py --pattern overlap
```

Keep the complete camera info and check for `landed, disarmed`. If arming
fails, inspect the pre-arm messages and vehicle state. Never skip checks.
The two new patterns wait for at least 35 seconds of FCU uptime. They use
ordinary GUIDED position targets. Only the generated paths prescribe speed.

The separate shape test has no FCU. Run from the repository root. It needs
the drone image. Inspect the frame and check visual marks before scoring.

```bash
survey_python simulation/drone/shape_fixture.py "$L/shape"
docker run --rm --network none --cpus 1.5 --user "$(id -u):$(id -g)" -v "$PWD/$L/shape:/sim" -e GZ_PARTITION=v3_hemisphere -e LP_NUM_THREADS=1 -e LIBGL_ALWAYS_SOFTWARE=1 -e HOME=/tmp -e PYTHONPATH=/opt/drone --entrypoint bash maritime-drone-sitl:latest -ec 'gz sdf -k fixture.sdf; gz sim -s -r --headless-rendering fixture.sdf > gazebo.log 2>&1 & sim=$!; trap "kill $sim" EXIT; python3 -c "from camera_check import frames,cv2; from itertools import islice; stamp,rgb=next(islice(frames(60),5,None)); print(stamp,rgb.shape); assert cv2.imwrite(\"view.png\",rgb[:,:,::-1])"'
survey_python simulation/scripts/survey_shapes.py "$L/shape/view.png" > "$L/shape/score.json"
```

### Boat checks

The departure screen uses the existing independent collision envelope. Use
the same hull revision for a repeat. If the original file is unavailable,
first run the raw Slalom card below and use its extracted hull. The screen
is advisory. It never edits an approved route. The distance run uses the
saved hybrid report and the separately confirmed sheet.

```bash
H=simulation/logs/v2/motion/seed45-004-raw-slalom/hull-footprint.json
survey_python simulation/scripts/survey_departure.py "$L" "$H"
survey_python simulation/scripts/survey_departure.py "$L" "$H" --screen-existing
survey_python simulation/scripts/survey_departure.py "$L" "$H" --overlap
survey_python simulation/scripts/survey_departure.py "$L" "$H" --adjusted-overlap
```

Use the isolated runner only. Confirm the ports are free and check each
report before continuing. The source for the first three runs and 18309
was the retained v2 card. For a fresh replay the same unedited cards are
also produced by survey_compare under L. Live starts use the current fix.
The last argument is a wall-time Stop limit for the rough-water diagnostic.
Expect some refusals or failures. Leave them in the results.

```bash
run_survey_card() {
  local port=$1 base=$2 layout=$3 card=$4 suffix=$5 water=$6
  shift 6
  survey_python simulation/scripts/survey_runner.py execute --parallel-isolated \
    --streamrate 10 --port "$port" --scenario "$base/$layout/scenario.json" \
    --case "$base/$layout/$card" --output "$L/motion/$layout-$card$suffix" \
    --water "$water" --synthetic-fixture "$@" > "$L/$port.log" 2>&1
}
V2=simulation/logs/v2
run_survey_card 18300 "$V2" seed45 004-raw-slalom '' calm --manual-start
run_survey_card 18301 "$V2" seed93 013-adjusted-gate '' harsh --manual-start
run_survey_card 18302 "$V2" seed93 013-adjusted-gate -live harsh --interrupt-after-s 215
run_survey_card 18303 "$L" built-in rendered-fallback-gate '' calm --manual-start
run_survey_card 18304 "$L" seed45 finish3-slalom '' calm --manual-start
run_survey_card 18305 "$L" seed45 finish3-slalom -repeat calm --manual-start
run_survey_card 18306 "$L" built-in 001-fallback-channel '' normal --manual-start --spawn-at-start
run_survey_card 18307 "$L" seed45 004-fallback-slalom '' calm --manual-start
run_survey_card 18308 "$L" seed93 finish6-gate -live harsh --interrupt-after-s 175
run_survey_card 18309 "$V2" seed45 004-raw-slalom -retry calm --manual-start
run_survey_card 18310 "$L" built-in overlap-raw-gate '' calm --manual-start
run_survey_card 18311 "$L" built-in overlap-plane-gate '' calm --manual-start
run_survey_card 18312 "$L" built-in overlap-hybrid-gate '' calm --manual-start
run_survey_card 18313 "$L" built-in overlap-adjusted-gate '' calm --manual-start
run_survey_card 18314 "$V2" seed93 013-adjusted-gate -live-retry harsh --interrupt-after-s 200
survey_python simulation/scripts/survey_summary.py "$L" --motion
MPLCONFIGDIR=/tmp/v3-plot uv run --no-project --python /usr/bin/python3 python simulation/scripts/survey_figures.py "$L"
```

The plot command uses a host Python with Matplotlib 3.10.8 and NumPy.
It writes rays.png, flights.png, clearance.png and the offline target-2.html.
Rotate the view and switch the height error on and off. CSVs, raw sessions,
per-method reports, decisions, full bearings, adjustment receipts and
physics logs stay in the output directory. Only summary tables go in Git.

For the recorded 18314 retry the runner exited after disarm and contact
verification, before writing a report. Re-score only that saved interval
using the exact start and end in session.json. Any other run needs its
own timestamps. The summary records the interruption from the Stop and
rejected restart receipts separately from the evaluator outcome.

```bash
L=simulation/logs/v3
D="$L/motion/seed93-013-adjusted-gate-live-retry"
survey_python simulation/scripts/evaluate_run.py --recording "$D/physics.jsonl.gz" --footprint "$D/hull-footprint.json" --course "$D/evaluation-course.json" --start-s 49.045 --end-s 167.503 --output "$D/evaluation.json"
survey_python simulation/scripts/survey_summary.py "$L" --motion
```
