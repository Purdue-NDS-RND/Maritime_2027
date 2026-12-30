# Course GCS

Enable [Survey link v1](../docs/survey_link.md) to use **Map → Drone survey**, the separate live layer and the verified report inbox. Default boat-only planning remains available.

The main workflow is **Map → Configure → Build run → Review & execute**. A single task is a
one-card run. Configure has a dedicated workspace with an optional map preview. Build run
keeps a large map beside the selected task editor and a compact ordered task
strip above them. The map is primary during course and route review.
Planning works offline; execution requires a fresh boat connection.

The tactical workspace uses black/gray panels and blue selection/action accents. Amber
clearance indicators and semantic task/status colors retain their original meaning. **Panel width** adjusts the workflow sidebar from 340 to
720 px (capped to preserve the map on smaller desktops). **Expand map** gives
the map priority in Build run. These display choices last for this page session.
Required/preferred distances remain visible; **Clearance key** opens their
explanation. Short task lists use the available editor height; long lists and
advanced settings scroll within one content pane, with review controls outside it.
On narrow screens the map and editor stack vertically.

For a separate frontend preview while the normal GCS backend runs on port 8080:

```bash
cd gcs/frontend
npm ci
npm exec -- vite
```

Open <http://localhost:8082>. The loopback-only preview shares the running GCS
backend, live telemetry and vehicle command interface, using its own fresh
planner session. It does not restart the GCS, boat or simulator. Stop the
preview with Ctrl+C. Use `npm test` and `npm run build` in this directory to
check the frontend. Normal image startup remains `make -C gcs run` from the root.

## Review a multi-view replay

Import the method's report.json. Check survey ID, time, warnings and
coverage before you edit points or assign course roles. Save and reload
the course to retain its original track report. Keep the source session
and decisions with it. A fitted height in details.json does not change
the boat's horizontal reference. The [simulator comparison](../REVISIONS.md#v3-survey-comparison)
uses assisted operator assignments after reconstruction. Unqualified
surveys remain blocked at approval, Upload and Start. Keep manual maps
and synthetic test entrypoints separate.

## Startup and session state

From the repository root:

```bash
make -C gcs run
```

`run` starts the existing local GCS image without building or pulling images.
It serves the production frontend and backend together, with the normal boat
HTTP connection and passive telemetry. Build once before first use, and rebuild
explicitly after source changes with `make -C gcs build`. Prepare the image
before heading outdoors; if it is missing, `run` fails rather than downloading
or building it. The installed image determines the running application version.
From inside `gcs/`, simply use `make run` with or without hardware attached.
Open **Connections** to select **Simulator** or **Field**, edit its API address,
telemetry transport/device, baud and IDs, then **Apply & connect**. Settings are
remembered. Missing hardware leaves the link disconnected while the app stays usable.

Open <http://localhost:8080>. Each page starts empty. **New run**, reload, another
tab and backend restart discard planner maps, assignments, routes, reviews,
approvals and return targets. None are restored from disk or browser storage.
Existing `simulation/logs/gcs/` files and operation journals remain untouched;
they are not planner inputs. Resetting the planner never clears or commands an
uploaded boat mission. Live boat status and Hold / Stop remain available.

1. **Map:** explicitly import a course or load **Full competition map**. Review
   object positions and types, apply corrections and confirm the map. Imports
   reset all course-specific inputs and restore shipped settings, even if object
   IDs are reused. Original observations remain available within this session.
   Loading also suggests a four-corner planning boundary rotated to fit the
   entire map, with **10 m extra room** on each side. It includes mapped objects,
   native physical footprints, station annotations and any known start (fresh
   live position when available). The amber outline appears immediately; Map
   confirms object review only. Unknown-type objects display gray regardless of
   their recorded color; assigning a known type restores their normal display
   color. This does not change their stored observations or clearance geometry.
   The suggestion cannot infer shorelines or permitted water from observations.
   Reviewed boundaries stay fixed as the boat moves or tasks change; correcting
   them revokes the generated route and requires fresh validation/approval.
   Positions or task endpoints outside the outline are flagged for correction;
   route validation still checks required room and the complete stopping area.
2. **Configure:** set shared speed, ordinary required/preferred buffers, tower
   hard/soft zones, common boundary, start source and execution budget. Blue
   panels cover ordinary clearance; purple covers tower avoidance; amber covers
   start/boundary/execution limits. Open **Show map preview** to inspect distances.
   Wide layouts show three compact settings columns. Smaller panels use
   **Speed & clearance / LiDAR towers / Start & limits** categories; selecting a
   tower on the map opens its category. Continue stays pinned below the settings.
   Drawing tools open the map automatically; inputs remain in this page session.
   The automatically suggested boundary is already populated here. Boundary
   controls appear only in Configure: **Extra room (m)** and **Regenerate** rebuild
   the suggestion; **Edit corners** moves existing corners; **Draw manually**
   replaces the polygon; **Undo corner** removes its last point. Correct crossing
   or collapsed outlines before continuing to Build run. Changing extra room takes effect only on
   **Regenerate**, which replaces the current outline and fits it in the map.
