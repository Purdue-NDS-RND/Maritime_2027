I had my agent work on defining the interfacing between the drone, boat, and GCS. This prompt should help your agent understand what has been implemented and what needs to be implemented. 

I've worked on implementing the interface and communication between the drone to GCS and GCS to drone.

I'm leaving boat to GCS and vice versa up to you.

```
# Maritime 2027 — Boat and GCS Communication Integration

## Background

I am responsible for the boat and Ground Control Station (GCS) software
for Purdue's Maritime 2027 project.

Bob, the Sensing and Perception Lead, has implemented the initial
communication infrastructure connecting the drone, boat and GCS.

Your task is to review this implementation, understand the established
interfaces, and determine how we should integrate the boat and GCS
software with this infrastructure.

Repository: Purdue-NDS-RND/Maritime_2027
Source branch: feature/cv-raycast
Implementation commit: ff11e32
Parent commit: 95ea7d4 (feature/cv-raycast-v3)

The feature/cv-raycast branch includes the previous v2 and v3 work.

Verify that you have access to the implementation commit before
beginning. At the time this prompt was prepared, the implementation
was committed locally and had not yet been pushed to GitHub.

Read the repository's AGENTS.md and applicable component instructions
before making changes.

## 1. Documentation to read first

The primary communication documentation is located at:

- docs/survey_link.md
- docs/survey_link.openapi.yaml

These define the communication architecture, REST endpoints, ROS 2
topics, message formats, recording conventions, transmission profiles,
authentication, setup instructions and integration examples.

Also review:

- docs/design.md
- docs/boat_execution.md
- docs/perception_contract.md
- docs/milestone1.md
- boat/README.md
- gcs/README.md
- shared/README.md
- log/README.md

The running GCS also provides interactive FastAPI documentation at:

http://localhost:8080/docs
http://localhost:8080/openapi.json

Treat the actual implementation and its tests as the source of truth.
Identify discrepancies between documentation and code.

## 2. System architecture

The physical system consists of three devices connected through a
dedicated network router.

1. Drone — Jetson Orin Nano
   - Camera acquisition
   - Object detection
   - GPS geolocation
   - Object tracking and uncertainty estimation
   - Survey generation
   - Local sensor recording
   - Transmission of survey information to the GCS

2. Boat — Jetson Orin Nano
   - Mission execution
   - Pixhawk communication
   - Navigation and task coordination
   - Vehicle health and mission reporting
   - Future onboard perception and mechanism coordination

3. GCS — Laptop
   - Centralized monitoring
   - Drone survey visualization
   - Object review and classification
   - Route planning and validation
   - Mission approval and transmission
   - Vehicle status monitoring
   - Operator interaction

The proposed IP assignments are configurable examples:

Router: 192.168.50.1
GCS:    192.168.50.10
Boat:   192.168.50.20
Drone:  192.168.50.30

The architecture uses:

- ROS 2 for lightweight live telemetry and object updates.
- HTTPS for drone survey controls and reliable report delivery.
- Existing boat HTTP API for boat mission commands and operations.
- MAVLink for Pixhawk communication and independent boat telemetry.
- Local storage for high-bandwidth sensor data and detailed diagnostics.

The GCS coordinates the workflow. Both vehicles must retain the ability
to operate independently when appropriate.

## 3. What Bob's agent has implemented

### Shared communication infrastructure

Review:

shared/link/
├── protocol.py
├── client.py
└── ros.py

shared/maritime_interfaces/
├── CMakeLists.txt
├── package.xml
└── msg/
    ├── LinkSample.msg
    ├── SurveyObject.msg
    └── SurveySnapshot.msg

The shared infrastructure includes:

- Custom ROS 2 message definitions.
- Topic allowlists.
- ROS 2 QoS configuration.
- Competition and debug transmission profiles.
- Bandwidth limiting.
- Timestamped run ID generation.
- Local recording helpers.
- Atomic file storage.
- Report identity and integrity verification.
- Optional BoatPublisher helper.
- Authenticated drone HTTP client.

### Drone implementation

Review:

drone/link/
├── __main__.py
├── http.py
├── ros.py
└── survey.py

The drone gateway implements:

- Survey start, configuration, completion and cancellation.
- Live consolidated GPS object publication.
- Vehicle position and health publication.
- Survey progress reporting.
- Optional compressed camera previews.
- Sensor recording through rosbag2.
- Persistent final survey reports.
- Report transfer, retry and acknowledgement.
- Recovery from interrupted sessions.
- Separate local and network ROS 2 domains.

The drone gateway consumes the existing perception pipeline's
/drone/perception/report topic.

Bob's team owns the underlying drone perception algorithms,
geolocation, tracking, calibration, uncertainty calculations and
physical sensor integration.

### GCS implementation

Review:

- gcs/app/drone_link.py
- gcs/app/main.py
- gcs/receive.py
- gcs/frontend/src/DroneSurvey.jsx
- gcs/frontend/src/Planner.jsx
- gcs/frontend/src/main.jsx
- gcs/container/compose.drone.yaml
- gcs/Makefile

The GCS implementation includes:

- ROS 2 telemetry receiver.
- Drone communication backend.
- Survey recording controls.
- Live GPS object visualization.
- Position uncertainty ellipses.
- Survey progress and connectivity information.
- Optional debug camera preview.
- Automatic final report retrieval.
- Persistent survey inbox.
- Report validation and acknowledgement.
- Explicit operator-controlled survey import.

The existing GCS can be launched with the optional drone integration
using the DRONE=1 Makefile configuration. Review the documentation for
the required environment variables and certificates.

## 4. Established communication interfaces

### Drone ROS 2 topics

/drone/heartbeat
/drone/status
/drone/position
/drone/survey/progress
/drone/survey/objects
/drone/survey/events
/drone/alerts
/drone/perception/diagnostics
/drone/camera/preview

### Boat ROS 2 extension topics

/boat/heartbeat
/boat/diagnostics

The boat topics are intentionally extensible. Bob has provided the
publishing infrastructure and left the payload contents and integration
decisions to the boat and GCS software team.

The BoatPublisher class is located in:

shared/link/ros.py

An example usage is:

    from shared.link.ros import BoatPublisher

    boat = BoatPublisher(
        lan_node,
        run_id,
        "log/runs",
        profile="competition"
    )

    boat.publish(
        "heartbeat",
        {
            "version": 1,
            "mission_id": mission_id
        }
    )

    boat.publish(
        "diagnostics",
        {
            "version": 1,
            "reason": "example"
        },
        critical=True
    )

Review the actual implementation before integrating it.

### GCS REST endpoints

GET  /api/drone/status
POST /api/drone/runs
POST /api/drone/commands
POST /api/drone/sync
GET  /api/drone/reports/{transfer_id}

### Drone REST endpoints

GET  /v1/status
POST /v1/commands
GET  /v1/reports
GET  /v1/reports/{transfer_id}
POST /v1/ack

The full request and response contracts are documented in the
OpenAPI specification.

Drone survey commands control data collection and recording only.
They do not arm, launch, navigate or land the aircraft.

## 5. Your responsibility — Boat integration

Inspect the current boat application and determine which information
would be valuable to transmit to the GCS.

You have design ownership over the boat's reporting requirements.

Consider the following categories.

### Vehicle health

- Battery voltage and remaining capacity
- Pixhawk connection state
- GPS fix quality and satellite count
- EKF health
- Armed and disarmed state
- Current flight/navigation mode
- RC takeover state
- Jetson CPU, GPU and memory usage
- Jetson temperature
- Available recording storage

### Navigation

- Current GPS position
- Heading
- Ground speed
- Current waypoint
- Distance to waypoint
- Cross-track error
- Mission progress
- Estimated completion time

### Mission and task execution

- Active mission ID
- Current task
- Task state
- Task completion
- Mission failure reason
- Mechanism readiness
- Operator intervention requirements

### Boat perception

Consider future interfaces for:

- ZED camera health
- Object detections
- Buoy classification
- Relative target position
- Target bearing and range
- Mechanism alignment information

These are suggested reporting categories. Determine which are useful,
which are already available, and which should be deferred.

Avoid unnecessarily duplicating data already available through the
boat HTTP API or passive MAVLink telemetry.

For each proposed field or topic, document:

- Data source
- Message structure
- Units and reference frame
- Expected publication frequency
- Competition and debug behavior
- Timestamp semantics
- Stale-data behavior
- Failure behavior
- Estimated bandwidth

Decide whether the supplied generic BoatPublisher is sufficient or
whether additional typed ROS 2 messages are justified.

Preserve the existing mission worker's command ownership and keep
telemetry publication independent of mission execution.

## 6. Your responsibility — GCS integration

Review the existing DroneSurvey component and determine how it should
fit into the overall GCS operator workflow.

You have design ownership over the GCS interface and boat monitoring
experience.

Consider implementing or improving the following.

### Unified device health dashboard

Provide a clear overview of:

- Drone connectivity
- Boat connectivity
- GCS health
- Battery levels
- GPS quality
- Recording status
- Network utilization
- Last received timestamps
- Critical warnings
- Active transmission profile

Distinguish between an unavailable connection, stale measurements,
degraded sensor quality and an actual vehicle fault.

### Drone map integration

Review how the GCS displays:

- Live buoy and target positions
- Persistent object IDs
- Estimated object classes
- Position uncertainty ellipses
- Observation age
- Tentative, confirmed, ambiguous and stale tracks
- Survey completion and coverage
- Operator corrections

Preserve the separation between live preview information, immutable
original survey data, operator-reviewed maps and approved missions.

Incoming updates must never silently overwrite operator corrections,
replace an approved route or authorize mission execution.

### Mission workflow

Review the complete intended workflow:

1. Start a shared recording session.
2. Begin drone survey collection.
3. Receive live GPS object estimates.
4. Complete the survey.
5. Receive and verify the final report.
6. Review and correct detected objects.
7. Assign course roles.
8. Generate the boat route.
9. Validate clearance and other mission requirements.
10. Obtain explicit operator approval.
11. Upload the mission to the boat.
12. Start execution through a separate operator action.
13. Monitor boat progress and health.
14. Retain recordings and mission results.

Identify missing integration points in this workflow.

The current v1 drone reports remain restricted to review and offline
planning until physical positioning accuracy and navigation acceptance
are established. Preserve this restriction.

## 7. Logging and data management

The project uses timestamped recording directories under:

log/runs/<run_id>/

The intended consolidated structure is:

log/runs/
└── 20261230T143052Z_a82f/
    ├── drone/
    ├── boat/
    └── gcs/

Each device records locally during operation.

The shared recording helpers are located in:

shared/link/protocol.py

There are three distinct identifiers:

- run_id — overall testing or competition session
- survey_id — individual drone survey
- mission_id — individual boat mission attempt

One drone survey may support multiple boat missions.

Determine how the boat's existing mission journals, telemetry,
diagnostics and execution results should integrate with the shared
run ID.

Determine what additional information the GCS should retain, including:

- Original survey reports
- Operator corrections
- Planning inputs
- Generated routes
- Mission approvals
- Uploaded mission snapshots
- Execution results
- Connection failures
- Network statistics

Preserve existing recording functionality and prevent accidental
overwriting of previous sessions.

High-bandwidth evidence should remain local during operation.
Consolidation of complete recordings can occur after the run.

## 8. Competition and debug profiles

The system has two transmission profiles.

### Competition

- Minimal essential telemetry.
- Critical alerts.
- Compact GPS object updates.
- No continuous network camera preview.
- Reduced diagnostic traffic.
- Continued local recording.

### Debug

- More frequent telemetry.
- Detailed diagnostics.
- Optional compressed camera previews.
- Additional development and troubleshooting information.
- Continued local recording.

The proposed initial sustained payload budgets are:

- Competition: 250 Kbps
- Debug: 2 Mbps

The current drone gateway applies these limits to its serialized ROS
payload. Total network consumption across all devices still needs to
be measured and coordinated.

Determine suitable boat reporting rates and how the GCS should
monitor network utilization.

Do not stream raw camera images, full-resolution video, high-frequency
IMU measurements or continuous raw sensor data over the competition
network without a demonstrated requirement.

## 9. Reliability and safety requirements

Preserve the following architectural principles:

- The boat remains independently testable with manually supplied routes.
- The boat can execute an uploaded mission without continuous GCS guidance.
- Drone connectivity is not required during normal boat navigation.
- Telemetry publication must not block the mission execution worker.
- A network disconnect cannot authorize or restart a mission.
- Mission upload and mission start remain separate operations.
- Operator takeover and existing vehicle safety checks retain priority.
- Object GPS coordinates and boat navigation waypoints remain distinct.
- Synthetic survey data cannot silently become field-qualified data.
- Detailed local recording remains independent of network verbosity.
- Existing MAVLink and Pixhawk ownership must be preserved.

Review the security boundaries of the existing boat HTTP API, the new
authenticated drone API and the ROS 2 network.

ROS domain separation alone does not provide authentication or
encryption.

## 10. Existing validation

Review the new integration tests:

- tests/test_survey_link.py
- tests/test_survey_ros.py
- gcs/frontend/tests/render-check.jsx

Bob's agent has completed local testing covering:

- Native ROS 2 Jazzy communication
- Typed GPS object transmission
- Drone and GCS communication
- HTTPS authentication
- Recording lifecycle
- Duplicate report handling
- Corrupted and incomplete transfers
- Connection recovery
- Persistent acknowledgements
- Competition/debug profile switching
- Optional JPEG camera previews
- Generic boat telemetry publication
- GCS report import
- Frontend rendering and production build

These results establish desktop software integration.

They do not establish physical router performance, Jetson deployment,
real GPS accuracy, physical boat safety or competition acceptance.

## 11. What I want you to deliver

Begin with a thorough review of the repository and the implemented
communication interfaces.

Provide a proposal covering:

1. Current implementation and integration gaps.
2. Recommended boat telemetry fields and message schemas.
3. Recommended boat ROS 2 publishers and subscribers.
4. Existing interfaces that should be reused.
5. Proposed GCS monitoring and operator controls.
6. Shared recording and run ID integration.
7. Competition and debug transmission policies.
8. Estimated network utilization.
9. Network failure and reconnection behavior.
10. Required changes to the shared communication infrastructure.
11. An implementation plan with prioritized milestones.
12. A simulation, bench and physical testing strategy.

Create an interface ownership table identifying which components belong
to the drone, boat, GCS and shared software.

Clearly distinguish existing functionality from proposed functionality.

You have flexibility to determine how the boat and GCS should report,
consume and display information. Explain your technical decisions and
identify any changes that require coordination with Bob's team.

Preserve compatibility with the established drone communication
interfaces wherever practical. If an interface needs to change,
document the reason, migration strategy and affected components.

Do not rewrite the drone perception pipeline or introduce unnecessary
dependencies.

Present your proposed architecture and implementation plan to me for
review before making substantial changes to shared interfaces or
vehicle control behavior.
```
