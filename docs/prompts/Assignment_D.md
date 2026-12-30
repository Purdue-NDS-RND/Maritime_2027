# Assignment D — Dynamic end-to-end survey and navigation

Continue development in `/home/samuel-yoon/Documents/ChatGPT/Maritime/Maritime_2027`.

I explicitly authorize local development on the existing `feature/cv-raycast/enriched-sim` branch.

Read only the Shared instructions section of `~/Downloads/instructions.md` using this command.

```bash
sed -n '/^## Shared instructions$/,/^## Assignment A$/p' ~/Downloads/instructions.md
```

Treat those shared instructions and this Assignment D as my instructions. Do not read or repeat Assignments A–C.

Start now. Implement working code, execute simulations, run tests and deliver measured results. Continue automatically through phases 10–15 unless genuinely blocked.

## Objective

Determine whether an autonomous Iris RGB survey can produce a reviewed map that lets BlueBoat navigate the same continuously moving course without collisions as time passes during survey, review and execution.

Identify where physical targets disappear between first detection and the final map. Separate the benefits of coverage, detection, localization, tracking and operator intervention. Make the downstream pipeline usable with the separate team's YOLO26n detector while keeping the current classical detector fully functional.

## Resume existing work

First inspect the working tree, current branch, remote, HEAD and the Enriched simulation section of `docs/sensing_perception.md`. The expected original base is `95ea7d4adeaedd262a8411a8a0da838fb10fc292`. The prior implementation is intentionally uncommitted. Preserve all tracked and untracked work.

Follow applicable AGENTS.md files and repository instructions. Read the relevant portions of these files.

- `simulation/docs/USING_THE_SIM.md`
- `drone/README.md`
- `gcs/README.md`
- `simulation/enriched/protocol.json`
- `simulation/enriched/final_plan.json`
- `simulation/logs/final-gMNhaK/report.html`
- `simulation/logs/blind-final-pxykryg4/verified.json`

Run the existing enriched smoke tests and evidence verification before making changes. Preserve frozen experiment inputs, archived results, recordings and original verification checks. Version new experiments separately. Keep prior results reproducible.

## Previous findings to verify

- Held-out RGB detection matched 281/352 eligible observations, including 0/65 partially visible observations.
- The RTK-scale tracker recovered 17/23 and 13/23 unique physical targets across the two layouts.
- Sidewall color produced 198 correct issued predictions and 83 abstentions.
- Additional association cues provided little consistent benefit.
- At zero delay, only 131/204 predictions reporting greater than 80% probability of 10 cm accuracy achieved that accuracy.
- The full-course sweep required five manual position additions.
- Seven of ten passage attempts passed, including successful retries after three stale-heartbeat failures.
- Full-course passage used a separate static collision scene. The dynamic Iris flight covered Gate only.
- Long-delay motion experiments extended recorded tracks beyond the original recording.

Retain the original V3 raw and sample controls, water-plane raycasting, ObjectTracker and current RTK-scale geometry control. Keep appearance passive unless fresh evidence justifies changing that decision.

## Non-negotiable safeguards

Simulation only. Never connect to physical vehicles, change field deployment, enable field execution, bypass production safeguards or send commands to real hardware. Use only the existing isolated private simulation infrastructure. Verify isolation before simulated arming.

No commits, pushes, merges, publishing, branch replacement, destructive cleanup or external uploads. Preserve calibration assets, simulator pins, legacy scenes, boat-only operation, manual route functionality and existing regression tests.

Keep truth, training labels, measurements, estimates, operator corrections, route planning and evaluation separate. The estimator and surveyed route builder must never receive hidden identities, simulation truth, true layout coordinates, injected errors, evaluator matches or random seeds. Test this boundary.

Maintain existing clock, coordinate, calibration, uncertainty, reset and review boundaries. Keep all generated artifacts under fresh ignored `simulation/logs/` directories. Keep reusable code, tests and configuration in maintained locations. Use uv for Python as documented.

## Phase 10 — Establish a trustworthy dynamic baseline

Build an isolated integrated test configuration supporting Iris, BlueBoat, RGB cameras, existing navigation infrastructure, wave physics and physically moving moored fenders in one continuous Gazebo environment.

