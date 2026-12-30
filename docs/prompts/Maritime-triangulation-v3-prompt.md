# Maritime 2027 — Multi-view triangulation and survey validation

Work in `Purdue-NDS-RND/Maritime_2027`. Implement, test, document, commit and push the work below **only on `feature/cv-raycast-v3`**. I explicitly authorize creating that branch and publishing it. This supersedes the branch restrictions in the existing repository instructions for this task only.

The main question is whether multi-view triangulation can produce a more complete and accurate buoy map for the boat using our existing drone, camera and ordinary GNSS. Compare it with the current ray–water-plane method under the same conditions. Investigate flight patterns, sensor uncertainty, target reference points and the boat's ability to use the map. Make the changes and run the experiments. Deliver a recommendation supported by results.

## 1. Branch, baseline and workflow

- Verify the repository, remote, current checkout, uncommitted work and live GitHub branch heads before making changes. The last observed v2 head was `c47e8d75497a19e6649431025b54a4ab4b7c0f8a`. Check again. If v3 does not exist, create it from the verified latest `feature/cv-raycast-v2` commit. If v3 exists, preserve its work, inspect its ancestry and use its current head. Record the exact starting SHA and the v2 comparison SHA.
- Preserve unrelated work. Use a separate worktree for v3 if the current checkout is busy. Do not commit, merge, push or change other branches, force-push, delete branches or alter permissions. If v3 has diverged, compare against an archived v2 tree without merging it. Keep a clean baseline archive outside the working tree.
- Read `AGENTS.md`, `drone/AGENTS.md`, `REVISIONS.md`, `drone/README.md`, `drone/LLM.md`, `drone/TASKS.md`, `docs/geolocation.md`, `docs/uncertainty_tracking.md`, `docs/ros2_geolocation_packages.md`, `docs/design.md`, `docs/milestone1.md`, `docs/SAM_Drone_Sim_Usage.md`, `simulation/docs/USING_THE_SIM.md` and the relevant boat and GCS guides. Use the repository's uv workflow for drone Python and existing Makefile, ROS and Docker workflows for simulation.
- Review the historic boat-camera experiments using read-only Git history. See `f090e69:Simulation/docs/BUOY_BENCHMARKS.md` and `3c7da98:Simulation/docs/RGB_BUOY_MAPPING.md`. Learn from their geometry checks and bearing-only EKF. Keep the current architecture.
- Preserve the existing camera calibration, ordinary GNSS assumptions, ArduPilot navigation, correlated-error tracker, manual boat workflow and GCS field safeguards. Keep raycasting as the default and a reproducible control. Make experimental methods explicitly selectable. No new hardware, RTK requirement, full SLAM rewrite or field deployment.
- Run baseline tests and reproduce the v2 survey examples before editing. Record differences and failures. Keep raw logs, bags, image sets, generated worlds, model weights and build outputs outside Git. Use fresh ignored output directories and avoid interfering with other running systems.

## 2. Explain and reproduce the comparison

Use the same calibrated pixels, camera positions, camera orientation, image timestamps and target reference point for both methods. A ray starts at the camera and points toward the observed feature. The existing method intersects each ray with the assumed water surface and combines the resulting horizontal positions. Triangulation estimates a point in three dimensions from several rays taken at different camera positions.

Reproduce these preliminary checks from prior work. They are reference results to verify, not targets to tune toward.

- In scripted case 001, target 2 appeared in images 4–9, numbered from one. The first three views were about 3–5° from straight down and the last three about 41°. The widest camera separation was about 4.06 m. The largest angle between rays was about 39°.
- With the same +20 cm height error on every camera position, the revised raw map's horizontal error for target 2 was about 0.89 cm. An unweighted 3D fit to the six rays gave about 0.09 cm horizontal error and a point about 19.76 cm above the true water surface. Explain why a common vertical shift moves a free 3D fit vertically. Check whether the result changes when height errors vary between views.
- For this diagnostic, group rays by known target ID outside the estimator. Require three observations and at least one pair with 1 m camera separation and 5° between rays. Solve for the point minimizing the sum of squared perpendicular distances to the rays. Require positive distance along each ray. Use the saved camera calibration and full camera offset. Use the same time interpolation as the current pipeline, especially on the rendered flight.
- Case 001 produced 15/23 triangulated targets and 23/23 current unique tracks. On the same 15 targets, horizontal p95 was approximately 1.14 cm for triangulation and 2.09 cm for the current map. The other eight had only 0.70 m between their farthest camera positions.
- The rendered Iris flight gave 22/23 triangulated points with known IDs and 19/23 current unique tracks. On the same 19, p95 was about 19.69 cm versus 25.10 cm. On target 2 alone, the current method was better on that flight. In the 1° heading-bias case, triangulation gave about 7.69 cm p95 versus 1.49 cm for the current method on the same 15 targets.
- Reproduce from the archived code, existing scripts and local recordings if available. The earlier rendered recording was under `simulation/logs/drone-sitl/20261225T175025Z-lABzjZ/`. If unavailable, make a fresh recording and label it separately. Record missing evidence and report actual values.

