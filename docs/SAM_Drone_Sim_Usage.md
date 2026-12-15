# SAM drone simulator usage

The drone simulator runs a stock Iris quadcopter in Gazebo Harmonic with
ArduCopter software-in-the-loop (SITL). The Iris has a fixed downward-facing
RGB camera. Its view points straight down in level flight and tilts with the
airframe. The simulator runs independently of the boat and GCS.

## Quick start

**Run both commands to see the simulation.** `make drone-run` starts it in the
background. After it says **Drone ready**, run `make drone-gui` in a separate
terminal to open the Gazebo window and see the drone and course.

### 1. Start the simulator in Terminal 1

Start in the repository root.

```bash
cd simulation
make drone-build
make drone-run
```

Run `make drone-build` the first time and after changing the world or camera.
If the build reports a missing `maritime-sim:latest` image, run `make build`
from `simulation/` first. Wait for **Drone ready** before continuing.

### 2. Open the Gazebo window in Terminal 2

Open another terminal in the repository root on a local X11 desktop. Leave it
open while using the Gazebo window. You can skip this step if you only need
the flight console or saved camera images.

```bash
cd simulation
make drone-gui
```

Open **Image Display** in Gazebo and select `/iris/down_camera/image` to see the
Iris camera feed.

Start the simulator with `make drone-run` to use automatic graphics selection.
It prefers NVIDIA when the Docker runtime probe succeeds and uses Mesa graphics
when available. To select a renderer explicitly, run
`SIM_GPU=nvidia make drone-run` or `SIM_GPU=mesa make drone-run` in Terminal 1.
`SOFTWARE_RENDERING=1 make drone-run` is available for CPU rendering.

### 3. Fly from Terminal 3

Open a separate terminal in the repository root.

```bash
cd simulation
make drone-console
```

Enter these commands one at a time at the MAVProxy prompt. Wait for the
pre-arm checks and confirm that the motors are armed before sending takeoff.

```text
mode guided
arm throttle
takeoff 5
```

The Iris will climb to 5 m. You can watch it in the Gazebo window opened in step 2.

### 4. Save a camera image from Terminal 1

While the Iris is hovering above takeoff, use **Terminal 1** to save a PNG and
check that marker ID 0 is visible:

```bash
make drone-camera MARKER_ID=0
```

Omit `MARKER_ID` to save the next frame and print any IDs detected. You can
request IDs 24 or 25 over the corresponding tower, or ID 26 over the drop target.
To check the smaller takeoff tag, hover at about 1.5 m and use `MARKER_ID=1`.

### 5. Land and stop

Enter `mode land` in the flight console and wait for the Iris to land and disarm.
Then run `make drone-down` in Terminal 1. Landing uses ArduCopter's ordinary LAND mode.
The two takeoff tags are available as visual references.

## Run the precision loiter and landing flight

From the repository root, build the image and launch the automated flight:

```bash
cd simulation
make drone-build
make drone-precision
```

On a local X11 desktop, use `make drone-precision-gui` to open Gazebo for the
same automated flight. The viewer closes when the disposable instance stops.
To see the downward camera, open **Image Display** in Gazebo and select
`/iris/down_camera/image`.

The command starts a disposable SITL instance with fresh state and uses the
normal GPU selection. It flies the full competition scene without publishing a
MAVLink port. It removes that instance on exit and prints the path to the flight
logs under `simulation/logs/drone-precision/`.

1. The Iris takes off to 5 m and flies in GUIDED to a GPS point about 2 m from
   the center of the amber drop ring.
2. The downward camera acquires ArUco ID 26. ArduCopter switches to LOITER with
   Precision Loiter enabled and centers over the tag.
3. Native RTL returns the Iris to home and holds at 4 m. The flight switches to
   LAND after the camera acquires the takeoff platform and the Iris settles.
4. ArduCopter lands using visual offsets from ID 0 or ID 1. The detector prefers
   the larger tag on approach and the smaller tag below 0.85 m. It accounts for
   the offset of each tag from the platform center so both guide the Iris to the
   same point. The flight waits for disarm and checks the approach, hover, and
   touchdown positions against Gazebo ground truth.