3. **Build run:** use the direct **＋ Gate / Slalom / Channel / Manual** buttons.
   To include the starting gate, add **Gate** first, then **Slalom**. Gate owns
   that crossing; Slalom contains the four turn buoys and exit gate. Slalom can
   also run on its own from the selected start, without a Gate card.
   The sequence sits above a persistent map (about 60%) and task editor (about
   40%). **Expand map** gives more room to the map while retaining an inspector.
   The application fits the browser window: the page and map do not scroll.
   Long forms scroll inside the editor, the sequence scrolls horizontally, and
   Generate stays pinned below the selected-task editor. On phone-sized screens,
   the map and editor share the available height vertically.
   Select a task chip, then use the shared **↑ / ↓ / Duplicate / Remove** toolbar.
   The editor separates **Assignments** (or **Chains & sections**), **Finish**
   (or **Finish & water**) and **Advanced**. Local heading overrides live in
   Advanced; geometry review and complete-task confirmation remain visible below
   the content. Ordinary passage rows show names, sides and endpoint actions
   together to avoid scrolling through repeated settings.
   Assignments, local headings, passing sides, channel chains and endpoints belong
   to that instance. **Review geometry on map** opens the preview; explicitly
   select the full-width **Mark task as reviewed** button for each complete task.
   It turns green with **Task reviewed** and a checkmark; click it again to undo.
   Manual waypoint cards use the same button. Task edits require a fresh review.
   Selecting a task frames its geometry automatically.
   Click **Gate N · show pair on map** to focus that exact pair, with persistent
   buoy names, a gate label and crossing arrow. Clicking a buoy shows its identity
   and assignment. **1st buoy / 2nd buoy** selects an endpoint
   for map-click replacement; **Done / cancel tool** cancels the tool. Replacements
   revoke task review, derived geometry and generated authority. Duplicate
   endpoints, towers and polygon objects are rejected as replacements. Task accents match selected map geometry: teal
   Gate, amber Slalom, cyan Channel and slate Manual. Actual buoy colors and
   purple tower zones retain their meanings. **Shared settings** returns to
   Configure without losing task selection or current inputs.
4. **Review & execute:** Generate recomputes the whole run from a fresh start.
   Review route/connector sections, instance IDs, final stopping area, clearance
   findings, nominal travel time and execution budget. Then **Validate → Approve
   → Upload/readback → Start**. A receipt is not confirmation. Upload requires a
   boat armed in LOITER, or disarmed outside AUTO; Start checks the exact acknowledged approval.

Drag a task’s grip to reorder, or select it and use **↑ / ↓**. **Duplicate** copies only that
card's current configuration into a new independent instance. **Remove** deletes
that instance. These edits revoke the route and approval.
Task cards always include all required passages; partial-task
recovery and per-card speeds are not part of Run builder.

Manual cards contain exact ordered waypoints. **Draw manual waypoints** appends
map clicks; edit coordinates or remove points in its editor. Every connecting
segment, including the join from the preceding endpoint, is checked directly.
Manual-only and mixed runs use the same approval/execution flow. The boat still
accepts independent manually supplied missions without any GCS or drone.

**Live boat** is the default start source. Generate captures position/heartbeat
ages at most three seconds. Offline planning explicitly selects **Manual start**
and a map location. GCS includes the approved WGS84 start in the mission so the
boat can recheck its 1 m limit during readback and before AUTO and arming.
Deploy the updated boat parser with this GCS. Older parsers reject the extra
field. Moving over 1 m from the approved start requires fresh
planning/review. An earlier route or task progress never supplies a new planning
start. Repeated Generate retains reviewed operator inputs and replaces all
results atomically; failure leaves no executable previous or partial route.

Labeled suggestions do not confirm task meaning. For an unlabeled course, use
**Assign another gate or turn**, set the local travel direction and passing
sides, and define the finish and common boundary. For Channel, enter both ordered
object chains, review/correct permitted water and use **Finish past last gate**.
Uneven, staggered, rotated and curved courses are supported. The full competition
map is the primary operator scene; the small slalom map is regression coverage.

Gate and Slalom always produce separate task blocks. There is no shared-crossing
confirmation or second starting-gate requirement inside Slalom. A combined run
continues after the Gate's last required crossing into Slalom; an intermediate
Gate does not travel to its standalone stopping point. Only the final task uses
its selected finish region and settles in HOLD before entering LOITER. This
avoids overshooting the first turn on compact practice layouts. Before a task's
first passage, a safe return approach may cross passage lines backward without
earning progress; every required crossing must still occur forward, on its
assigned side and in order. After the task begins, reverse crossings remain
invalid. Obstacles, required clearance and planning boundaries apply throughout.
Search-limit feedback names the failed card and next required passage where
available; exhaustion still does not prove physical blockage.
For a stop between tasks, generate and execute a Gate-only run, then separately
review and generate Slalom from the boat's fresh position. Earlier Slalom cards
that still begin with a gate must be corrected and reviewed before generation.

## Capture a field buoy map with Space

The Linux terminal helper `gcs/scripts/record_buoys.py` saves the boat's current
GPS position into the same simple points JSON accepted by **Import JSON / CSV**.
Select red, green or unknown in the terminal before capturing. Red/green captures
import as labeled buoys; unknown captures import as gray unknown objects.
Review colors, types and task roles later in the GCS.
It needs only Python 3 on the desktop and a running GCS with live passive
telemetry. The boat mission API can be offline; the helper only makes
`GET /api/telemetry` requests and writes the selected local file.

1. In the GCS **Connections** dialog, select/apply the intended Simulator or
   Field telemetry profile. For outdoor use, configure the RFD device/baud and
   vehicle IDs, and verify the live boat position and GPS fix. Keep the usual
   manual driving controls available. The helper shares the GCS reader, so it
   does not open another radio/UDP consumer or require a new MAVLink output.
