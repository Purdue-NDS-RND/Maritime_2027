# Maritime 2027

A drone surveys the arena and estimates object GPS locations and types. The
ground station reviews that object map, prepares a predefined GPS route and
task instructions, and sends the mission to the boat. The boat executes the
supplied route through its Pixhawk and reports status.

Camera-free gate passage and slalom passed the selected simulator acceptance.
Physical feasibility still needs validation against survey/GPS error, tracking,
buoy movement and hull clearance. Task-specific cameras may later support
football toss or colored buoy contact.

| Directory | Responsibility |
| --- | --- |
| [boat/](boat/README.md) | GPS route execution, task coordination, Pixhawk integration, status |
| [drone/](drone/README.md) | Survey, object detection, geolocation |
| [gcs/](gcs/README.md) | Web map review, manual route editing, mission transfer and monitoring |
| [shared/](shared/README.md) | Common coordinates and conservative route-clearance library; no service |
| [simulation/](simulation/README.md) | Retained Gazebo/SITL runtime, assets, tests |
| [docs/](docs/README.md) | Working design, competition references and hardware knowledge |

The [boat application](boat/README.md) provides the first boat-only supplied GPS
mission implementation. The minimal web GCS and scene/evaluation tools are now
implemented; see the [milestone results](docs/milestone1.md#recorded-simulator-results) for measured limits.
The [drone pipeline](drone/README.md) projects detections onto a water plane,
tracks objects and exports WGS84 positions. The [GCS](gcs/README.md#drone-track-report-import)
supports offline review of these reports. Survey-derived missions remain blocked
at approval, upload and start. Deploy the boat and GCS together because the
mission format now includes the approved start position.
The [ROS 2 package review](docs/ros2_geolocation_packages.md) records the proposed
IPM/tf2 reuse and YOLO26n integration options.
Physical vehicle-GCS networking is undecided. The [working design](docs/design.md)
records the design discussion. Each vehicle has a Jetson for application
processing and a Pixhawk for control. ROS 2 is used
within vehicle applications. The development GCS uses boat-owned loopback HTTP
for mission commands and status, plus passive MAVLink telemetry for live map
position. The React/Leaflet browser at localhost:8080 displays an oriented boat
symbol and heading label. UDP and serial radio connections are configurable;
physical radio operation remains unverified. See [live position](gcs/README.md#live-map-telemetry)
and the [simulator tracking test](simulation/docs/USING_THE_SIM.md#test-live-gcs-tracking).

Start with [the working design](docs/design.md) and
[Milestone 1](docs/milestone1.md) for current development scope, then
[simulator setup](simulation/docs/SETUP.md). The existing simulator can be run with
`make -C simulation run`; the boat application runs separately.