The precision-flight profile uses the simulated camera calibration and the
known printed tag sizes to send body-frame `LANDING_TARGET` positions. Gazebo
pose data is recorded for verification. The Iris held position over the stationary
drop tag with ArduPilot's raw-sensor estimator. The default precision-landing
Kalman estimator lagged the camera offsets and the Iris oscillated around the
drop target. This workflow is for the isolated simulator. See
[ArduPilot Precision Landing and Loiter](https://ardupilot.org/copter/docs/precision-landing-and-loiter.html)
and the [MAVLink Landing Target protocol](https://mavlink.io/en/services/landing_target.html).

### Replay a saved Gazebo image

While the normal simulator is running, save a pad image with
`make drone-camera MARKER_ID=0` from `simulation/`. Use the saved PNG and the
`markers.csv` from the same run. From `simulation/`:

```bash
run_dir="logs/drone-sitl/$(cat logs/drone-sitl/latest-run.txt)"
uv run --no-project --with opencv-python-headless==4.12.0.88 \
  python drone/precision_vision.py --target pad --markers "$run_dir/markers.csv" "$run_dir"/camera-*.png
```

Replay runs offline, processes the PNGs in argument order, and prints the
source, selected tag ID, camera-relative forward/right/down offset in meters,
and age of the most recent valid result on the replay clock. Use `--target drop`
to check ID 26. The live flight log records the same offset in its `vision`
field and measures age from receipt of a Gazebo camera frame. Frames older than
250 ms at processing time and duplicate or out-of-order Gazebo stamps produce
no landing-target message. Both workflows use the simulated mount and intrinsics.

### Add wind or gusts

Rebuild the image with `make drone-build` from `simulation/`, then run:

```bash
DRONE_WIND=gusts make drone-precision-gui
```

`DRONE_WIND` accepts three settings:

- `calm` is the default.
- `steady` adds a 4 m/s west-to-east wind.
- `gusts` varies the west-to-east wind from 3 to 9 m/s on a repeatable
  eight-second cycle in simulation time.

The setting also works with `make drone-precision` for a headless flight, or
`make drone-run` followed by `make drone-gui` for manual flying. Each run records
its setting in `wind-profile.txt`. Gazebo applies an approximate force to the
Iris body based on its velocity relative to the wind. The force scale is for
simulation only.
[Gazebo WindEffects](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1WindEffects.html)

### Land on a moving deck

After rebuilding, run this from `simulation/`:

```bash
DRONE_DECK=moving make drone-precision-gui
```

The deck starts at GPS home with the Iris resting on it. Once the Iris climbs
clear, the deck drifts up to 1.10 m east and back over a 28-second cycle, with
a peak speed of about 0.12 m/s and a fixed heading and height. A Gazebo joint
moves the collidable deck and its two ArUco tags together. The circular drop
target stays on the competition course.

RTL returns to the takeoff GPS position. The downward camera picks up the
moving deck nearby, and ArduCopter's precision LAND follows the live tag
positions. After disarm, the test checks that the Iris rides the deck as it
continues to move. The run's `markers.csv` lists the tags at their initial
positions, and `precision-flight.jsonl` records the deck's position during
the flight. Set `DRONE_WIND=gusts` as well to combine the moving deck and wind.

## Course layout and marker sizes

The flat world uses the east and north coordinates from the
[full competition course](../simulation/scenarios/competition.json). The six
competition props are present. All 23 buoy positions use upward-facing ground
tags. Both Evade detector (LiDAR) towers carry tags centered on their roofs.

| ArUco ID | Location | Square including white margin | Black-bordered tag |
| --- | --- | ---: | ---: |
| 0 | North side of the takeoff platform | Shared 0.6096 m platform | 0.30 m |
| 1 | South side of the takeoff platform | Shared 0.6096 m platform | 0.10 m |
| 2–23 | Second through 23rd buoy positions in course-file order | 0.48 m | 0.36 m |
| 24 | Left Evade tower roof | 0.48 m | 0.36 m |
| 25 | Right Evade tower roof | 0.48 m | 0.36 m |
| 26 | Center of the drop target | 1.20 m | 0.90 m |
| 27 | First buoy in course-file order | 0.48 m | 0.36 m |

The white takeoff platform is centered at the world origin. The upper and
lower tags are centered across its width, with their top edges 50 mm and
400 mm from the north edge. Both tag patterns and their orientation match
the reference layout.

The markers use OpenCV's `DICT_4X4_50` dictionary. The course squares match
the simulated buoy's 0.48 m diameter. The tower roofs are 1.50 m above the
ground. The drop target uses the course's `launch_target` pad. An amber ring
on top marks the drop zone around the centered ArUco tag.

## Camera data and logs

An external MAVLink client can connect to TCP `127.0.0.1:5764`. Use one client
at a time. Set `DRONE_MAVLINK_PORT` when starting the simulator to override the
host port.

- `/iris/down_camera/image` publishes 1280 × 960 RGB at 15 Hz in Gazebo
  simulation time.
- `/iris/down_camera/camera_info` publishes the camera intrinsics. The simulated
  camera matches the [Arducam B0449's](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/)
  listed 120° horizontal and 95° vertical fields of view with a centered pinhole
  model. This projection gives about 128° diagonal coverage. Matching the listed
  140° diagonal as well requires a different lens projection based on calibration
  for the physical camera and capture mode.
- `simulation/logs/drone-sitl/latest-run.txt` names the latest run directory.
  Each run starts with fresh SITL state and stores `gazebo.log`, `sitl.log`,
  camera snapshots, and `markers.csv`. The CSV records each marker's ID,
  source object, east/north/up coordinates, and black-bordered tag width, in
  metres.
- Use `make drone-logs` from `simulation/` to follow startup messages. If
  startup fails, inspect `gazebo.log` and `sitl.log` in the latest run directory.

## Verified behavior

With the B0449 approximation, the full-course simulator started and published
1280 × 960 RGB frames and camera intrinsics corresponding to 120° horizontal
and 95° vertical coverage.

All 26 generated marker textures decoded with the expected IDs, and their
placements matched the course coordinates and tower roofs. In the original SITL
trial with the 90° horizontal camera, at about 5 m above takeoff the camera
decoded the takeoff tag, resized Dodge gate tags, and both tower roof tags. The
Iris returned to takeoff, landed, and disarmed. The
[milestone results](milestone1.md#standalone-iris-survey-simulator) record the
validation scope and log locations.

See the upstream [ArduPilot Iris SITL workflow](https://docs.ardupilot.org/dev/docs/sitl-with-gazebo.html)
and [Gazebo Harmonic guide](https://gazebosim.org/docs/harmonic/getstarted/) for
the underlying simulator tools.