2. In a separate terminal, from the repository root, run:

   ```bash
   python3 gcs/scripts/record_buoys.py
   ```

   Each launch creates a new `gcs/recordings/buoy_N.json` in this checkout,
   regardless of the terminal's working directory. It scans existing numbered
   JSON names and uses the highest number plus one (starting at `buoy_1.json`).
   The terminal prints the chosen path. Older files are preserved, including
   `buoys.json`. The directory is ignored by Git.
   Use `--output PATH` to select another file; relative overrides use the
   terminal's working directory. Existing files at the old
   `simulation/logs/field-survey/buoys.json` path remain untouched.
   The default GCS is `http://127.0.0.1:8080`. Use `--gcs-url http://HOST:PORT`
   for another running GCS. Focus this terminal while recording; Space does not
   need Enter. No GCS rebuild is needed for this standalone helper.
3. Press **r** for red, **g** for green or **u** for unknown. You must select
   a mode before the first capture; it stays selected until you change it.
   Drive to the intended observation position, settle, then tap **Space** once.
   Each successful capture prints its count, color, coordinates, GPS fix and
   vehicle IDs and immediately saves the file.
4. Press **Backspace** to undo the last capture from this invocation. Press **q**
   or **Ctrl-C** to exit. To append to an earlier file, restart with
   `--output gcs/recordings/buoy_1.json` (using your actual filename).
   Undo never removes points that existed when this invocation started.
5. In the browser's Map step, import the numbered file printed by the helper.
   Review/correct positions, colors and object types, then use **Find course**
   and review task suggestions or assign tasks manually. The helper does not
   modify an already-open GCS map; reimport the file after more captures.
   Resuming an existing recorder file preserves earlier points and labels.

Space requests the latest GCS position and requires live telemetry, a 3D GPS
fix or better, and heartbeat/position/GPS ages within three seconds including
the HTTP request duration. Failed requests or quality checks leave the file
unchanged. Holding Space is suppressed; keys queued during a capture request
are discarded. File replacement is atomic, failed saves retain the previous
JSON, and another recorder using the same output is blocked. If an external
editor changes the file, quit/reopen the helper before continuing. A persistent
`.json.lock` sidecar coordinates recorders; leave it in place. Existing simple
point lists and `{"points": [...]}` files are supported; native maps and saved
course files are refused. A new file is created on the first successful capture.

**The coordinates describe the GPS antenna, not the buoy centre.** Driving
alongside a buoy introduces antenna-to-buoy offset as well as GPS uncertainty,
drift and buoy movement. The helper does not correct offsets, average fixes or
establish survey accuracy. Review the recorded positions before planning and
account for these errors in required clearance. Color alone does not assign a
task or authorize execution. Physical GPS/radio accuracy remains unverified.

## Boat controls and Return now

The persistent panel displays actual mode, arming, speed and GPS fix. **Stop boat**
sends priority Stop independently of planner work or approval. Hold / Stop selects
HOLD. To upload while armed, select **LOITER · position hold** in the header's
**Flight mode** dropdown and click **Set mode**. Wait for the confirmed actual
mode, then Upload/readback and explicitly Start the reviewed mission. Normal
completion settles in HOLD, then selects LOITER so the next upload can retain
arming. Upload does not reset the Loiter target or start the route.

The dropdown uses the boat's advertised Rover modes. The actual mode display
updates from vehicle status; the operation result confirms the target heartbeat.
**AUTO · start approved mission** uses the same checked Start path and is enabled
only for the current uploaded approval. Other modes are explicit operator
takeover: requesting a different mode after upload clears approval; Validate,
Approve and Upload again before Start. Re-selecting the current mode preserves
the uploaded mission and its Start authorization. Interrupting a running mission
requires fresh generation/review/approval.
Mode changes preserve arming. Manual/RTL and other modes have their ordinary
firmware behavior, including movement; RTL is the firmware's direct return,
whereas **Return now** below plans a reviewed route around mapped obstacles.