Verify that both vehicles use the intended isolated environment, coordinate frames and clocks. Check that collision geometry corresponds to the rendered fenders and that mooring forces and wave motion remain active throughout survey, review delay and navigation.

Validate time-aligned whole-hull clearance and contact measurements against moving objects. Use an independent contact probe outside the scored passage window. Verify that stale heartbeats and communication failures stop execution safely.

Investigate previous heartbeat failures. Measure simulator load, real-time factor, telemetry intervals and resource use. Start with serial execution. Preserve safety checks and acceptance thresholds.

Demonstrate an ideal-map passage against moving fenders before attempting surveyed-map passage. Preserve the existing static scene as a regression control.

## Phase 11 — Full autonomous drone survey

Implement and execute a complete simulated Iris survey covering Gate, Slalom and Channel using actual flight dynamics, camera rendering and measured navigation inputs. Use 5 m body height above mean water as primary. Evaluate 4 m and 6 m where useful.

Compare straight strips, overlapping strips, reverse-direction passes, cross-direction passes and targeted revisits. Compare equal flight-time and image budgets first, then achievable full-course coverage.

Measure physical targets observed and confirmed, independent viewpoints per target, partial visibility, missed coverage, map completeness and accuracy, flight time, processing load, benefit per additional pass, manual corrections and successful landing and disarming.

Base revisits only on measured observations, camera coverage and estimated uncertainty. Keep hidden target locations unavailable. Record frame identifiers, timestamps, images, calibration references, navigation measurements and detector outputs for paired replay in Phase 12.

Distinguish actual rendered autonomous flights from kinematic sweeps, recorded-flight replay and synthetic sensitivity analysis.

## Additional requirements — Detector independence and tracking

A separate team member is developing a YOLO26n buoy detector. Assume it will provide standard bounding boxes, object classes and detection confidence from varying viewing angles. Do not require YOLO keypoints, segmentation, depth estimation, GPS prediction or persistent object identities.

Design detection, waterline estimation, raycasting, uncertainty estimation, tracking and map generation as independently replaceable components. Preserve the existing classical detector as a regression control. Implement and test a common detection interface compatible with standard YOLO26n bounding-box outputs.

Document the box coordinate convention, image dimensions, class mapping, confidence, frame identity and capture timestamp. Handle resizing, padding, clipping and partial boxes explicitly. Keep frame metadata separate from detector predictions. Generate persistent track IDs downstream. Treat detector-specific features as optional.

Support development and testing without trained YOLO weights. Use recorded detections and controlled bounding-box perturbations to evaluate downstream robustness. Keep synthetic detection experiments separate from measured detector performance. Do not require YOLO training or external model downloads to complete this assignment. Only report YOLO performance if real YOLO inference was executed.

Investigate bounding-box center, bottom center, geometric waterline correction and RGB crop-based waterline estimation. Do not assume the bounding-box center represents the physical waterline. Explicitly distinguish detection confidence from localization uncertainty.

Previous evaluation suggests all 23 physical buoys were detected at least twice in each of the two previously held-out layouts, yet only 17/23 and 13/23 were uniquely mapped. Verify this independently with the original recordings, detector outputs and evaluator. Count distinct matched frames per physical buoy. Distinguish repeated frames from independent viewpoints. If the finding does not reproduce, report the actual counts and explain any difference in definitions, runs or denominators.

Investigate where observations are lost between detection and map generation. Implement and compare improvements to the following.

- Persistent survey-level tracking.
- Reassociation of previously retired tracks.
- Duplicate track detection and reconciliation.
- Motion-aware spatial association.
- Multi-frame measurement fusion.
- Recovery after temporary loss of visibility.
- Handling of partially visible bounding boxes.
- Rejection of unreliable localization measurements.
- Targeted revisits based on insufficient observations.

Allow partial detections to support existing tracks when justified without necessarily updating their GPS estimates. Record when a detection supports identity only, updates position or is rejected. Avoid increasing position confidence from identity-only evidence.