Keep the known-ID comparison as a geometry diagnostic. In the primary comparison, each method must find its own associations. Never give simulator object IDs, perfect positions, evaluator labels, scene poses or injected fault values to the estimator. The simulated sensor generator and independent evaluator may use truth. A decoded tag ID can be used only in a separately labeled assisted experiment. Keep original observations and the decisions that produced each track.

## 3. Implement the estimators and association

Build a source-neutral, tested way to retain the camera centre, unit world ray, pixel reference, time, pose and uncertainty for each accepted detection. Reuse the existing calibration, crop and rectification checks, ENU/FLU conversions, clock mapping, interpolation, reset checks, camera offset and source provenance. Preserve existing behavior for the baseline.

Compare these methods on identical inputs.

1. Archived v2 raw raycasting and tracker.
2. Current raycasting with the proposed uncertainty and association improvements, independently switchable.
3. A simple multi-view least-squares fit as a diagnostic.
4. A practical multi-view estimator that handles noisy positions, imperfect rays, ambiguous matches and outliers.
5. An optional hybrid that uses the water surface as an uncertain constraint when justified. Compare this with a free 3D fit. Retain a separate raycasting fallback for weak geometry and report exactly when it was used.

For triangulation, implement a clear, reproducible solution. A suitable starting point is to minimize the squared distance from a point to each ray using the projection matrix `I − ddᵀ`, where `d` is the unit direction. Check numerical conditioning, useful separation, angle between rays, positive range, residuals and estimated uncertainty. Add a robust fit or angular/reprojection refinement where the data justify it. Evaluate the effect of using several nearly identical views. Do not count repeated frames with shared errors as independent evidence. Keep the 3D result, its uncertainty, the horizontal position and the estimated height residual available for inspection. Identify when the observed point is above the waterline.

Use a bounded history of useful views. Test tentative tracks that can collect bearings before a reliable position exists. Compare predicted viewing directions, pixel or angular residuals and uncertainty to match new observations. Handle repeated colors, identical classes, close pairs, occlusion, clutter, missed detections, revisits and conflicting assignments. Keep confirmed landmarks for revisits. Surface unresolved conflicts, capacity exhaustion and survey gaps. Never silently merge nearby buoys or invent missing targets. Record why a point was accepted, deferred, rejected or assigned to a new track.

Keep the existing Kalman-style tracker and ArduPilot EKF3 as controls. If a bearing-only EKF is useful, test it as a separate option after multi-view initialization. Do not use the same initialization observations twice. Compare its benefit against a simple batch fit before adopting it. Preserve source evidence, map identities and the existing GCS report contract or provide a documented compatible extension.

## 4. Find a better survey flight

Use the existing scripted viewpoints for regression. Add physically continuous trajectories and run actual Gazebo Iris and ArduCopter SITL flights. Record rendered RGB and simulated navigation at image time. Use the production camera and pose path. Keep generated-pixel trials distinct from rendered trials.

Compare the existing flight with practical alternatives.

- A straight pass with a downward camera.
- Two parallel passes on opposite sides of the gate or course, with overlapping views.
- A crossing or dogleg pass where space allows. Include a second viewing direction for objects near the edges and ends.
- A short revisit of targets with weak geometry. Compare this with a fixed route of equal duration.
- Sweep safe, supported altitude, speed, pass spacing, camera overlap, image sampling interval and turn geometry. Include the existing 4.5 m commanded Iris flight, the 5 m scripted case, and 0.6 and 2 m/s continuous motion where supported. Use the actual camera field of view and calibrated image boundaries. Compare near-vertical views with 30° and 45° off-nadir limits and the existing limit.

Plan flights from an operator-defined survey area or observations available at the time. Do not generate an operational route from hidden true buoy coordinates. Clearly label any idealized geometry experiment. Keep each route within the simulator's supported limits. Use only the dedicated SITL environment for automated flight commands. Verify landing and disarm.

