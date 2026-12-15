# BlueBoat simulation

Preserved Gazebo Harmonic / ArduPilot Rover 4.7.0 simulator: BlueBoat dynamics,
water worlds, buoy scenarios, optional camera assets, SITL and direct MAVLink.
It runs as one application container.

From this directory:

```bash
make validate
make run                         # Calm, cameras off, competition; terminal setup menu
make random-course SEED=45        # Generate a full-course preview + GCS observations
WORLD=blueboat_calm.sdf make run # Direct world, no camera by default
SCENARIO=gate make run           # Existing Gazebo buoy scene
make smoke                       # Running boat: movement, HOLD, RTL, disarm
make teleop                      # Optional manual keyboard control
make sensor-smoke                # Gazebo RGB-D check in a camera scene
make buoy-tracking-smoke          # Standalone buoy plugin regression
make down                        # Retains logs and SITL state
```

`container/` holds the image and single-service Compose project. `scripts/`
holds launch/control/rendering helpers; `tests/` holds simulator checks. Assets
live in `config/`, `worlds/`, `models/`, `plugins/`, and `scenarios/`. Ignored
`logs/` contains run output, existing recordings, and persistent virtual EEPROM.

Read [setup](docs/SETUP.md), [operation](docs/USING_THE_SIM.md),
[maintenance](docs/DEVELOPMENT.md), [troubleshooting](docs/TROUBLESHOOTING.md),
[camera assets](docs/DUAL_CAMERA.md), and [scenario layouts](scenarios/README.md).
The approximate BlueBoat model does not establish real-boat dynamics or clearance.

For rotated, uneven and curved full-course layouts, see
[random course testing](docs/USING_THE_SIM.md#random-full-course-layouts).

For aerial survey simulation, see the [SAM drone simulator guide](../docs/SAM_Drone_Sim_Usage.md).
Build it with `make drone-build`, then start it in the background with
`make drone-run`. After **Drone ready**, open the Gazebo window with
`make drone-gui` in a separate terminal.

For the Wild Thumper ground rover, see the
[standalone rover simulator guide](docs/USING_THE_SIM.md#standalone-wild-thumper-rover).

## Iris drone and GPS raycast

The [SAM drone simulator guide](../docs/SAM_Drone_Sim_Usage.md) covers the separate
Gazebo Harmonic / ArduCopter Iris, GUI, simulated flight console and camera.
The survey replay uses the same competition buoy positions, Iris camera model,
and world GPS origin. The 23 buoy tags define ground-plane target centres.
Takeoff and tower tags stay available for checking the camera.

### Repeatable GPS check without Gazebo

From `simulation/`, build and run the existing CPU perception Docker image
through the drone targets:

```bash
make drone-raycast-build
make drone-raycast-demo
PIXEL_NOISE_PX=1 make drone-raycast-demo # optional seeded 1 px Gaussian noise
```

The demo places the simulated camera at several scripted viewpoints per target.
The forward camera model generates visible pixel centres and passes only the
pixel detections, simulated pose, and calibration to the normal raycast and
tracking replay. A separate comparison uses the known GPS coordinates.
The zero-noise case checks the geometry, frame convention and data flow.

For a desktop with uv, the same demo runs directly from the repository root:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r drone/requirements.txt -e ./drone
uv run --no-project --python .venv/bin/python python -m perception_synthetic.iris_course \
  --simulation simulation --output "simulation/logs/drone-sitl/local-$(date -u +%Y%m%dT%H%M%SZ)"
```

### Replay from the running Iris

1. Run `make build` first if `maritime-sim:latest` is missing. Then run
   `make drone-build` and `make drone-run`. Wait for **Drone ready**. Run
   `make drone-raycast-build` if the CPU replay image has not been built.
2. Use the [SAM guide](../docs/SAM_Drone_Sim_Usage.md#3-fly-from-terminal-3)
   to bring the simulated Iris to a hover at 5 m above takeoff near a course marker. The first buoy uses ID 27. The
   takeoff platform uses IDs 0 and 1. The Gazebo GUI is optional.
3. While hovering or moving over visible course targets, run
   `make drone-raycast-live` in another terminal from `simulation/`. It captures
   30 camera header timestamps and nearby Gazebo model poses, then runs GPS
   replay in the CPU container. Set `RAYCAST_FRAMES` or `RAYCAST_TIMEOUT` when
   needed. `make drone-camera MARKER_ID=0` separately saves a takeoff camera PNG.
4. Land in the simulator console and run `make drone-down` as described in the guide.

Both Gazebo input streams use simulation time, and only model poses that bracket
a frame within 125 ms are used. The real IMX519 bench correction does not apply.
Gazebo supplies camera timing and the Iris model pose. The replay still injects
geometrically generated pixels and does not need YOLO, MAVROS or a second MAVLink
client. A live run scores only targets inside the sampled camera views. The demo
checks all 23 without requiring a survey flight.

### Inspect the run

The command prints the run directory under `simulation/logs/drone-sitl/`.
Inside it, the `raycast/` directory holds:

| File | What it contains |
| --- | --- |
| `target-gps.csv` | All 23 known target coordinates in world ENU and WGS84 |
| `comparison.csv` | One row per accepted raycast with known GPS, estimated GPS and horizontal error |
| `evaluation.json` | Coverage, skipped frames, injected/accepted counts and median/p95/max GPS error |
| `session/config.json`, `session/measurements.jsonl` | Inputs for standalone deterministic replay |
| `result/reports.jsonl`, `result/observations.jsonl` | Standard GPS track reports and raw raycast hits |
| `result/replay_errors.jsonl` | Rejected event envelopes and clock errors |

The live run also saves `capture.json` next to `raycast/`. Repeat offline with
the uv command above, adding `--capture /path/to/capture.json` and selecting a
new output directory. Rebuild the Iris image if its asset checksums differ
from the current checkout. If the output has no observations, check
`evaluation.json` and the report diagnostics, then repeat over a ground tag.
The score measures simulated raycast error. Sensor jitter, real detector
performance and MAVROS normalization need separate tests.