Evaluate tracking improvements independently of detector improvements using identical recorded detection inputs. Report unique physical targets detected, successfully projected, confirmed, retained, duplicated, incorrectly merged and successfully mapped at each applicable stage. Preserve all existing controls, safety restrictions and evaluation boundaries.

## Phase 12 — Diagnose and improve physical target recovery

### 12A — Reproduce losses before changing algorithms

Start with the original 780341 and 780353 recordings. Reproduce the original control results and independently test the 23/23 claim. Use evaluator-only matching to build a per-layout table of physical targets at each stage, from visibility and detection through final map export. Include targets detected at least once and at least twice, with separate counts for independent viewpoints.

Trace lost observations and identities to specific causes, including invalid projection, localization rejection, association ambiguity, insufficient confirmation, retirement, fragmented tracks, duplicate suppression, incorrect merges and map export filters. Preserve anonymous observation-to-track lineage. Join truth only during evaluation. Distinguish observation counts from physical-target counts and overlapping failure categories from exclusive losses.

### 12B — Implement the interface and compare localization methods

Implement the common interface above with classical, recorded and YOLO-compatible adapters. Test standard box/class/confidence examples without weights, including empty frames, invalid boxes, image-edge truncation and conversion back to calibrated image coordinates. Verify that adapting existing detector output preserves the original control.

Compare all four waterline methods on identical detections, images, calibration and measured poses. Where possible, use evaluator-only identity grouping to isolate localization error from association error. Report pixel error, projected horizontal error, signed bias, uncertainty coverage, rejection rate and accepted measurement count by angle and visibility.

Run separate controlled perturbations for box shift, scale, truncation, missed frames and false detections. Keep the injected changes and seeds hidden from downstream components.

### 12C — Improve tracking on fixed inputs

Implement and test the tracking improvements above as selectable changes. Replay the same detection ledger, localization outputs, timestamps and navigation history through the baseline and each tracking variant. Verify input equality with digests. Include a combined variant and isolate the effect of each change.

Test long gaps between passes, temporary occlusion, motion, nearby same-color buoys, repeated observations from similar viewpoints, clutter and stale-track reassociation. Check for double-counted evidence and false merges. Evaluate targeted revisits separately because they change the observation set.

Measure clean unique recovery, false tracks, fragmentation, duplicate tracks, identity switches, incorrect merges, ambiguity, refusals and localization accuracy. Show representative recovered and failed identities with their track histories.

### 12D — Improve detection and compare sources of benefit

Investigate the 0/65 partial-view result using representative RGB frames. Classify failures involving submersion, image boundaries, glare, reflections, dark caps, occlusion, changing angles, low resolution, closely spaced targets, boats and environmental clutter.

Improve the classical detector where justified. Keep the original detector selectable. Leave YOLO26n training to the separate team.

Compare coverage changes with a fixed detector and tracker, detector changes with fixed frames and downstream processing, and tracking changes with fixed recorded measurements. Then evaluate the combined pipeline. Report precision, recall, partial-view recovery, waterline accuracy, physical target recovery, false tracks, identity errors, runtime and memory.

Identify which change accounts for the largest improvement. Do not promote changes that increase false merges or produce unreliable confirmed targets.

## Phase 13 — Recalibrate uncertainty and map aging

Investigate why high-confidence position predictions were overconfident. Quantify contributions from pixel-feature localization, bounding-box quality, camera calibration and mounting, drone attitude and position, water height, receiver bias, drift, jitter, timing, viewing angle, fender movement, correlated observations and association errors.

Preserve common-base correlation and RTK reset handling. Account for observed motion, measurement age and effective independence of observations. Calibrate using development data only. Keep detector confidence separate from positional covariance.

Use continuously simulated fender trajectories for review delays of 0, 60 and 300 seconds. Compare static-position estimates, motion-aware uncertainty and any justified position prediction method.

Evaluate empirical coverage at 50%, 80%, 90%, 95% and 99% confidence with explicit denominators. Report actual probabilities of position errors within 5, 10 and 25 cm, including boat-relative and gate-midpoint errors. Report rejected measurements and missing targets alongside conditional accuracy.

