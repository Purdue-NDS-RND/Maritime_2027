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