For each flight measure the number of targets seen, useful view pairs, maximum camera separation, angle between rays, weak geometry, unique confirmed targets, survey duration, distance flown, frame loss and processing cost. Compare equal flight budgets and report the additional time required for each improvement. Select settings using calibration layouts only and freeze them before testing held-out layouts.

## 5. Improve sensor and reference-point handling

Use separate calibration trials and held-out tests. Validate delivered resolution, crop, rectification, pixel coordinates, camera calibration, camera offset, body reference, height datum, water level and exposure timing. Use actual simulated telemetry where available. Keep uncertainty explicit when measurements are unknown.

Investigate the following in controlled replay and in a representative subset of live simulations.

- **GPS.** Start with case 024, where 0.12 m independent horizontal noise left only one unique current track. Model independent sample noise separately from a common translation and gradual drift. Compare several noise levels and seeds. Test +0.50 m east, time-varying offsets, and shared versus independent drone and boat GPS shifts. Evaluate the distance between the boat and the surveyed gate at passage.
- **Height and water.** Test ±0.10, ±0.20 and ±0.50 m constant errors, independent jitter, slow drift, changes in water level and combinations. Distinguish an error in reported pose from a physical change in the surface. Check whether triangulation can recover horizontal position under a common vertical shift and when it fails.
- **Attitude.** Test roll, pitch and yaw separately, including 1° biases, independent angular noise, rate errors and shared heading error. Investigate the heading-bias regression. Quantify the sensitivity to each term. Estimate uncertainties from separate calibration data and freeze them. Do not supply the injected answers to the estimator.
- **Timing.** Test exposure and pose offsets of ±20 and ±50 ms on straight flight and continuous turns. Include jitter, dropped and reordered samples, stale data, interpolation gaps, reconnects and origin resets. Preserve fail-closed handling. Verify how clock alignment affects the 3D fit.
- **Image measurements.** Use 1 and 4 px noise, ±6 px reference bias, missed detections, clutter, burst loss, occlusion and glare where supported. Compare manual waterline-centre marks, bounding-box centres and a lightweight keypoint or mask-based correction on the same images. Test whether an elevated feature can be triangulated consistently and what its horizontal position means for a tilted or moving buoy.
- **Realistic scenes.** The current Iris world uses printed ground tags. Add an isolated simulation fixture with visible floating buoy shapes at a known water level if the existing tools permit it. Preserve the original world. Include close pairs, repeated colors, stationary and moving targets, and bounded tether-like motion where supported. Verify which effects change actual motion and which affect appearance only. If trained buoy detector weights are unavailable, use manual marks or a clearly labeled simulated detection path. Do not claim tag detection as buoy detection or treat an unvalidated box midpoint as a water centre.

For every case, record seed, units, fault boundary, duration and whether errors are independent, shared or time-correlated. Apply faults before estimation. Keep truth unchanged. Report simulation assumptions separately from measured sensor data. No unsupported physical accuracy claims.

## 6. Run a reproducible comparison

Use the existing `simulation/scripts/survey_matrix.py`, `survey_compare.py`, `survey_results.py` and related tools where practical. Keep v2 reproduction intact. Add experiment configurations and commands for v3. Start with clean input, vary one source at a time, then combine representative failures. Use the fixed course, seed 45 and multiple held-out layouts including 72 and 93. Use repeated deterministic noise seeds. Keep an untouched final test set.

Use broad, inexpensive paired replays and a smaller, documented set of actual Gazebo and ArduPilot SITL runs. Compare all estimators on the same saved flight before comparing flight patterns. Include at least one real rendered flight with a changed pattern, and retain the original flight as a control. Report exactly which combinations used live SITL.

Measure and publish the following for every method and scenario.

- Physical target count, observed targets, successful projections, final unique confirmed targets, missing, duplicate, merged, false and ambiguous tracks, ID switches, rejected observations and capacity refusals.
- Horizontal error, signed east/north bias, median, p95 and maximum. Include 3D height error for triangulation, independently measured pair distances and withheld pair errors. Show the number scored and the total number of physical targets beside every result.
- Report both the full-map result and the error on the same matched targets. Keep known-ID diagnostics separate from automatic association. Report the number of targets with weak geometry and the number recovered by fallback. Never let a smaller set of easy targets appear to be a complete map.
- Uncertainty ellipse size, empirical coverage, residuals, observation age, frame loss, latency, CPU and memory. Check whether the reported uncertainty is justified. Report sample counts and variation across flights and seeds.
- Compare raw positions before any distance adjustment. Keep the existing optional distance fit separate, reversible and off by default. Check whether it improves independent position, pair distance and boat clearance. Preserve the original GPS coordinates, survey report and both maps. Test wrong correspondences, moving buoys and common shifts.