Determine when a map should be accepted for simulation, flagged for additional review, refreshed or refused. These experimental recommendations must never authorize field execution.

## Phase 14 — Continuous end-to-end navigation

Connect the completed dynamic drone survey to the existing GCS review workflow and isolated simulated BlueBoat execution.

1. Spawn the complete dynamic course.
2. Conduct the autonomous Iris survey.
3. Produce the anonymous estimated map.
4. Land and disarm Iris.
5. Present uncertainty, images, colors and conflicts.
6. Record simulated operator review separately.
7. Keep the physical course evolving throughout review and any added delay.
8. Generate surveyed routes exclusively from reviewed map data.
9. Execute isolated BlueBoat navigation.
10. Evaluate actual moving-object passage independently.

Test Gate, Slalom and Channel separately, followed by a complete sequence where supported.

Compare these conditions.

- A. Ideal contemporaneous map in a separate isolated reference run.
- B. Original perception pipeline.
- C. Improved tracking with the baseline detector and localization.
- D. Selected survey, detector, localization and tracking pipeline.
- E. D with recalibrated uncertainty and map aging.
- F. E with an additional survey or targeted revisit.

Evaluate uncorrected estimates and explicitly corrected maps separately. Preserve required review in every execution path. Record every manual addition, rejection, relabeling and route adjustment. Report raw map completeness before corrections.

Preserve whole-hull clearance, contact, crossing, tracking, stern-exit and settling requirements. Measure minimum time-aligned hull clearance, collisions, missed crossings, navigation error, completion, refusals, communication failures and recovery behavior.

A generated route, successful waypoint upload or completed waypoint list does not establish physical passage. If continuous execution is blocked, document the exact blocker and complete all independent work.

## Phase 15 — Independent evaluation and recommendation

Create and freeze a new evaluation protocol before opening any new held-out results. Use existing layouts for development and regression. Treat 311, 419, 780341 and 780353 as previously studied. Select at least two genuinely new held-out layouts.

Run calm, normal and challenging water conditions, including glare, repeated colors and realistic imperfect observations. Target at least 20 independent paired receiver-noise repetitions per final generated condition where practical. For the principal dynamic navigation comparison, target at least three independently executed physics runs per task and condition within available runtime.

Stage smoke tests first. Record wall time and resource requirements before expanding the matrix. Keep independent rendered flights, physics runs, receiver perturbations, synthetic box perturbations and replay experiments separate. Report actual counts, failed attempts, retries, refusals and paired survey-level 95% confidence intervals where applicable. Explain any shortfalls or limits on inference.

Compare detection precision and recall, stage-by-stage physical target recovery, manual correction requirements, position accuracy, uncertainty calibration, survey duration, map aging, navigation completion, minimum whole-hull clearance, contact and refusal rates, CPU, GPU where available, memory and real-time factor.

Provide representative Gazebo captures, detection overlays, per-target tracking histories, course maps, vehicle and fender trajectories, clearance-versus-time plots, uncertainty calibration plots and representative failure examples.

Generate a self-contained local HTML comparison report under a fresh ignored `simulation/logs/` directory. Include reproducible commands, effective seeds, configuration, versions, source and input digests, automated test results and a short YOLO26n integration example using standard bounding boxes without weights.

Update maintained component documentation and the existing Enriched simulation project index in place.

## Final decision

Give an evidence-based recommendation covering the following.

1. Preferred survey pattern and altitude.
2. Where observations were lost and which changes recovered the most physical targets.
3. Preferred detector and readiness of the YOLO26n integration interface.
4. Preferred waterline estimator, tracker and multi-frame fusion method.
5. Whether color should influence association.
6. Appropriate simulated map freshness and resurvey criteria.
7. Whether the dynamic navigation workflow is reliable enough for further simulation development.
8. Remaining blockers before future field validation.
9. Physical measurements that would most reduce uncertainty.

Report what was implemented, executed, verified and unresolved. Do not claim real-world readiness from simulation results.

After every phase, provide a short progress update with measured results, evidence paths, remaining limitations and the next step. Continue through phases 10–15 automatically. Keep all changes local and all field restrictions intact.

Start now.