[Loiter](https://ardupilot.org/rover/docs/loiter-mode.html) allows drift within
`LOIT_RADIUS` and uses propulsion to return when outside it; it does not hold
an exact GPS point or establish obstacle clearance. Firmware settings are
unchanged. **Disarm** remains available after Hold / Stop and speed ≤0.20 m/s.
Start arms automatically if disarmed. An armed Loiter Start enters AUTO and
then immediately acknowledges speed; navigation may begin at the firmware's
initial waypoint speed before that acknowledgement. A failed speed command
requests HOLD while AUTO is still owned.

**Return now** becomes available only after a run's Start operation succeeds in
this page session. Its captured planning start is frozen as the return target;
the map displays that target's 1 m stopping area. It remains available after
completion or Stop. A return Start never changes the target to the current boat
position. New run/reload/restart removes it.

Clicking Return now immediately sends priority Stop and consumes outbound
execution authority. Preparation waits for confirmed HOLD, fresh telemetry and
speed ≤0.20 m/s, then samples the current position. The existing bounded search
plans a new navigation route independently of the outbound waypoints, using the
current reviewed map, shared settings and boundary. Inside a reviewed channel,
it retains permitted water and mandatory side buffers until leaving through
that channel's beginning opening. It does not reverse the old route or resume a
partial task. Relevant failures report their specific cause and initiate no
return movement.

The return opens in review. **Validate → Approve**, select **Loiter** to keep
arming (or disarm outside Auto), then **Upload/readback → Start**. A return is an
ordinary waypoint mission, finishing within 1 m at ≤0.20 m/s for at least five
seconds in HOLD, then selecting LOITER.
There is no automatic final return card, automatic upload/start or interrupted
run resume. Failed transfer leaves Start blocked.

## Buffers, boundaries and planning limits

Shipped defaults are 0.5 m/s, 1.8 m required/preferred point clearance, tower
1.8 m hard / 10 m soft distances and strength 10, and a 300 s execution budget.
They are editable assumptions, not measured physical guarantees. Include object
size, hull size, survey/GPS/tracking error and buoy motion in required clearance.
No object radius is added for live GPS points. Unknown objects remain obstacles.
Tower hard distances replace ordinary clearance at each detector; individual
tower overrides remain available. Task overrides and saved presets are removed.

**Show buffers** previews metric required/preferred circles and tower zones.
The soft preference may yield and produces review notes. Hard obstacles,
common boundary and channel containment never yield. A Channel card must cross
its finite entrance and all sections in order, then its actual final gate before
its endpoint. Channel can appear anywhere in the run. Intermediate endpoints
are transit points; only the final card has a stopped finish.

All cards share one 60-second search/simplification/final-validation deadline.
Every emitted GPS segment is revalidated, and the complete mission is limited to
500 waypoints. Search exhaustion does not prove blockage. One shared finite
positive speed applies to the mission. The editable execution budget is within
10–7200 s; the displayed suggestion is `max(300, ceil(2*length/speed + 60))`.
Approvals freeze the map, settings, ordered instances, start, sharing and path.
Actual-start checks run at Upload and Start. No vehicle tuning, simulator pins,
calibration or direct MAVLink ports are changed by Run builder.

## Object import and session API

Import JSON point lists, `{"points": [...]}` or CSV with latitude/longitude and
optional ID, color and object_type. Missing types become unknown; omitted IDs
are generated within the imported list. Provide one consolidated row per object.
The bundled full map has 23 buoys and six prop points and is unverified practice
input. Native simulator formats remain supported with alignment checks.

To try the simple JSON import on the full course, choose **Import JSON / CSV**
and select `gcs/examples/competition-gps-points.json`. It contains only color,
latitude and longitude for the same 29 objects as `competition-gps-map.json`,
representing a minimal drone export without known IDs or object classifications.
Coordinates are copied exactly from the practice map; survey noise is not
simulated. The importer generates IDs such as `point_1` and sets object types to
`unknown`. It converts these points to a version 3 map; review and assign task
geometry in the GCS after import. No task labels or station annotations are
included.

### Clean up, compile and save a course

Map now shows **Clean up → Find course → Review tasks**, with the next action
fixed at the bottom of the panel.

1. Import the survey. When needed, **Mark N red/green detections as buoys**
   explicitly types unknown red/green observations together. Existing towers and
   obstacles are preserved. Click individual objects for corrections; bulk color
   selection, original comparison and position details are optional controls.
2. Click **I reviewed the map — continue**, then **Compile course**. The manual
   assignment link is available when course recognition is not appropriate.
3. Preview **Option 1–5** on the map and **Confirm** the tasks you want. A task
   row shows its confirmation directly. Unresolved tasks can be assigned later.
   Hints, object lists, measurements and search diagnostics stay collapsed.
4. **Continue to Configure**, then build your chosen run. Task geometry, finish,
   boundary and route still require their existing reviews.
   Confirming assignments never generates or approves a boat route.

**Save course → Download course JSON** retains observations, profile, hints and
selected roles. Use **Change map / source details → Import JSON / CSV** to reload.
Review the map and existing assignments again; confirmations and routes are never
restored. Map edits invalidate recognition and routes; settings changes preserve
recognition while invalidating routes. **Measurements & search details** reports
bounded-search limits and costs, which are not probabilities.

Recognition rejects slalom entrance/exit segments that intersect each other or
nonadjacent interior progression segments. Ranking balances reference spacing
with local travel direction and gates opening across that direction. It does
not require a straight row: curved, staggered and uneven courses remain supported.
Scores compare proposals, not probabilities; inspect assignments before confirming.
Recognition is not route validation.

During **Clean up**, drag any object to correct its GPS position, including towers, docks and
polygon obstacles. Polygon moves translate the entire footprint without resizing. Right-click empty map space and choose a colored buoy to place it with
both color and type already set. Right-click an existing buoy or unknown point to
relabel it, or choose **Edit details**. Red and green appear first; other buoy
colors are also available. Escape, clicking outside, or moving the map closes the
menu. Click any object and press **Delete** or **Backspace** to
remove it; typing in an editor field never deletes the selected object. These shortcuts are available only during Clean up. Each saved change can
be reversed with **Undo map edit** or reapplied with **Redo map edit**. Original
observations remain available for comparison; edited maps need fresh task/route
review. The existing Add object and detailed editor remain available.

**Save course → Save labeled map to GPS recordings** writes the current object
map, including corrected colors, types and positions, to a new JSON file under
`gcs/recordings/`. It preserves existing recordings and does not save routes or
execution approval. Import that file normally to reuse the labels. Compose mounts
this directory at `/recordings`; custom deployments can set `GCS_RECORDINGS`.

See [map compiling](../docs/map_compiling.md) for the complete workflow, profile
measurements, scoring assumptions, file format and session APIs.

To practice with rotated and imperfect full courses, run `make random-course
SEED=45` from `simulation/`, open its preview, and import the generated
`observations.json`. See [random course testing](../simulation/docs/USING_THE_SIM.md#random-full-course-layouts)
for repeatable seeds, variation levels and matching Gazebo launches. Preview
observations contain no course assignments and are synthetic, unverified inputs.

The browser first calls `POST /api/session`, keeps the returned `session_id` only
in memory, and sends `X-Planner-Session` on planner requests. Unknown sessions
are rejected after restart. `PUT /api/workspace` and `POST /api/import` require
the current `revision`. `run_draft.steps` contains `{id, type, setup}` objects;
manual `setup.waypoints` are explicit input. Clients cannot publish generated
geometry through workspace edits. Generation publishes only if both input
revision and interruption epoch still match. Superseded client responses are
also discarded. `POST /api/return/prepare` sends Stop and prepares the session's
frozen target; it may carry current reviewed inputs with their revision.
`POST /api/reset` clears planning only. `/api/status`, Stop, Disarm and passive
telemetry remain independent of planner authority. Mission commands still use
the boat-owned HTTP interface; the unchanged boat envelope contains GPS waypoints,
one speed, finish limits and timeout.

## Development checks

```bash
make -C gcs test                 # containerized backend/API checks
npm --prefix gcs/frontend test
npm --prefix gcs/frontend run build
make -C simulation validate
```

Raw evidence belongs under ignored `simulation/logs/`. Independent movement
assessment checks actual hull clearance, ordered instance passages, contacts,
channel containment and stopped settling. Passing UI/static planning checks
does not establish movement or physical-boat acceptance. See
[Milestone 1](../docs/milestone1.md) for recorded configurations and limitations.

## Live map telemetry

**Go to boat** in the map toolbar centers the map on the most recently reported
boat position while keeping the current zoom. It works without a course map and
does not enable automatic following. The button is disabled until usable
coordinates arrive. Stale telemetry and unavailable/stale GPS fixes are labeled
below the map; centering on a reported position does not establish its accuracy
or authorize a vehicle command. **Full course** restores the course overview.

### Field connections: RFD telemetry and Jetson mission API

The selected field topology uses two independent links:

```text
Pixhawk -> boat RFD ~~~ shore RFD -> shore USB -> GCS passive map telemetry
GCS -> Wi-Fi/Ethernet HTTP -> Jetson boat app -> local MAVLink -> Pixhawk
```

The radio reader consumes heartbeat, position/heading/speed and GPS fix. It
sends no commands. Mission upload/start/stop/disarm, operation acknowledgements
and boat-owned progress use HTTP to the Jetson. Live radio position alone does
not establish mission readiness. The radio and Jetson links must refer to the
same Pixhawk; verify system/component IDs in telemetry and boat `/api/status`.
RFD model, wiring, radio settings, port assignment and physical performance
remain to be checked on the actual hardware. See the
[boat field setup](../boat/README.md#jetson-field-connections).

On the **shore computer**, from `gcs/`, build once before heading outdoors
(and explicitly after application updates):

```bash
make build
```

Then start the same way for offline planning, simulator or field use:

```bash
make run
```

No radio, simulator or Jetson is required to boot. In **Connections**, select
**Field**, enter the Jetson API address when available, and choose **Serial / RFD**.
Plug in the radio, click **Refresh devices**, select its `/dev/serial/by-id/` path,
set the radio baud (115200 for the current bench radio) and vehicle/component IDs
(1/1 for the current controller), then **Apply & connect**. To use simulation,
select **Simulator** and **Apply & connect** in the same dialog.

Open `http://localhost:8080`, then **Connections** beside the vehicle indicator.
The bottom **Connection details** panel retains compact active-link diagnostics.
For an alternate browser address/port, set `GCS_ORIGIN` to that exact origin
(for example `http://localhost:8086`) before recreating the container. Browser
module/style requests also carry an origin; a mismatched value returns 403 and
can leave the page blank. Compose passes this setting through; the default
remains `http://localhost:8080`.
It shows the configured mission URL and telemetry device, independent link
states, serial baud, selected IDs, GPS fix and device-open errors. A reachable
HTTP API can still report stale vehicle status. Existing fresh boat status
checks continue to govern execution controls. For a read-only check in another
shore terminal:

```bash
curl --fail http://localhost:8080/api/connections
curl --fail http://localhost:8080/api/status
curl --fail http://localhost:8080/api/telemetry
```

Loading the full competition map and planning a route remains available offline.
These checks and map loading send no vehicle commands. An HTTP receipt is still
not confirmation of upload/start success; inspect the boat operation result.

Environment variables seed the first connection configuration. After initialization,
`/data/connections.json` takes precedence, including after container restart.
Change the active shore connections in **Connections** without restarting the
GCS. The normal Linux container binds the host device directory read-only and
permits USB serial device access (ttyUSB/ttyACM) for the host dialout group.
New USB devices appear without recreating the container; missing devices are
reported in the dialog. This does not use privileged mode. The Jetson boat application's own transport settings
remain startup settings. The GCS starts every page/restart with an empty planning
session and never replays commands on reconnect.
Stop the field GCS with:

```bash
make down
```

Connection profiles in the web app are the normal configuration interface.
`field.env` remains an optional first-start seed via `ENV_FILE=field.env`;
saved profiles take precedence. `ENV_FILE` defaults to empty and `SERIAL` to `0`.
The legacy `SERIAL=1` overlay is optional and requires its configured radio to
exist at startup. It is unnecessary for the standard Linux USB serial setup.
If a radio uses a group other than dialout, set `GCS_SERIAL_GID` to that numeric
group when launching; the default launcher discovers the host dialout group.

The boat HTTP API has no authentication or encryption by default. Use an
isolated, trusted control LAN and bind the boat to its intended interface;
do not expose it to a public/shared network. No physical radio, Wi-Fi coverage,
Jetson image compatibility or real-boat acceptance is implied by configuration.

### Editable connection profiles

**Simulator** starts with the loopback API `http://127.0.0.1:8091` and passive
`udpin:127.0.0.1:14550` feed (IDs 1/1). **Field** starts unconfigured unless
initial environment settings differ from those defaults. Enter the Jetson's
HTTP(S) origin, then choose UDP (`udpin:ADDRESS:PORT`) or Serial / RFD with the
device path available **inside the GCS container**, baud and expected IDs.
Use the host `/dev/serial/by-id/...` path with normal `make run`. **Refresh devices**
lists visible serial ports and retains a configured missing path with its
availability/permissions. If an older saved profile uses `/dev/gcs-radio`, change
it to the radio's by-id path and apply once; that alias belongs to the legacy overlay.

Selecting a profile or typing changes only the dialog draft:

- **Test API** sends only `GET /status` to the entered origin. It reports
  reachability, vehicle identity and freshness without changing the active API.
- **Save profile** saves valid settings and the selected profile. The effective
  active settings remain separate, including after restart.
- **Apply & connect** saves and activates the draft. Only a changed telemetry
  endpoint/baud/ID configuration replaces the single passive reader. Existing
  browser streams follow that reader, with cached position/freshness cleared.
- **Cancel** discards unsaved edits. Built-in Simulator defaults remain available
  for explicit recovery, even after that profile has been edited.

The dialog distinguishes Connecting, Waiting for vehicle, Live, Stale and
connection errors. A configured transport or reachable API alone is not live
vehicle confirmation. When both links are fresh but system/component IDs differ,
a clear mismatch blocks Upload and Start. Missing passive telemetry alone does
not add an execution prerequisite; boat-owned freshness checks still apply.

One backend process owns these settings across all browser tabs. Concurrent
saves/applies use a revision check and show a reload conflict instead of
silently overwriting another operator's changes. A mission API origin change
expires **every** planner session: reload a map, review settings/tasks, generate,
validate and approve a new run. Uploaded authority, operation ownership and
return targets from the prior boat cannot transfer. A telemetry-only change
retains the map/run/approval. Tabs discard superseded status and planning responses.

Switching the mission API first checks the **old** boat. Fresh status must show
disarmed, speed ≤0.20 m/s, outside AUTO and not executing/starting/uploading,
with no queued/running commands. If status is unavailable/stale, explicitly
acknowledge that its state is unknown. Switching sends no Stop, Disarm or other
vehicle command. Apply is refused while vehicle commands are in flight or have
unresolved outcomes. Status and operation queries, Hold / Stop and Disarm stay
available for reconciliation; Stop's request does not wait for a planner lock.

For a lost receipt or unknown result, inspect the current boat and choose
**Reconcile status / operations**. Known operation IDs are queried against their
original target/generation. Explicit acknowledgment can resolve unknown outcomes
only with fresh disarmed/stopped/non-AUTO status and a boat operation summary
showing no queued/running command. This requires the updated boat app's read-only
status summary; missing summaries give an actionable refusal. The boat journal
also reveals unfinished commands after a GCS restart. Reconciliation never
restores a prior approval or sends a vehicle command.

Connection settings alone are written atomically to `/data/connections.json`
(the default Compose bind is `simulation/logs/gcs/connections.json`). Maps,
routes, approvals and return targets are never saved there. An invalid/corrupt
file or failed initialization leaves a visible recovery state with **no active
connection**; choose/correct a profile and explicitly Apply. Failed saves leave
current connections/settings intact. No failure automatically falls back to a
different endpoint/profile. If reader shutdown fails, no second reader starts;
restart GCS to recover that exceptional state. Keep one Uvicorn worker.

Connection endpoints are `GET /api/connections`, `POST /api/connections/save`,
`POST /api/connections/apply`, `POST /api/connections/test`,
`GET /api/connections/serial` and `POST /api/connections/reconcile`.
Mutations/test use the displayed `revision`; serial discovery takes a `revision`
query argument and optional `configured` path. Save/apply bodies contain `profile`,
`settings: {boat_url, telemetry: {connection, baud, system_id, component_id}}`
and `revision`; Apply/reconcile accept `acknowledge_unknown: true` explicitly.
Test takes `boat_url` and `revision`. Telemetry events carry connection revision,
mission generation and backend identity so all tabs can invalidate old authority.

#### Isolated editable-connections review demo

The review page at **http://localhost:8087/** is labeled **ISOLATED REVIEW DEMO ·
SYNTHETIC BOATS**. Its separately tagged `maritime-gcs:editable-connections-review`
image/container uses private mock APIs on container loopback 18091 (vehicle 1)
and 18092 (vehicle 2), passive synthetic UDP 18450/18451 and a pseudo-terminal.
These addresses belong to the demo container; they are not field settings.
Its data and HTTP request audit live under
`simulation/logs/deployment-connections/editable-demo-data/` and
`editable-http-requests.jsonl`; `editable-preview.py` records its fixture.
Normal localhost:8080 and the existing 8086 preview are retained. Source
integration into GPS planner does not deploy the normal runtime; operator
deployment remains a separate step.
Physical RFD/Jetson, radio range, USB hotplug through real Docker device mappings
and network/real-boat performance still require separate acceptance.

### Telemetry inputs and freshness

Live map position comes from a separate, passive backend MAVLink reader. By
default it listens on `udpin:127.0.0.1:14550`, the simulator's existing ground
station output. UDP 14551 remains owned by the boat application. Close QGC or
give it a separate MAVProxy output: two clients must not share a consumer port.
The marker updates from a 5 Hz server-sent event stream. A large boat silhouette
with a pointed bow, forward arrow and permanent compass/degrees label makes
heading visible without hovering. It greys out at the last known position when
telemetry becomes stale; unknown heading uses a question-mark circle. The reader
does not send heartbeats, control commands or message-rate requests. Map
telemetry can work while the boat mission HTTP API is unavailable.

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `GCS_MAVLINK_CONNECTION` | `udpin:127.0.0.1:14550` | UDP input or Linux serial device path |
| `GCS_BOAT_URL` | `http://127.0.0.1:8091` | Boat HTTP(S) origin; no credentials, path, query or fragment |
| `GCS_MAVLINK_BAUD` | `57600` | Serial baud; match the radio's configured host baud |
| `GCS_MAVLINK_SYSTEM_ID` | `1` | Selected ArduPilot vehicle |
| `GCS_MAVLINK_COMPONENT_ID` | `1` | Selected autopilot component |
| `GCS_IMAGE` | `maritime-gcs:latest` | Image for build/run |

These are backend fallback defaults for a fresh data directory. Saved web-app
profiles take precedence. Configure normal connections through **Connections**;
the backend retries device-open/read errors once per second. Freshness expires
after 3 s without heartbeat or position; GPS fix/age is reported separately.

The normal Linux Compose setup supports direct USB serial hotplug without
requiring a device at startup. A host MAVLink forwarder can alternatively own
the radio and send UDP; select its UDP endpoint in **Connections**.
For running the backend outside Docker, serial access needs host user permissions.

Radio telemetry does not prove mission identity or completion; `/api/status`
retains boat-owned mission status. Snapshot and stream semantics are detailed
below.
Use the [simulator tracking test](../simulation/docs/USING_THE_SIM.md#test-live-gcs-tracking) for a
manual end-to-end check without changing route approvals or controller settings.

## Telemetry development checks

Tests: `PYTHONPATH=.. python3 -m unittest discover -s tests -v` and
`cd frontend && npm ci && npm run build`. Container builds use the committed
npm lockfile. Loopback remains the development default. The selected private-LAN
field configuration is documented above; physical networking and authentication
remain unqualified.

## Telemetry filtering and recovery

- `GET /api/telemetry` returns a thread-safe latest snapshot.
- `GET /api/telemetry/events` emits that snapshot every 200 ms (5 Hz), including
  advancing freshness ages. Each client samples current state; there is no
  accumulating per-client history queue. Disconnecting a client leaves the
  shared reader running.
- `GET /api/status` and mission commands retain their existing boat HTTP path.
- Application lifespan starts/stops the reader. Missing serial devices, occupied
  ports and read errors are reported in snapshots and retried after one second.
  Normal Linux startup sees USB replugged devices through the directory bind;
  only the legacy fixed-device overlay can require container recreation.

Only the configured system/component is accepted. A matching ArduPilot
ground-rover or surface-boat heartbeat is required before using its position or GPS messages.
`GLOBAL_POSITION_INT` supplies estimated WGS84 latitude/longitude (1e7 scale),
heading (100 scale) and horizontal speed from velocities (100 scale). Invalid
coordinates are rejected. Unavailable heading/velocity becomes null without
inventing values or discarding an otherwise valid position. `GPS_RAW_INT`
supplies fix quality independently.

Snapshots include position, heading, speed, mode/armed state, GPS fix, vehicle
IDs, source boot timestamp, session ID and independent heartbeat/position/GPS
ages. Position is stale when heartbeat or position is missing or older than
3 s, or the transport is in error. A fresh position is still an autopilot
estimate: GPS fix/age remains visible through the API and does not establish
position accuracy or whole-hull clearance.

Duplicate/backwards position timestamps cannot replace newer samples while
position is fresh; unsigned timestamp wrap is supported. After a stale position,
a backwards clock can begin a new session to recover an autopilot reboot. A
heartbeat returning after a gap also clears cached state and begins a new
session. This deliberately permits a short stale interval during reboot
recovery. Source-clock filtering cannot authenticate telemetry or distinguish
all delayed frames from a restarted source.

The browser timer advances telemetry age and detects silent streams. There is
no prediction, route snapping or automatic command on reconnect. Radio telemetry
does not carry the HTTP mission envelope to the onboard Jetson. That uses the
separate configured Wi-Fi/Ethernet HTTP connection. Physical network operation
remains unverified. Host serial drivers remain outside the container.

## Recorded telemetry validation and limits

All 25 GCS tests passed in the `maritime-course-gcs:live-position-test` container.
The suite exercises real MAVLink frames over local UDP and a pseudo-terminal
serial device, checking configurable baud, source filtering, unit conversion,
invalid/sentinel fields, timestamp ordering/wrap/reboot, freshness, occupied
ports, retry after transport error and shutdown. A real Uvicorn/HTTP/SSE test
feeds changed positions, checks movement through the stream, stops the feed,
checks stale last-known position, and verifies snapshot access after client
disconnect. It runs with the boat HTTP helper blocked, demonstrating telemetry
independence. Existing command and route approval tests remain in the suite.

The production container build compiles the React frontend. Compose checks cover
both UDP and the optional serial device configuration. The operator reported
working live movement during simulator testing. A subsequent live Chrome check
confirmed the oriented silhouette and permanent heading label using the running
simulator's telemetry. Its local screenshot is retained at
`simulation/logs/gcs-boat-marker.png`. This was a rendering check, not a new
automated full-course or clearance evaluation. Physical RFD900 operation and RF
coverage/latency remain unverified. Before hardware use, measure actual message
arrivals and visible lag; the 5 Hz backend stream cannot create source updates that the radio
does not deliver. Configure one owner for any future message-rate requests so
stations do not compete with simulator/vehicle telemetry configuration.

### References

- [MAVLink common messages](https://mavlink.io/en/messages/common.html#GLOBAL_POSITION_INT)
  defines position, velocity and heading units and unavailable values.
- [Pymavlink](https://mavlink.io/en/mavgen_python/)
  documents UDP and serial connection setup.
- [MAVProxy telemetry forwarding](https://ardupilot.org/mavproxy/docs/getting_started/forwarding.html)
  documents serial input and multiple local/network UDP outputs.
- [Requesting MAVLink message streams](https://mavlink.io/en/mavgen_python/howto_requestmessages.html)
  documents rate requests, which this passive reader does not issue.

## Historical fixed-order workflow note

The following operator note predates Run builder and describes the former
Single task / Competition run interface. Use the current card workflow above.

Individual tasks need reviewed assignments, not individually generated routes.
When assignments are already saved, review their geometry and confirm each
task in the run builder. If **Generate competition run** is disabled, check that
at least one task is selected, each selected task is confirmed, the common
boundary has at least three corners, settings/budget are valid, and Live boat
telemetry is fresh. A run initialized from a manual draft may have no boundary:
click **Add boundary corners**, click corners around the entire intended run
and boat start, then **Done / cancel tool**. Use **Review run geometry on map**
to check the tasks before confirming them. Shared entrance confirmation becomes
available after all selected task reviews and **Review shared entrance gate**.


The complete Run builder GCS source is maintained on `dev/rover-validation`.
Rebuilding this checkout preserves the planner interface, connection profiles,
flight-mode header and map workflow. Both ArduPilot ground rovers and surface
boats use the same position/heading marker and reviewed mission workflow.
The live marker comes from the passive MAVLink connection, independently of
boat HTTP status; a live mission connection alone does not establish fresh map
telemetry. Unrelated vehicles, wrong source IDs and stale telemetry remain
rejected. See the simulator guide for the isolated Gazebo rover environment.

### Image source identity

`dev/rover-validation` is self-contained for the run-builder UI and its backend.
Both ArduPilot ground-rover and surface-boat telemetry use the same map marker
and mission workflow. Build/run from this branch; no other branch is required.
Normal builds stamp the source commit, branch and dirty status. See the
[image identity checks](../simulation/docs/USING_THE_SIM.md#verify-which-source-an-image-runs)
to compare the running container ID with the tag and inspect its source labels.

### Command-result polling and run review

The browser polls unresolved command results sequentially. Each read has a
5.5-second timeout; failed reads are retried after the polling pass, with a
one-second delay between passes. Completed, failed, cancelled and unknown-outcome
results remain visible without further polling. Changing the command list or
leaving the page cancels the pending read; polling never resends vehicle commands.
Unknown outcomes still require inspecting the actual vehicle state before retrying.

Run review identifies tasks by their position and name (for example, `Task 2:
Slalom`), including connector destinations. Full internal task IDs are available
in the expandable diagnostics. Live waypoint counts and execution details appear
only when the vehicle mission matches the reviewed mission. Command polling and
the run summary are maintained in separate frontend modules.

### Drone track report import

Use **Map → Import JSON / CSV** to open one `maritime.track_report` JSON
snapshot with `schema_version: 1`, such as one line from the drone's
`reports.jsonl` saved as a `.json` file. The existing API entry point is
`POST /api/import` with `X-Planner-Session` and a body containing the current
`revision`, `format: "json"` and the file text in `content`.
The synthetic boundary fixture is
[`tests/fixtures/drone-track-report-v1-synthetic.json`](tests/fixtures/drone-track-report-v1-synthetic.json),
the final report from the drone's deterministic analytic replay.

The importer uses the producer's schema and reads the WGS84 latitude/longitude
of every track as a point with its original ID. IDs are scoped to the survey,
and each import replaces the previous session map. Category and planning type
start as unknown and require operator review. The latest track observation
determines the displayed capture time. **Drone report evidence** shows track
status, last observation and the source's reported ellipse. The original JSON,
including height, timestamps, provenance, covariance and shared factors, is
retained in the map and reviewed-course save. The boat buffer remains an explicit
operator setting. Synthetic reports are available for offline planning and
cannot be uploaded or started.

**All v1 reports are review-only**, including recorded or hardware reports.
Check the oldest observation across the entire survey and expand **Drone report
evidence** for per-track UTC times, age at report time, estimate and association
status. Predicted or stale estimates retain the last actual observation time.
Inspect unresolved conflicts, retired candidates, gaps and capacity warnings
before assigning course roles. Revisit the source frames where needed.

Import a [distance fit](../drone/README.md#survey-integrity-and-optional-distance-fit)
as JSON to compare ENU positions. The raw map opens first. **Use adjusted
positions** replaces matching track centres after a successful fit. **Use raw
positions** restores them. Both actions keep labels and invalidate the old
route. Save a reviewed course to retain edits, the source report, both sets
of coordinates and the fit audit. A labeled-map reimport also recovers the
original observations. The backend checks ENU against WGS84, timestamps,
covariance components, ellipses, IDs, source consistency and evidence digest.
The digest detects inconsistencies. It cannot authenticate an independently
retyped set of manual points.

Approval, Upload and Start each check the immutable evidence. With a draft,
the check uses current UTC plus travel time to the end of the closest leg
(latest on ties), at commanded speed. Delays after Upload thus count again at
Start. `GCS_SURVEY_MAX_AGE_S=120` and `GCS_SURVEY_CLEARANCE_M=1.5` are positive
simulation assumptions. Clearance includes the reported major semi-axis in
addition to the configured centreline margin. These diagnostics do not model
current, acceleration, contact or full-hull motion. Neither limit grants
qualification. The isolated test harness is confined to the simulator.
Normal manual routes, Stop, takeover and mission readback remain available.