Use paired differences across runs and report the main regressions. Do not tune on the final held-out data. Explain where triangulation helps, where the current method is more reliable and when a hybrid is justified. Evaluate whether gains persist with automatic associations, real rendered inputs, limited flight time and noisy navigation.

## 7. GCS and boat validation

Use the real GCS importer, operator review, map edits, save/reload, planning, approval checks and existing isolated synthetic SITL harness. Preserve the default field block for all unqualified surveys at approval, Upload and Start. Preserve manual routes, Stop, takeover, upload/readback verification and age checks. Never enable a field bypass. Keep the exact original measurement evidence and method identity attached to reviewed maps.

Use the same controller, speed, mission cards, start conditions and clearance criteria for primary comparisons. Keep ideal simulator maps as a separate control. Run representative Gate, Slalom and Channel trials on surveyed maps. Include calm, normal and harsh presets where supported. Verify actual vehicle motion under each preset. Distinguish planning refusals, Upload or Start refusals, interrupted runs, inconclusive evidence and failures from passes.

Investigate two boat issues in separate experiments so they do not obscure map comparisons.

- **Seed 45 Slalom.** Reproduce the original exit reversal. The boat centre continued forward while the stern crossed back over the gate by about 6.7 cm in the raw trial. Add a planning check for the full hull through the exit, final turn and settling interval. Test a longer straight departure, alternative finish points and headings, and different approach geometries. The earlier edited finish passed once. Check repeatability. Keep the independent evaluator unchanged. Treat the no-reversal rule as a simulator acceptance criterion unless the competition judges explicitly confirm the scoring rule.
- **Seed 93 rough-water Gate.** Reproduce the drift after the final waypoint if practical. The prior live-start retry fell to 0.137 m clearance and needed operator Stop. Compare manual and live starts, finish placement, drift and settling. Keep original acceptance limits. Clearly label changes to controller or route criteria as secondary experiments.

Use the independent physics evaluator for minimum whole-hull clearance, contact, passage order, passing side, stern reversal and settling. Retain the 0.25 m minimum clearance and the existing five-second settling check within 1 m at ≤0.2 m/s where applicable. Record completion time, mission outcome and reasons. Include delay between survey and passage and test expiry between Upload and Start. Do not count a route that never started as successful.

## 8. Deliver, verify and publish

- Add regression tests for ray geometry, common shifts, angular errors, weak baselines, near-parallel rays, behind-camera solutions, outliers, uncertainty propagation, false associations, revisits, map integrity and failure handling. Run relevant drone, GCS, frontend, boat and simulation suites before and after the final changes. Record skips, retries and failures honestly.
- Update the existing application guides, `REVISIONS.md` and `docs/milestone1.md`. Follow repository guidance on validation reports. Include exact commands, source revisions, assumptions, scenario configurations, seeds, evidence paths and compact paired result tables. Keep original v2 evidence accessible.
- Include clear plots of target 2's six rays, the water-plane intersections and the fitted 3D point. Include accuracy versus coverage, error versus camera separation and viewing angle, flight time versus recovery, and boat clearance. Provide a short, simple 3D animation or interactive visual of the two methods using the recorded target 2 data. Show how the +20 cm error changes each result. Use plain language close to ASD-STE100 for the explanation. Define terms such as baseline, parallax, residual, bearing and p95. Keep large generated media and raw recordings outside Git and link the local artifacts in the final response.
- Preserve the existing method as the default unless the full comparison establishes a clear improvement. State the evidence and remaining limitations behind the recommendation. Keep unqualified maps review-only.
- Make focused commits on `feature/cv-raycast-v3`. Push only that branch. Verify the live remote head, ancestry, commit count, changed files and local clean state. If direct Git authentication fails, use the connected GitHub app if available, with an expected-head check, no force update and verification of the published trees. Document any changed commit IDs in the evidence.
- Finish with the baseline and final SHAs, branch link, test counts, results for each method, the recommended flight pattern, the status of the boat fixes, remaining blockers and links to evidence. If a simulator, dependency, recording or hardware limitation prevents a test, finish the independent work and state exactly what could not be verified. Do not claim field readiness from simulation.

Proceed autonomously within this scope. Work through recoverable issues. Ask only when a real blocker, a destructive operation or a significant change of scope requires a decision.
