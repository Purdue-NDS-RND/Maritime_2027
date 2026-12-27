# Maritime 2027 | Raycasting and competition readiness

## V3 survey comparison

**Keep the current water-plane method as the default. Keep all unqualified
maps review-only.** Test a separate uncertainty for each pose sample next.
Keep the existing tracker for that test. The new assignment retained too
much clutter. Use the free fit to inspect height and to check maps when the
height datum is suspect. Use the soft water constraint only for a stable
point close to a measured surface. It can bias a high point.

For the next fixed-course simulation, use the overlapping strips at a
commanded 4.5 m. Fly past both ends. Check the edge targets before stopping.
This is a candidate for a repeat, with one RGB flight per pattern. The
generated gate-strip trials do not validate a full flight on another layout.
No field deployment or hardware accuracy follows from these tests.

### Reading the evidence

The v3 start and archived v2 comparison are both
`c47e8d75497a19e6649431025b54a4ab4b7c0f8a`. On 27 December 2026 the live
v2 head matched this commit and v3 was absent. The clean checkout was used
for `feature/cv-raycast-v3`. The baseline tar is outside the tree at
`../v2-c47e8d7.tar`, SHA256
`9c70bb6535879ad6cf830c7dde05771f2e96278cd4fb6fcffc81fe432e446f9f`.
The [commands](simulation/docs/USING_THE_SIM.md#v3-multi-view-experiments)
include a direct replay with the archived interpreter. Track lists matched
exactly for 001, 024, 028 and the three recorded flights. All 68 original
matrix controls also matched the separate v2 raw run. The matrix variant
called baseline omits the profile. Use **raw** for this comparison.

- [Compact scores](docs/survey-v3-compact.csv) give recovered counts and
  horizontal p95 in cm. The p95 is the 95th percentile. About 95 percent of
  scored errors are at or below it. A missing score is unknown.
- [Inputs and known-ID diagnostics](docs/survey-v3-cases.csv) give seeds,
  duration, fault boundary and correlations, settings, full and common-set
  p95 in metres. [Automatic results](docs/survey-v3-experiments.csv) have
  168 inputs × 8 methods. Join on case. Use text for leading zeros.
  The full error uses unique, confirmed, uncontaminated matches. Read
  final_m_n against targets, including unseen objects. Missing counts
  objects with no surviving match. Duplicates and merges can also remove
  an object from the scored set. Switches include retired tracks.
  same_n, same_p95 and raw_same_p95 use the intersection with raw for
  **that row**. The denominators can differ across methods.
- Counts of projected detections include clutter. Useful pairs and weak
  geometry use grouped valid rays before bounded selection. Weak excludes
  unseen targets. Fallback counts unique points that actually used the plane.
  Height error uses absolute vertical error at the observed feature.
  Residual statistics cover retained fitted views. East and north are signed
  mean errors. Pair errors compare reconstructed distances to independent
  simulator truth. Withheld excludes available gate pairs 2–3 and 4–5.
  [Distance trials](docs/survey-v3-distance.csv) separately score 80
  assisted fits. [Motion](docs/survey-v3-motion.csv) separates planning,
  operations, vehicle state and independent physics. Original [v2
  motion](docs/survey-motion.csv) retains the separate ideal controls.
- Local evidence is under `simulation/logs/v3/`. Use the source column
  as subdirectory except for matrix, which uses the root. Inspect
  `replays/<case>/session`, `results/<case>/bearings.json`, known.json,
  maps.json, method directories and `motion/<run>/`. Reports keep the
  original observations traceable by ID and input digest. See the
  [mode guide](drone/README.md#optional-multi-view-replay). The original
  tests and logs under `simulation/logs/v2/` are unchanged.

### Why height matters

A bearing points from the camera to a feature. A ray follows that direction.
Raycasting stops each ray at the assumed water level. The tracker combines
the east and north positions. A free fit finds one point near all rays.
The residual is the shortest distance from that point to a ray. The
baseline is the distance between camera positions. Parallax is the change
in bearing. A small change makes height hard to measure.

In 001, target 2 appears in images 4–9, counted from one. The angles from
straight down are 4.96°, 2.90°, 5.15°, 40.97°, 40.94° and 41.10°.
The widest baseline is 4.063 m. The largest parallax is 39.038°.
Raise all camera positions 20 cm. Every line moves up 20 cm. Moving the
fit up by the same amount leaves every residual unchanged. Its horizontal
error stays at 0.085 cm. Its height moves from −0.238 to +19.762 cm.
The assumed plane stays fixed. The oblique rays move farther across that
plane. V2 error changes from 0.417 to 0.891 cm. With 5 cm independent
height jitter in 022, there is no common translation. The fit has 0.163 cm
horizontal error and +3.03 cm height. V2 has 0.930 cm horizontal error.
The random draws for other noise also change in 022. The local files
`rays.png` and `target-2.html` use the recorded 000 and 001 measurements.

The [geometry diagnostic](docs/uncertainty_tracking.md#multi-view-simulation-model)
groups by evaluator ID only after all maps are complete. It uses every ray,
at least three observations, a pair with ≥1 m and ≥5°, positive ranges and
a condition check. It uses the same calibrated, time-interpolated poses.

| Known-ID check | Free LS / 23 | V2 / 23 | Common / 23 | LS vs V2 p95 on common points, cm |
| --- | ---: | ---: | ---: | ---: |
| 001, +20 cm | 15 | 23 | 15 | 1.14 vs 2.09 |
| Original RGB | 22 | 19 | 19 | 19.69 vs 25.10 |
| 028, +1° yaw | 15 | 23 | 15 | 7.69 vs 1.49 |

The other eight baselines in 001 reach only 0.70 m. On RGB target 2 alone,
V2 wins 3.20 to 8.75 cm. A heading error turns each ray around a different
centre. Errors grow with horizontal range and the lines no longer meet.
A 1° error at 4 m moves a hit about 7 cm. The plane tracker can give more
weight to close views. The robust fit still scored 6.35 cm on 15/23 in 028.

### Automatic association and flight time

Each cell shows unique targets out of 23 and p95 in cm, before adjustment.
The columns use the same input streams for every row. No method gets a
target label or a fault setting. The RGB front end uses printed markers
1–23 to select quadrilaterals and intersects their diagonals. It strips
identity before association. This is a tag fixture. Decoded IDs are used
separately for scoring and simulated operator assignments after estimation.

| Method | 001 | 024, 12 cm GNSS | Original RGB | Dogleg RGB | Overlap RGB |
| --- | ---: | ---: | ---: | ---: | ---: |
| V2 raw | 23 / 1.95 | 1 / 19.75 | 19 / 25.10 | 16 / 11.28 | 20 / 14.66 |
| Sample uncertainty only | 23 / 1.99 | 18 / 15.82 | 22 / 18.94 | 21 / 9.69 | 23 / 10.83 |
| New assignment only | 23 / 1.95 | 9 / 16.22 | 21 / 24.61 | 21 / 11.07 | 23 / 17.39 |
| Revised plane, both | 23 / 1.99 | 19 / 15.80 | 22 / 18.94 | 21 / 9.58 | 23 / 10.83 |
| Bounded LS | 15 / 1.14 | 15 / 10.64 | 22 / 19.63 | 21 / 8.11 | 23 / 10.93 |
| Robust free | 15 / 1.08 | 15 / 12.11 | 22 / 19.57 | 21 / 8.04 | 23 / 10.93 |
| Hybrid | 15 / 2.02 | 15 / 11.44 | 22 / 19.45 | 21 / 7.72 | 23 / 11.00 |
| Hybrid with plane fallback | 23 / 2.06 | 19 / 12.95 | 22 / 19.45 | 21 / 7.72 | 23 / 11.00 |

On the same 20 overlap targets, revised plane, free and hybrid scored
10.86, 10.94 and 11.02 cm against 14.66 cm raw. On the original 19 they
scored 19.01, 19.63 and 19.50 against 25.10 cm. Dogleg favoured the hybrid
on the same 16 by 3.43 cm, but it left two targets unresolved. Fallback
added eight in 001 and none on these complete recordings. No bearing EKF
was adopted. The historic geometry gates in f090e69 and bearing filter in
3c7da98 motivated separation and angle checks. The bounded batch already
uses each retained bearing once per solve. A recursive update would need
fresh views after initialization and independent validation.

| Recording under simulation/logs/drone-sitl | s | Navigation m | Frames | Seen / 23 | Pairs | Weak | Widest m / ° |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original 20261225T175025Z-lABzjZ | 35.674 | 193.6 | 182 | 23 | 1463 | 1 | 19.19 / 122.1 |
| Dogleg 20261227T054704Z-gShJWe | 58.134 | 283.3 | 297 | 22 | 6312 | 1 | 18.14 / 120.7 |
| Overlap 20261227T060137Z-L5WvWA | 65.154 | 366.6 | 332 | 23 | 4349 | 0 | 18.81 / 120.2 |

Time spans sampled images. Navigation distance sums reported 3D positions,
including noise. All recorded frames reached replay. This does not measure
loss before recording. The original saved PNGs for positive detections.
Both new flights saved all sampled frames. All landed and disarmed. The
first dogleg arm was refused during accelerometer and GPS initialization.
The retry used normal checks. Overlap added 29.48 s and dogleg 22.46 s.
At the original time limit the revised plane recovered 22/23 at 10.86 cm
on overlap and 21/23 at 10.36 cm on dogleg. These prefixes exclude the
remaining flight and landing. Only the full overlap recovered all targets.

Generated pixels isolate geometry. In a 20 m strip (route000–004, seed 7)
straight, parallel and cross each covered 4/23. Free p95 was 1.45, 0.72
and 0.57 cm in 11, 25 and 25.4 s. At 20 s the fixed and observation-led
revisits both gave 4/23 and 1.59 cm. The latter used only the first 11 s
to aim the last leg. Neither adds coverage here. The generated sweeps use
4.5–5.5 m, 0.6 or 2 m/s, 2–8 m spacing, 0.2–1 s sampling and 1 or 2.5 s
ramps. At 15° only two strip targets had useful geometry. At 30° and 45°
four did. Scripted 048 and 050 gave 6 and 11 known fits, against 15 at the
original down cosine 0.25. Full generated overlap at 4.5 m, 2 m/s, 1 s
sampling and 45° or 75° gave 23/23, revised plane 1.21 cm over 184 s.
Matrix 052–061 flies a synthetic 5 m radius turn with changing yaw.
The original scripted viewpoints are idealized regression poses.
Continuous routes use area bounds and card headings. Only the three RGB
rows used actual Iris and ArduCopter SITL.

### Calibration, uncertainty and failure modes

Full 1280 × 960 RGB, unscaled, no crop, zero distortion, identity
rectification. Camera info and the saved Iris model give fx 369.504172,
fy 439.838964 and principal point (640, 480) in pixels. The mount is
(0, 0, −0.11) m in body FLU. SITL LOCAL_POSITION_NED and ATTITUDE at
matching boot times supply the body reference. Convert to ENU and FLU
and interpolate to the recorded image stamp. Use the fixed simulation
origin and z = 0 ground proxy. The rendered profile assumes a common time
base with 20 ms independent and 10 ms shared uncertainty. The affine
mapping, antenna offset, shutter delay and water datum on hardware remain
unverified. No simulated model pose feeds the RGB estimator.

Shared covariance comes from 128 mock flights, seed 8123, with scales
(0.27, 0.27, 0.14) m and (0.006, 0.006, 0.009) rad. The separate sample
model uses the sample standard deviations of 512 mock draws, seed 3027,
with scales (0.09, 0.09, 0.05) m and (0.003, 0.003, 0.004) rad.
These are assumptions fixed independently of the trials. The archived
scripted generator supplies pixel standard deviations max(0.5, noise)
for the v2 comparison. Thus that control includes a matched pixel-noise
model. Continuous trials use 1 px even in the mixed 4 px case. No other
fault label is supplied to select weights. Cases default to seed 0 for
generated noise. Zero in a recording row means no extra random draw.
Seed 901 is for RGB perturbations. Fields ending in m, s, ms, deg, px
and rad_s use metres, seconds, milliseconds, degrees, pixels and radians
per second. Standard deviations are per component. Faults are applied
before estimation. Unmodified physical references stay with the evaluator.

- Varying sample position differs from translating the survey. In 024,
  revised plane matched 19/23 with four switches. The sample model alone
  matched 18. In 025 a common 0.50 m east error left every method near
  51 cm p95. An east ramp to 0.50 m in 026 left revised plane at 47.39 cm
  (23/23). Its predicted gate midpoint offset was 0.496 m in 025,
  0.004 m for equal boat and drone shifts in 065, and 0.706 m with the
  opposite boat shift and oscillation in 066. This is a point proxy at the
  specified delay, separate from measured near-passage distances below.
- Cases 016–023 and 001 cover constant vertical errors of both signs,
  independent jitter, height drift and an assumed plane change. The
  known-ID free solution survives a common vertical shift. Automatic
  association still uses plane positions. At ±0.5 m only 11/23 free
  solutions survived. Moving the physical reference up or down 20 cm
  in route050–051 also changes the image. At +25 cm in route049 free
  estimated heights of 24.1–25.5 cm (4/23), with 0.70 cm horizontal p95.
  None cleared the conservative significance flag. Leaning the feature
  12 cm east gave 12.39 cm horizontal error against the base (route056,
  4/23). A fixed high point can still be the wrong point for the boat.
- Roll 027 and pitch route009, each +1°, gave free p95 10.12 and 10.05 cm
  (15/23). Independent 0.5° rotations gave 8.82 cm (route010, 15/23).
  Rate noise in 043 changes time uncertainty propagation. This case
  holds the attitude solution fixed. The scripted 40 ms shift and 15 ms jitter
  in 041–042 lost all solutions at the timestamp checks. RGB replay
  buffers poses for interpolation. Free p95 changed from 19.57 cm (22/23)
  to 9.15 cm (22/23) at −20 ms exposure and 73.59 cm (21/23) at +50 ms.
  Opposite pose shifts produced the same effect. This motivates clock
  measurement. Do not tune the offset to the targets. Cases 035–040
  test losses, reordering, stale data, reconnects and origin resets.
  Only pre-reset observations survive the latter two.
- A close pair in 044 retained 23/23 on revised plane. Clutter in 034
  left 18/23, 14 false tracks and 54 capacity refusals. Sample-only
  retained 23/23. Assignment without sample uncertainty merged tracks
  in route007 and route020. The mixed cases 062–064 cost the revised
  plane 2, 1 and 3 unique targets relative to raw. A smaller p95 on
  survivors cannot justify those omissions. Sinusoidal east motion
  (1.3 rad/s, phase zero at survey end) in 045–046 raised free p95
  to 19.08 and 47.95 cm (15/23). The static-point model cannot predict
  future tether motion.
- On the same seven tag observations, visual marks, box and diagonal
  centres gave 22.57, 22.89 and 22.63 cm p95. The separate Gazebo shape
  fixture used five static 0.24 m radius spheres half hidden by a level
  opaque plane, including two red centres 0.70 m apart. On one stationary
  view the visual, box and near-arc mask estimates gave 0.84, 5.48 and
  1.09 cm p95 (5/5). See `pixels.json` and `shape/{view.png,score.json}`.
  There was no trained buoy detector in this test, glare model, moving
  rendered float, wave-driven target physics or independent human study.
- Nominal 95% ellipses included 1976/1982 scored raw positions, 2445/2445
  sample, 2412/2412 revised plane and 1817/1817 free. On overlap revised
  plane's median major radius was 70.45 cm, against median error 8.20 cm.
  The ellipses are conservative on this mix. The rows share inputs and
  cannot establish field coverage. For overlap free, projection took
  8.07 CPU seconds of 8.93 total, frame association p95 was 7.80 ms,
  worker peak 118520 KiB. Timing excludes file I/O after processing,
  detection and transport. The batch encodes one final report. Worker
  peaks include previous methods. These costs apply only to the replay host.

### Held-out results and distance adjustment

With frozen weights on scripted layouts 72 and 93, each with four trials,
raw recovered 92/92 on each, mean run p95 2.16 and 1.76 cm. Revised
plane also recovered 92/92 at 1.83 and 1.51 cm. Free recovered 54/92
and 68/92 at 1.33 and 1.04 cm. The new final layout 117 used seeds
19, 61 and 97 with 8 cm independent GNSS noise, +10 cm common height,
+0.5° yaw and 1 px noise. It was kept out of tuning. Use test000–002 for
individual trials. Plane run p95 ranged from 7.00 to 11.60 cm, raw from
11.38 to 21.49 cm. The differences below average each run's paired p95
minus raw on the same targets. Negative means lower error.

| Layout 117 | Unique / 69 | Mean run p95 cm | Common / 69 | Paired change cm |
| --- | ---: | ---: | ---: | ---: |
| Raw | 19 | 15.57 | 19 | 0 |
| Sample only | 69 | 9.46 | 19 | −7.16 |
| Assignment only | 46 | 12.32 | 17 | −1.98 |
| Revised plane | 69 | 9.46 | 19 | −7.16 |
| LS | 42 | 9.73 | 12 | −6.57 |
| Free | 42 | 9.96 | 12 | −6.69 |
| Hybrid | 42 | 9.66 | 12 | −7.32 |
| Fallback | 69 | 10.11 | 19 | −6.99 |

The optional sheet uses two simulated 4 m centre distances with assumed
2 cm uncertainty. The reversible receipts under `distance/` preserve GPS
and report identity. Raw 001 improved from 1.95 to 1.82 cm (23/23) and
withheld pairs from 2.27 to 2.13 cm (251). Raw 000 withheld pairs
worsened slightly. The common shift remained. Bad correspondence 047 was
refused. In moving 046 the hybrid still had 45.64 cm p95 after adjustment
(15/23). On overlap hybrid, position improved from 11.00 to 8.40 cm
(23/23), all pairs from 11.23 to 9.27 cm (253), and withheld pairs from
11.24 to 9.31 cm (251). Gate clearance did not improve. Keep it off by
default.

### Boat evidence

The simulator used the real GCS import, assisted review, edits, save and
reload, plan, approval, Upload, readback and Start paths. Operator fixtures
supply roles and props separately. The field block remains at approval,
Upload and Start. A 5 m route at 1 m/s passes a mocked 10 s age check at
Upload and expires six seconds later in the GCS regression. No live field
exception was added. The synthetic harness uses a private mounted fixture.
Flights and boat runs have separate clocks. The motion table adds an
**assumed** 60 s review to the oldest age and measured time to final
passage. This gives about 124 s on overlap. The live delay was not measured.

All 15 attempts use the existing 0.5 m/s cards and controller. Seven passed,
two completed and failed physics, one was inconclusive, one failed planning,
one was refused at Upload and three live starts were interrupted with failed
settling. No scored contact or wrong-side event was recorded. Require
0.25 m minimum whole-hull clearance, ordered passages, correct side and
five seconds within 1 m at ≤0.2 m/s. No reversal is a simulator acceptance
criterion pending judges' guidance. The independent evaluator is unchanged.
Pre-run hull heave ranges were 0.000042, 0.155 and 0.504 m for calm, normal
and harsh water. Harsh roll range was 0.205 rad. The red marker's height
range stayed zero. Motion of the boat does not prove buoy motion.

- **Gate and Channel.** Calm overlap raw lacked the green Gate landmark.
  No route was executed. Revised plane, hybrid and adjusted hybrid each
  passed in 39.90, 40.04 and 40.81 s. Clearances were 1.29362, 1.29356
  and 1.29353 m. The nearest centre-to-gate-centre distances from five
  seconds before to four seconds after stern clearance were about 1.2 cm.
  Original RGB fallback Gate passed at 1.294 m. Generated 001 fallback
  Channel passed all three sections in normal water at 4.172 m.
- **Seed 45 Slalom, calm.** The first raw run lost heartbeat evidence
  and failed post-run disarm verification. Keep it inconclusive. On retry
  the stern crossed back 6.67 cm during the exit turn despite forward
  progress. Fallback crossed back 5.38 cm. Both cleared obstacles by
  0.738 m and settled. Both failed. Changing the finish to (−1.25, −58) m
  and regenerating the plan gave two passes in 149.86 and 152.32 s at
  0.73837 and 0.73841 m. This is a repeatable route example, with a
  different approach and finish. It does not fix arbitrary exits.
- The offline screen encloses the collision prism for all attitudes
  (radius 0.767 m). It checks the crossing leg, all later segment ends,
  a 0.75 m early turn allowance and the entire 1 m settling disk. The
  original turn margin was −1.196 m. A 27-way grid varied lateral offset
  by ±0.3 m, heading by ±15° and straight departure from 1.6 to 2.5 m.
  On the original card 22 passed validation and screening offline.
  (−4, −57) also planned. (1.5, −57) failed the finish check. The screen
  also flagged both successful edited runs. Keep it advisory. It assumes
  straight travel through the crossing and cannot bound drift.
- **Seed 93 Gate, harsh.** Manual start moved over 1 m and Upload refused
  a route with 0.216 m buffer shortfall. A live start lost heartbeat,
  reached 0.506 m minimum clearance and failed settling. The live retry
  confirmed Stop at the 200 s wall limit, rejected restart and disarmed.
  Its runner terminated during scoring (143). Replaying the saved interval
  offline with the same evaluator and contact proof gave 118459 samples,
  0.309 m minimum clearance and a final error of 3.75 m. The earlier
  0.137 m minimum did not repeat. A secondary finish at (−12, 7) m also
  required Stop at 175 s, with reversal, 0.602 m clearance and 10.31 m
  finish error. No controller change or relaxed threshold. Still open.

### Verification and provenance

Before and after logs are under `simulation/logs/v3/`. Drone tests went
from 262 to 268 passes. Host simulation went from 97 to 101 passes with
one NVIDIA-only skip each. The combined repeat passed 369 with that same
skip. Docker contact recording passed separately. Boat validation passed
25 checks and the container suite passed 70, with overlap. Simulation
validate and drone-validate passed. Frontend passed 44 tests, render checks
and build before and after. GCS baseline had early stalled or timed-out
attempts, then 200/201 with a Slalom search timeout. After changes it had
200/201 with a serial replug failure, then 201/201 on a complete retry
with one deprecation warning. No GCS or controller implementation changed.
Ruff passed on the new modules. Standalone hybrid replay reproduced the
overlap report byte for byte. Both height states and rotation were checked
in Node. Matplotlib warned about unavailable Axes3D. The static plots use
2D axes and the interactive view uses its own projection.

The GitHub app publishes identical trees with different commit metadata
because direct HTTPS authentication was unavailable. Each update checks
the previous head and disables force. The local run manifests capture the
then-current HEAD, diff and image identities. The local publication.json
maps all original commits to their published equivalents, including the
documentation commit. The code and result commits are listed below.

| Original local | Published |
| --- | --- |
| `878014c2f29e5bf239771fd2cfbf22ca3d3e5bcf` | `35bf8eb9615809cfbaaa8a3ba741f1336432eec9` |
| `bba3683867c4e27437661ae22f429b47c39c5bca` | `3fa2d32cf9ee2b34ceb29054748c4d16faf281e4` |
| `bcf081d894c1b74bb695a6e75f8b7573b53408ce` | `e9af15bfe46714db4e703c578d5987071b720bb9` |
| `9b098a38163d144ebf990b0ab7999d2a240a19be` | `01c5b4148a52b80ece6f67120481d74d66bf237b` |

---

**Implementation and simulation validation · 25 December 2026**
Branch `feature/cv-raycast-v2` · [Original design review at fcd8782](https://github.com/Purdue-NDS-RND/Maritime_2027/tree/fcd878289d0ee8edcb04460f1d125923d4c4f6f3)

## V2 validation

**Keep the evaluator, explicit measurement checks, persistent warnings and
review-only GCS handoff.** Retain the calibrated simulation profile for
experiments. Leave the distance fit optional and off by default. No field
qualification follows from this work. All v1 aerial reports remain blocked
at approval, Upload and Start.

The starting remote head was `a62a2174369c82455c081b2e0e46e95e30b05648`.
The older review differed only in this document. The clean archive reproduced
its 1 px and +20 cm results exactly at the reported precision. The original
import accepted a 100 m ENU disagreement and displayed the latest time despite
20 stale, two predicted and one observed track, oldest 13.2 s. V2 rejects
that disagreement and shows per-track age and the oldest observation.
The integrated comparison is published at `c68e77c6e171bfa464ada907d3fe28a5ee1edf57`
and the final implementation at `dca3686ffbe54b0341ffce08a111ef0037602845`.
GitHub publication preserved each tested file tree. The corresponding local
IDs in the evidence are `bd7114149bc94fd6f603b728273453e74a1441b7` and
`8c0f0f7fcd794d2ca0e85e33f3ab417007e3388a`.
The later changes guard recording, expose the same score on the standard Iris
command, restore originals on labeled-map reload and improve tests and outcome
reporting. The numerical core was unchanged. Individual motion directories
record their exact working revision, file hashes, image IDs and local diff.

[Reproduction commands](simulation/docs/USING_THE_SIM.md#paired-survey-validation)
· [68 paired surveys and 612 card decisions](docs/survey-paired.csv)
· [Execution and independent physics results](docs/survey-motion.csv)
· [Scenario generator](simulation/scripts/survey_matrix.py)
· [SITL run list](simulation/scripts/survey_series.txt)

### What changed in the finished map

Each cell gives **unique confirmed targets out of 23 and horizontal p95 in
metres on those targets**. Compare coverage first. A small error on two
survivors says little about an entire course.

| Case | Archived baseline | Revised raw | Adjusted |
|---|---:|---:|---:|
| 000 fixed, 1 px | 23 · 0.0124 | 23 · 0.0156 | 23 · 0.0153 |
| 001 fixed, +0.20 m | 10 · 0.1947 | 23 · 0.0195 | 23 · 0.0182 |
| 004 layout 45, 1 px | 23 · 0.0131 | 23 · 0.0217 | 23 · 0.0230 |
| 005 layout 45, +0.20 m | 2 · 0.0081 | 23 · 0.0256 | 23 · 0.0265 |
| 009 held-out 72, +0.20 m | 11 · 0.1829 | 23 · 0.0242 | 23 · 0.0229 |
| 013 held-out 93, +0.20 m | 5 · 0.2940 | 23 · 0.0189 | 23 · 0.0204 |
| 025 fixed, +0.50 m east | 23 · 0.5113 | 23 · 0.5121 | 23 · 0.5129 |
| 045 bounded motion, 0.25 m | 11 · 0.1902 | 14 · 0.2042 | 14 · 0.2042* |
| Rendered Iris | 2 · 0.1273 | 19 · 0.2510 | 19 · 0.2488 |

\* No fit applied. See `adjusted_fit` for each refusal. Scoring uses all
physical IDs, even never-detected ones. Missing means no surviving assignment.
Unique excludes mixed, split, clutter-contaminated and unconfirmed identities.
Switches include retired assignments. The CSV separates projections from
tracks and reports counts, signed EN bias, median, p95, maximum and denominators
for detections, final points and pair errors. Opportunities include withheld
detections before drops. Ellipse hits use only unique tracks. Adjusted hits
retain the original covariance around the new mean. No posterior is qualified.

![Projected coverage and unique final IDs versus height bias](docs/survey-height.svg)

In 001 all three projected 195/195 detections with p95 0.326 m. The old
tracker reached 32 tracks, refused 102 observations, split nine targets,
missed four and switched IDs 13 times. Raw retained 23 with zero of these
errors. Across four layouts and two noise seeds the +20 cm count rose from
56/184 to 184/184. Clean recovery was 183/184 versus 184/184, with worse
clean p95 in several runs. The broader prior allows shared pose errors to
affect fusion even when the synthetic pose was exact. It also expands the
median 95% semi-major axis in 000 from 0.013 to 0.672 m (23/23 each).
In 001 hits changed from 5/10 to 23/23. In 025 they rose from 0/23 to 23/23
despite the unchanged shift. This is no evidence of field calibration.

The simulation-only prior estimates standard deviations from 128 separate
mock calibration flights (seed 8123, assumed ENU scales 0.27/0.27/0.14 m
and small-angle scales 0.006/0.006/0.009 rad). It is fixed across tests.
No injected bias is supplied as a correction. The archived core retains
the original zero pose model. Both use identical measurement streams and
the original camera model. V2 adds the shared covariance, tentative expiry
and review settings documented in the [drone guide](drone/README.md#survey-integrity-and-optional-distance-fit).
Independent 0.12 m per-sample horizontal jitter still destroyed the map
(0/23 to 1/23). A shared prior cannot explain independent jitter. A 6 px
reference bias still lost four unique targets. At 0.60 m bounded motion only
10/23 survived. Keep these cases away from autonomous execution.

### Measurement boundaries and matrix

The historical Iris script jumps between target-relative viewpoints. Its
live counterpart reads Gazebo camera headers and scene poses. Both project
known marker centres into generated pixels. The existing simulator map
export also contains ideal coordinates. The new rendered flight instead
uses full RGB, decoded ArUco corners and same-boot-time ArduCopter
`ATTITUDE` and `LOCAL_POSITION_NED` converted to FLU/ENU. Projection uses
the diagonal intersection of a flat printed target on the simulated plane.
No scene poses or target coordinates enter this measurement path. Tags
and the synthetic survey clock are simulator proxies.

Camera info and recorded shapes agreed with the unchanged Iris SDF at
1280×960, rectified full frame, no crop or resize, zero distortion,
fx/fy 369.504172/439.838964 and principal point (640,480). The optical
centre is 0.11 m below the body. Stationary local −z was about 0.19 m
with relative altitude near zero. We used the SITL local datum and assumed
the boot and simulator clocks aligned, with 20 ms independent and 10 ms
shared timing uncertainty in the revised profile. Neither the physical
camera delivery nor the real water datum is verified.

The two-strip flight landed and disarmed. It sampled 182 frames in 35.674 s
from the 15 Hz stream, about 5 Hz by design. All 182 reached replay,
202 tag observations covered 23/23 IDs and ID 14 appeared only once.
Exact transport loss is unknown. Rendered capacity refusals fell from
117 to zero, but raw still had 14 ambiguous detections, three split IDs,
one missing and 20 switches. On the **same seven tags in two images**,
manual, box and diagonal projected p95 were 0.226, 0.229 and 0.226 m
(7/7 each). Across 202/202 box and diagonal results were 0.2255 and
0.2258 m. No useful advantage was demonstrated. Box pixels were diagnostic
only. No trained weights, floating water-centre annotations or realistic
glare trial were available. Ground squares cannot validate those cases.

Generated cases use 69 frames at 0.2 s intervals ending at 13.8 s, all
buoys sharing one detection class, default seed 0, 1 px independent noise
and a 5 m body altitude. Values are stress assumptions. Each row's
`faults`, layout and seed specify deviations. The generator changes
measurements before replay, leaving nominal scoring geometry untouched.

| Cases | Boundary and duration |
|---|---|
| 000–015 | Fixed, 45, 72 and 93, each at seeds 0 and 37 with zero and +0.20 m vertical pose bias for the whole survey |
| 016–023 | Remaining ±0.10/0.20/0.50 m pose offsets, separate +0.20 m assumed water level, 0.05 m jitter and a 0.30 m linear rise |
| 024–031 | Per-state GPS noise, fixed and ramped east offsets, 1° roll or yaw, zero or 4 px noise and +6 px vertical reference bias |
| 032–040 | 25% misses, ID 2 hidden, one clutter point every third frame, frames 10–17 lost, states 10–15 lost, state 10 reordered, stale from 48, reconnect or origin change from 40 (zero-based) |
| 041–047 | 40 ms frame offset, 15 ms jitter, 0.2 rad/s rate noise, close pair, east motion bounded by 0.25 or 0.60 m at 1.3 rad/s, wrong gate match |
| 048–051 | 30° and 45° limits, with and without +0.20 m bias |
| 052–061 | Continuous 5 m radius turn at 0.6 and 2 m/s with pose sampled at −50, −20, 0, +20 and +50 ms |
| 062–064 | Seeds 13/37/81 with height, 4 px, misses, burst loss, motion, east drift, yaw and clutter together |
| 065–066 | +0.50 m drone east bias with matching boat offset or −0.20 m boat offset and bounded motion, 60 s delay in the offline clearance check |

The normal cosine limit 0.25, 45° and 30° kept 195, 164 and 124 of 195
projections. At +20 cm raw p95 was 0.0195, 0.0185 and 0.0186 m, all
23/23 unique. Keep the default given the observation loss. For the five
time shifts above, raw p95 was 76/32/24/32/76 mm at 0.6 m/s (2/23 each)
and 278/132/49/87/231 mm at 2 m/s (4/23 each). These circles cover
different arcs. Favor slower turns pending exposure verification. In
041–042 the 200 ms brackets exceed the 125 ms limit, yielding zero unique
targets. No clock or reset guards were relaxed.

### Distance fit and route decisions

![Raw and adjusted errors at the two rendered Gate markers](docs/survey-positions.svg)

The simulated sheet supplies only two rounded gate widths per layout with
0.02 m one-sigma tolerance. Explicit correspondences and shared factors
enter one ENU solve. Relative widths cannot correct GPS translation, rotation
or reflection. Case 047 was refused. An exact equal-weight 4.4 to 4.0 m test
moved each end 0.20 m. Independent references, unequal weights, uncertain
anchor-to-centre spacing and contradictions have separate regression tests.

Of 68 attempts, 47 fits applied. At six decimal places absolute p95 improved
in 24, worsened in 22 and tied in one. Withheld pair p95 improved in 28,
worsened in 18 and tied in one. In 001 withheld p95 moved from 0.1906 m
(45/253 baseline) to 0.0227 and 0.0213 m (251/251 each). For 004 the
same comparison worsened from 0.0145 to 0.0253 to 0.0260 m (251/251
each). On rendered data it went from 0.0923 m (1/253) to 0.3168 and
0.2774 m (169/251 each). Withheld pairs exclude the proposed matched
widths but can share endpoints. Independent truth remains essential.

The separate simulated operator uses tag correspondences (mock decoded
IDs for generated pixels), six manual prop observations with 0.05 m noise
at seed 992, and [reviewed cards](simulation/scripts/survey_cards.json).
Uncertain IDs receive no course role. Surveyed maps pass through GCS
import, edit, save, reload and planning. Only the ideal control imports
exact scene positions. Each map attempted Gate, Slalom and Channel.
Baseline generated 87/204 routes and refused 117. Raw and adjusted each
generated 150/204 and refused 54. These are planning outcomes. Field
approval is blocked for every survey. Missing roles prevented baseline
001 and rendered missions from starting.

CSV centreline distances use the nearest point on each planned leg,
commanded travel time, boat GPS offset and simulated buoy displacement.
They exclude hull dynamics. The revised Slalom margin fell from 1.219 m
in 000 to 0.866 m with drone-only bias (025), returned to 1.219 m with
shared bias (065) and fell to 0.683 m with opposing offsets and movement
(066). Median per-replay core CPU was 5.89 versus 2.83 s, median frame
p95 wall time 191 versus 88 ms, and median worker peak RSS 101912 versus
105036 KiB across 68 runs each. These include different track loads and
host contention. They exclude capture, planning and fitting. No Jetson
throughput inference is warranted.

### Gazebo and ArduPilot SITL

The [motion table](docs/survey-motion.csv) enumerates **only** the attempted
executions, including repeats and refusals. Pair its case number and variant
with the survey table. Of 33 attempts, 19 passed, eight failed, three
were inconclusive and three were refused at Upload. These counts include
ideal controls and retries. None of the 27 scored intervals recorded a
contact or wrong-side violation. A blank physics result means unavailable. Each
surveyed trial used the same GCS planner and boat stack with the selected
core's final map. Baseline denotes the archived perception core. The old
GCS importer was checked separately. The private ASGI fixture permits only
its exact mounted synthetic map. Planner validation, fresh vehicle checks,
approval, Upload, readback and Start still run. No weights or extra hardware
were used. The manual boat interface is unchanged.

Primary comparisons keep the same card, initial placement, water preset,
0.5 m/s command, 1.5 m planning buffer, controller, 10 Hz stream request
and 900 s timeout. The first five ideal controls used 300 s before allowing
more host time. Identical replay noise does not imply bit-identical SITL
timing. The existing evaluator checks every recorded physics step, projects
the full collision prism, requires ≥0.25 m clearance, correct order and side,
no exit reversal or contacts, and 5 s within 1 m at ≤0.2 m/s. Each successful
run has a separate disarmed contact check outside its mission window.

Entries give independent result, minimum clearance in metres and duration
in seconds. A dash means the configuration was outside the execution subset.

| Trial | Baseline | Raw | Adjusted |
|---|---|---|---|
| Fixed Gate 000 calm | Pass 1.294 · 41.68 | Pass 1.294 · 41.42 | Pass 1.294 · 41.86 |
| Fixed Gate rendered calm | Plan refused | Pass 1.294 · 41.48 | Pass 1.294 · 41.70 |
| Seed 45 Slalom 004 calm | Fail 0.738 · 145.39 | Fail 0.738 · 146.55 | Fail 0.738 · 146.45 |
| Seed 72 Channel 010 calm | Pass 3.156 · 77.22 | Pass 3.156 · 77.16 | Pass 3.163 · 76.46 |
| Seed 93 Channel 014 calm | — | — | Pass 2.748 · 70.98 |
| Seed 72 Gate 009 normal | — | Pass 1.105 · 43.27 | — |
| Fixed Channel 001 normal | Plan refused | Retry pass 4.175 · 71.33 | Pass 4.178 · 68.72 |
| Seed 93 Gate 013 harsh | — | — | Upload refused, live retry failed 0.137 · 223.86 |
| Seed 72 Slalom 010 calm | — | Upload refused, live pass 0.797 · 174.02 | — |
| Seed 93 Slalom 014 calm | — | Upload refused, live pass 0.723 · 169.49 | — |

Ideal controls gave fixed Gate/Slalom/Channel passes at 1.294/0.839/3.844 m
and seed 45 Gate/Channel passes at 0.796/0.796 m. Seed 45 ideal Slalom
failed at 0.744 m despite settling. In all three surveyed repeats the
vehicle also reported completion and the same exit failed. Projecting the
saved prism on the final gate normal explains why. In raw 004 the stern
cleared at 171.441 s, recrossed at 171.613 s and cleared again at 172.539 s.
The centre advanced from 0.621 to 0.637 m beyond the plane while the yaw
change swept the stern 0.067 m back through it (baseline 0.054, adjusted
0.067, ideal retry 0.053 m). Map fitting cannot fix this turn. Review the
departure geometry before any controller change. Keep the independent veto.

The calm, normal and harsh harbor presets use amplitudes 0, 0.08 and
0.25 m. Over the same disarmed 20–40 s window the observed boat heave
ranges were 0.000042, 0.155 and 0.504 m. Harsh roll range was 0.205 rad.
The first red gate marker's vertical range was zero throughout. Buoys in
these scenes are static. Bounded movement was injected only in replay.

**Failures and retries.** Seed 93 harsh Gate moved over 1 m from the manual
start. Upload caught a 0.228 m first-leg shortfall. Replanning with the live
position enabled execution. After an initial heartbeat failure the live
retry cleared the gate at 85.408 s, reached the waypoint and drifted in
HOLD. The hull crossed back outside the gate opening. Clearance dropped
to 0.137 m around 171.533 s, below the 0.25 m requirement even without
recorded contact. After over 120 simulated
seconds without settling, the latest reported position was 11.38 m from
the finish. Operator Stop through the isolated GCS confirmed HOLD. This
was an interrupted failure, not a timeout or autonomous completion.
The two held-out Slalom cards also lost 0.109 m (72) and 0.026 m (93)
of required first-leg clearance from the actual start. Both refused Upload.
Regenerating and approving from live positions passed both trials without
changing the controller, buffer or passage rules.

Overlapping stacks produced stale heartbeats in the first fixed Slalom
and seed 45 Gate controls (inconclusive), seed 45 Slalom control, fixed
001 raw Channel and first live harsh Gate (failed). The table uses the
repeats. A launcher edit during the series ended the batch shell early.
The interrupted 72 baseline Channel is inconclusive. Both unfinished
Channel comparisons ran again with two workers. The complete 93 recording
was independently rescored using its original session times and contact
proof. The motion CSV keeps the interrupted attempts. Use fewer workers
on busy hosts. No route thresholds were reduced.

### Regression checks and evidence

Before editing, 442 combined drone/GCS tests passed. A UDP-to-serial
reader replacement test failed once and passed with its class on retry.
Boat tests (70), frontend (44 and production build), validation targets
and 95 host simulation tests passed. The NVIDIA-only check skipped.
The isolated contact test passed in the simulator image after host
Gazebo binding issues.

Final checks passed for 262 drone, 201 GCS, 70 boat, 44 frontend and
97 host simulation tests plus the isolated real-physics recorder. NVIDIA
remained skipped. Frontend build, Compose config and the boat, simulator
and Iris validation targets passed. An intermediate test run missed the
new persistent warning in seven assertions. They now check both the
immediate cause and survey warning. One recorder repeat ended with a
truncated JSON line and passed on a fresh isolated run. The adjustment
CLI reproduced case 001's stored bundle.

Local evidence is under `simulation/logs/v2/` (review.log, caminfo,
flight.log, pixels.json, replays, per-layout files, motion and test logs)
and `simulation/logs/drone-sitl/20261225T175025Z-lABzjZ/`. Raw evidence is
ignored. The linked CSV summaries and plots travel with the branch.
Replaying the same recording is paired. A new flight will vary. A physical
gate, measured exposure timing and water-centre labels, independent
GNSS and hull checks, tether dynamics and sustained onboard performance
remain open.

### Historical review

The remaining design review describes the starting system and proposed work.
Use the results above and application guides for implemented behavior.

## Decision

**Revise the pipeline. Keep the ray–plane intersection and the vehicle architecture.** The most consequential failure in these tests is a plausible map that no longer represents the course. With 20 cm of unreported height bias, the scripted survey still scored 23/23 visible targets and 195/195 projected observations. Only **10 of 23** targets had one uncontaminated, confirmed track at the end. With a uniform 50 cm east error, all 23 identities survived and every final nominal 95% ellipse missed its target. Both faults were deliberately injected. Neither is an estimate of actual GNSS or flight performance.

When field testing becomes available, the first integrated competition deliverable should be **one independently measured gate, surveyed by the actual camera, reviewed in the GCS and traversed with verified whole-hull clearance**. Start with manual pixels. Run the detector on the same frames afterwards. This separates sensor and navigation problems from learning problems using the current equipment.

| Priority | Decision now | Evidence that would change it |
| --- | --- | --- |
| P0 | Keep every v1 aerial report review-only for field use. Add a backend decision at approval, Upload and Start. | A versioned qualification record tied to the exact map, vehicle, conditions and route passes the tests below. |
| P0 | Measure exposure time, camera pose relative to water and boat-relative GNSS error together. | Held-out measurements show which term consumes the clearance allowance. |
| P0 | Score final identity, age at passage and full-hull passage alongside pixel error. | Keep both scores even after a successful hardware trial. |
| P1 | Use near-vertical views, multiple passes and a validated buoy reference. Retain ordinary GNSS, the fixed IMX519 and Orin Nano initially. | If rotation or height residuals still exceed budget, document the shortfall for a later hardware decision. |
| P1 | Preserve independent boat missions and explicit operator review. | If delayed boat-relative error exceeds the available gap, withhold camera-free approval and review the remaining options. |
| Defer | No full SLAM system, dense water mesh, new tracking framework, RTK dependency or automatic replanning for this milestone. | Reopen only against a measured failure that a simpler change cannot resolve. |

[Software priorities](#four-month-software-priorities) · [Evidence](#what-the-replay-actually-measures) · [Competition](#competition-constraints) · [Design](#proposed-data-flow) · [Error budget](#work-backwards-from-the-hull) · [Hardware](#hardware-decisions) · [Release plan](#release-plan) · [Reproduction](#reproduce-the-review)

## Four-month software priorities

**Start with the final map.** Keep the existing ray–plane projection, tracker, camera calibration file and vehicle interfaces. Improve the raw survey first, then fit the organizers' relative distances in a separate map. The P0/P1 table above describes team-wide readiness. The order below ranks the work by expected impact and effort for the sensing team. The dates are estimates. Begin with portable replay and existing recordings while competition testing is unavailable.

| Order and timing | Smallest useful change | Link to the readiness priorities | How to tell it helped |
| --- | --- | --- | --- |
| 1 · Week 1 | **Score the final map.** Adapt the [reproduction script](#reproduce-the-review) into a repeatable comparison. Count missing, split, merged, false and uniquely confirmed objects. Report position error and error in distances between matched pairs. | P0 · Final identity and passage evidence | Reproduce the 1 px baseline and the +20 cm height case. The latter must show 195 projections but only 10 unique confirmed targets. Keep the denominator visible when reporting errors. |
| 2 · Weeks 2–4 | **Improve raw positions.** Check the height reference, compare manual water-centre pixels with box centres on identical images and replay 30° and 45° viewing limits. Estimate shared height and pose errors from independent measurements. | P0 · Pose relative to water. P1 · View direction and target reference. | Compare errors, detection losses, coverage and unique IDs on held-out data. Keep the current camera file if the delivered model, crop and resolution match. |
| 3 · Weeks 5–6 | **Prevent duplicate and missing buoys.** Retain unresolved conflicts across frames, surface capacity refusals and review suspect tracks against source images. | P0 · Final identity | An empty frame cannot clear a conflict. Capacity exhaustion marks the survey incomplete. A close pair remains distinct in the repeated-color test. |
| 4 · Weeks 7–9 | **Fit a second map.** Use confirmed matches and the organizers' distances to adjust relative positions. Keep the raw map and record every adjustment. | New team proposal · Extends the discussion of shared GPS error | Compare both maps on independent targets. Report distance errors, absolute position errors and changes in identity separately. Test a uniform GPS shift and a wrong match. |
| 5 · In parallel with GCS | **Protect the handoff.** Check local and GPS coordinates, show the last observation time and unresolved status per object, and retain the original survey across edits and reloads. | P0 · Review and execution eligibility. P1 · Operator review and independent boat operation. | A 100 m coordinate disagreement is flagged. The oldest observation remains visible. Saving or editing cannot turn an unqualified survey into an eligible route. |

Reserve the remaining six to eight weeks for integration, regression tests and available field work. Use the [release plan](#release-plan) for team-wide acceptance when facilities are available. The software milestones can be completed offline. Physical accuracy and passage still require independent measurements.

### How to compare the two maps

* **Raw survey.** Preserve the observations, camera poses, pixel choices, uncertainty and track IDs. Keep the original GPS coordinates and convert to metres in the fixed survey frame for fitting. Capture ray origins and directions for later comparison if practical. Separate evaluation truth from all processing inputs.
* **Adjusted survey.** Start with a small group of unambiguous objects. Confirm which physical points the supplied distances refer to, the tolerance and the permitted movement of each buoy. If the distances describe anchors, account for tether motion before applying them to floating centres. Use only reliable pairs. Give more influence to measurements with smaller justified uncertainty. Keep the fit close to the raw positions, preserving shared GPS uncertainty. Record the distance source, matched IDs, residuals, point movements and unresolved conflicts. Retain the raw positions if the constraints disagree or the correspondence is ambiguous.
* **Check what the distances can determine.** Moving every point 50 cm east leaves every pairwise distance unchanged. Rotation and reflection also preserve distances. Use independently known landmarks or a verified position and direction to constrain absolute placement. With only relative distances, preserve the raw map's placement as an estimate and disclose its uncertainty. A sparse set of distances may leave some positions underdetermined.
* **Evaluate independently.** A better fit to the distances used for adjustment is expected. Test against withheld distances and independently measured positions when available. Check whether the adjusted map improves the boat-relative clearance estimate at expected passage time. Keep tentative matches visible for review. Do not use the fit to invent missed objects.

### Keep the scope small

* **Timing.** Slower flight reduces the distance travelled during a timestamp error. Rotation can still move a ray substantially. Retain the existing clock and pose checks. Exclude fast turns initially. Replay a continuous trajectory at the planned speed with ±20 and ±50 ms pose shifts. If sensitivity stays within the agreed allowance, defer per-row timing changes. A sensitivity test alone cannot establish actual exposure time.
* **Hardware and calibration.** Use the current camera, GNSS and computer. Verify the delivered image model against the selected file. Treat the hardware comparisons below as options for a measured shortfall, outside this schedule.
* **Triangulation.** Defer a new multi-view estimator. If height errors still split tracks, compare the existing method with the closest points on rays from different views of the same physical feature. Score the raw estimates before fitting course distances. Shared GPS translation remains unresolved in either method.
* **Testing.** Use scripted cases for regression and recordings for measurement checks. Keep the original survey review-only until field eligibility is established. A manually supplied boat route remains independently testable.

## What the replay actually measures

I inspected the feature tip, including its December GCS import and boat Start changes, and ran the portable code from that revision in an isolated Python 3.12.3 environment. **246 drone tests and three GCS track-import tests passed.** The GCS tests used FastAPI's local test client. No vehicle commands were sent. I did not run a new live Gazebo, ROS, Jetson, radio or on-water trial. Hardware observations and the December 24 SITL runs below are team records. The perturbations, conversions and import probes are new review results. The raw flight accuracy distribution remains unknown.

### Two ways to get a convincing wrong answer

[The Iris generator and scorer](drone/perception_synthetic/iris_course.py) place viewpoints near known markers, generate pixels from truth, then compare projected observations with known IDs. The scripted case has 69 frames, 23 ground targets and 195 detections. The Gazebo path also generates pixels using camera headers and model poses. Neither measures the probability of detecting a fender in glare. [The pipeline](drone/maritime_perception/pipeline.py) writes every successfully projected observation to the ledger, including ones subsequently refused by the tracker. The scorer reads that ledger.

I held the original pixels and truth fixed, perturbed the **input states only**, and replayed them through the existing processor. These are single-seed sensitivity tests, with deliberately incomplete uncertainty in the fault cases. Baseline pose, mount, clock and water variances in Iris are zero. The default 1 px Gaussian noise remains in each fault case.

| Case | Projected p95 (m) | Final tracks | Capacity rejections | Targets with a track | Unique confirmed targets | Final p95 on unique subset (m) | Inside 95% ellipse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 px baseline | 0.030 | 23 | 0 | 23 | 23 | 0.012 | 23/23 |
| 4 px, matching pixel variance | 0.118 | 23 | 0 | 23 | 23 | 0.049 | 23/23 |
| +0.50 m east | 0.520 | 23 | 0 | 23 | 23 | 0.511 | 0/23 |
| +0.20 m up | 0.326 | 32 | 102 | 19 | 10 | 0.195 | 5/10 |
| +1° about ENU east | 0.156 | 32 | 9 | 20 | 10 | 0.095 | 0/10 |
| +1° about ENU up | 0.138 | 32 | 85 | 19 | 10 | 0.083 | 5/10 |
| +0.20 m up, shared σ = 0.20 m | 0.326 | 23 | 0 | 23 | 23 | 0.015 | 23/23 |
| +0.50 m east, shared σ = 0.50 m | 0.520 | 23 | 0 | 23 | 23 | 0.511 | 23/23 |

Every row produced all 195 observations. “Targets with a track” counts truth IDs in initiation or match decisions. “Unique confirmed” requires one track for that ID, only that ID in the track, and final association status confirmed. It ignores age so that identity and freshness can be examined separately. No mixed-ID tracks occurred here. Final p95 is the 95th percentile of horizontal track-centre error. It excludes lost, split and unconfirmed IDs, so always read it with the denominator. The ellipse column tests squared ENU Mahalanobis distance ≤ 5.991465. A single correlated survey cannot validate a 95% coverage claim.

* **Translation can be invisible to association.** The median reported 95% semi-major axis rose from 0.013 m to 1.224 m when the shared east uncertainty was declared. The 0.511 m final p95 was unchanged. A pass from another direction cannot identify a common translation without an independent anchor.
* **Height changes the apparent scale about each camera centre.** Different views of a buoy disagree. In the unmodelled case nine represented targets split across tracks, four never entered a track, and the configured 32 slots filled. With an appropriate common height factor, this geometry allowed the correlated update to use opposing sensitivities. The synthetic σ was chosen with knowledge of the fault. Do not copy it into flight settings.
* **Restricting angle helps, with a coverage cost.** Replaying the unmodelled +0.20 m case with a 45° off-nadir limit kept 164 rays, reduced projected p95 to 0.185 m and left 9 unique confirmed targets. At 30° it kept 124 rays, p95 was 0.111 m and 14 targets were unique and confirmed. Both still filled 32 slots. At 30° the unbiased run retained 23 unique confirmed targets. These viewpoints were scripted over known objects. A blind search must demonstrate swath coverage before adopting the limit.

### The handoff can hide the problem

On the 1 px baseline, the final report had **20 stale, two predicted and one observed** track under the fixture's 1.5 s stale rule. The oldest observation was 13.2 s old. [The GCS importer](gcs/app/track_reports.py) retained the report and mapped all 23 as unknown points, dating the map by the newest observation. Changing only the first track's ENU east value by 100 m still yielded 23 points on direct import. The importer uses the unchanged WGS84 value. This was an offline consistency probe on a synthetic report. The synthetic execution block remained in place.

[The producer](drone/maritime_perception/reporting.py) already checks covariance decomposition, ellipse, coordinates and age beyond JSON structure. The importer checks schema, finite serialization, provenance and chronology, with map validation, but lacks equivalent semantic checks. [The v1 schema](drone/maritime_perception/schemas/track_report_v1.schema.json) fixes `coverage_validated` to false and admits only `synthetic_only` or `unvalidated` quality. [Vehicle approval](gcs/app/main.py) explicitly blocks synthetic reports. A non-synthetic report receives no equivalent test of demonstrated physical accuracy merely by passing that check. Other route, review and vehicle checks still apply.

**Recommendation.** Retain full review access, including to stale or rejected evidence. Require a separate, explicit field decision. Requiring every item to be freshly observed in the final video frame would make a sequential survey unusable. Separate the live tracker timeout from the validity of a completed survey at each expected passage.

## Competition constraints

The [Trine participant schedule](https://www.trine.edu/innovation-one/aimm/participant-information.aspx) lists the report on **April 2, 2027** and the course on **April 17** at Pokagon State Park. The [posted rules](https://www.trine.edu/innovation-one/aimm/rules.aspx) and linked [course details](https://www.trine.edu/innovation-one/aimm/documents/AIMM-ICC%20Competition%20Course%20Details%2012-13%202025.pdf), [scoresheet](https://www.trine.edu/innovation-one/aimm/documents/Challenge%20Competition%20Scoresheet_4-3-2025.pdf) and [inspection sheet](https://www.trine.edu/innovation-one/aimm/support-information/Competition%20Vehicle%20Competition%20Safety%20Inspection.pdf) were checked for this review. The linked older material is planning evidence. Verify the final bulletin before freezing scoring assumptions.

| Constraint or uncertainty | Engineering response |
| --- | --- |
| The rules assign Slalom (#1) and Evade (#3) to the primary LPV. The linked course calls Gate #1 and Dodge #2. The older sheet makes #1 a scoring prerequisite with a 20-minute provision in an hour. | Validate both Gate and Slalom first. Ask which crossing starts scoring and the clock, and what constitutes passing Evade. Do not make the first gate wait for a perfect full-course map if an independently approved route is allowed. |
| Initial coupling, tethered calibration, prohibited dock/DNR launches, restricted landing locations and course-wide relay coverage. | Rehearse the permitted deployment and recovery including motion of the launch platform. Measure power-on to approved map and time to first whole-hull crossing. Include recovery, review and retries. Verify survey area, altitude, resurvey and landing permission with organizers. |
| Emergency remote piloting and inspection of onboard and remote kill functions. Human intervention may affect points. | Keep an independent tested takeover path. Record interventions. Clarify operator labeling, map edits and preplanned routes. A software Stop, LOITER or browser link cannot substitute for inspection. |
| $5,000 direct expense limit, $5,000 in-kind/university fair market value limit, $10,000 combined. Post-inspection changes require notification and safety assessment. | Inventory supplied equipment, valuation, remaining budget, power, payload and mounting costs before ordering. Check treatment of loans. Freeze the payload before final acceptance. |
| Course illustration, fenders and estimated dimensions are insufficient ground truth. | Obtain actual diameter, freeboard, attachment, motion, gate spacing, allowed pass sides and detector rules. Treat Channel navigation and judged Evade performance as separate outcomes. |

Clear the entire starting gate first, complete the ordered slalom including the stern, then validate Channel. Keep color and course role review in the GCS. A buoy location alone cannot establish which object to contact, where a deployable sensor will settle, or how to recover the case. See [mission breakdown](docs/competition_sensing.md). No bonus is assumed for a GNSS-based run.

## Proposed data flow

The [working design](docs/design.md) has the right ownership boundaries. Keep the drone responsible for measurements, the GCS for roles and mission approval, and the boat for execution. Keep simulator truth in evaluation. The [drone guide](drone/README.md) and source supersede the root README's older scaffold description. Use [existing task IDs](drone/TASKS.md) for implementation. This document proposes changes without marking those tasks complete.

```text
Camera + optical timing evidence      MAVROS + origin, sync and reset evidence
             |                                          |
             v                                          v
 immutable image records                 verified, segmented navigation samples
             |                                          |
             +----> normalized frame + bracketed exposure pose <----+
                                   |
                     pixel reference + covariance
                                   |
                   ENU ray / water intersection
                                   |
                 observation ledger + association decisions
                                   |
                  completed survey + coverage and exclusions
                                   |
               GCS review + route-specific eligibility check
                                   |
               approved route -> readback -> explicit Start
                                   |
                independent whole-hull and task evaluation
```

These are logical steps within the existing apps. Implement the first complete path offline, reading the same records that the live adapters will eventually produce. No new service, mandatory radio stream or onboard mapping dependency is needed.

### 1. Make each frame accountable

[Capture](drone/maritime_perception/adapters/image_grabber.py) creates a session ID and local sequence, saves image hashes and preserves requested controls. [The ROS callback](drone/maritime_perception/adapters/camera_ros.py) stamps host arrival, publishes image, CameraInfo and metadata, then optionally encodes and saves in the same tick. [The observed profile](drone/maritime_perception/config/mavros_imx519_topics.json) identifies an Orin Nano Super reference kit, L4T 36.4.7, Humble, Python 3.10.12 and a Micro M10 label. Verify the actual competition assembly and firmware.

The first recorded bag had 47/62 image companions. In the [follow-up](drone/README.md#follow-up-jetson-bench-evidence-2026-11-11), 119 local saves and metadata entries produced just 91 bag images. That is **28/119 or 23.5% absent** relative to local saves. The loss point remains unknown. The 91 host stamps had 47–53 ms odometry brackets. None was a verified exposure time.

1. Count frames at sensor sequence where available, application pull, ROS publish, paired subscriber, local durable write, bag export, detector and projection. Record sequence gaps, queue high-water marks, bytes, timing and reasons. Application IDs start after a successful pull and cannot expose upstream losses alone.
2. Test the same lit moving target with preview off under local-only, bag-only, both and both-plus-inference loads. Log CPU, memory, storage stalls, temperature, GPU and throttling. Vary one of rate, QoS, queue depth or encoding at a time. Compare identical frame keys and decoded image domains. [ROS bag recording guidance](https://github.com/ros2/rosbag2/tree/humble) and [a Humble frame-loss discussion](https://github.com/ros2/rosbag2/issues/1845) motivate instrumentation, without diagnosing this rig.
3. Make the local image manifest and time-aligned raw navigation the primary replay pair after verifying completeness. Keep the bag as independent evidence. Reconcile by session, immutable ID, timestamps and digest. Reject ambiguous joins. Never silently backfill a gap or join by nearest arrival. Mark whether a hash covers encoded bytes or decoded pixels.
4. If profiling shows blocking writes, move encoding and storage to a bounded worker. Reserve capacity for navigation. Drop preview first. On overrun, declare the affected coverage interval and request another pass. On disk exhaustion, incomplete flush or missing calibration, mark the survey incomplete. A fresh display may drop frames, an evidence archive must account for them.

For scale, a 1280×720 BGR8 payload is 2.765 MB. At 5 Hz this is 13.8 MB/s or 8.29 GB per ten minutes before copies, ROS overhead or other streams. 3840×2160 BGR at 17 Hz would be 423 MB/s of pixel traffic if fully materialized. These are arithmetic bounds for those representations. Measure actual CSI, memory and disk paths separately. Use [NVIDIA's Orin power and performance guidance](https://docs.nvidia.com/jetson/archives/r36.4/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonOrinNanoSeriesJetsonOrinNxSeriesAndJetsonAgxOrinSeries.html) and run at the flight power mode until thermally stable.

### 2. Turn a clock estimate into an exposure contract

[Camera timing](drone/maritime_perception/camera_timing.py) and [clock mapping](drone/maritime_perception/timing.py) deliberately restrict the **−68.261182 ms** correction to recorded replay under matching conditions. The [LED experiment](drone/README.md#imx519-led-timing-for-recorded-replay) requested 5 Hz, 1 ms shutter, 3840×2160 mode 1 at 17 fps, rectified 1280×720. The bench preset requests 2 Hz. The 34 fit and 34 validation transitions constrain the command-to-image estimate. They do not bound photon timing on every row. Never move that constant into a generic live timestamp rule.

* Timestamp an optical transition using a photodiode alongside the electrical command, and record an edge in the FCU time domain if supported. Test cold start, steady state, high load and restart. Record actual exposure/gain. [NVIDIA Argus metadata](https://docs.nvidia.com/jetson/archives/r36.4/ApiReference/classArgus_1_1ICaptureMetadata.html) distinguishes sensor data arrival from line readout. Verify access on this driver. [ArduPilot](https://ardupilot.org/plane/docs/common-camera-shutter-with-servo.html) distinguishes trigger events from camera feedback. A requested trigger and an actual exposure are separate measurements.
* For each uninterrupted segment estimate offset, drift and residual jitter with held-out transitions. Bound asymmetric transport delay and time steps. [MAVLink TIMESYNC](https://mavlink.io/en/services/timesync.html) estimates a clock offset from round trips. It cannot establish camera exposure by itself. Retain device timestamps, monotonic anchors, host UTC, FCU boot time, mapping ID and uncertainty. Reject a changed base time or clock step until re-established.
* After measuring scan direction and duration, use `t_mid(row) = t_first_line_start + row_fraction × readout + exposure/2`. The fraction belongs to the sensor readout order. Invert the crop, resize and rectification map to recover the raw row. If the anchor is already centre-row midpoint, use a relative row offset instead. A short exposure reduces blur but leaves line skew.
* The current core resolves **one pose per frame**. First bound residual skew using only low-rate motion and central rows. If that fails, resolve a pose per detection or bounded row band, maintaining shared endpoint factors. Use a common reporting epoch, propagate association between epochs, and preserve actual measurement times. Test asynchronous ordering and duplicate handling before enabling this path. A single projective warp cannot generally compensate changing pose across all rows.

[Kalibr's camera–IMU guide](https://github.com/ethz-asl/kalibr/wiki/Camera-IMU-calibration) describes spatial and temporal calibration, and its [rolling shutter tool](https://github.com/ethz-asl/kalibr/wiki/Rolling-Shutter-Camera-calibration) is a separate experiment. Use a rigid textured calibration target and sufficiently excited, synchronized raw IMU data if available. A 20 Hz filtered vehicle pose stream is a poor stand-in for a calibrated high-rate IMU. [Purdue's UAV system calibration work](https://docs.lib.purdue.edu/dissertations/AAI30504384/) and [rolling-shutter photogrammetry experiments](https://www.mdpi.com/2072-4292/15/9/2391) support measuring these errors separately. Do not transfer their reported accuracy to this rig.

### 3. Finish the measured navigation bridge

[The offline MAVROS adapter](drone/maritime_perception/adapters/mavros_pose.py) already segments reconnects, time regressions, origin and reset events. It requires fresh advancing synchronization evidence and rotates body twist once. Its accepted lookup is still on an odometry header clock, in the source frame. It does not emit an accepted [VehicleState](drone/maritime_perception/contracts.py). In the second bag all 2,382 odometry covariance arrays for pose and twist were zero. Treat them as unknown.

| Boundary | Required evidence and failure response |
| --- | --- |
| Origin and axes | Verify one immutable WGS84 ellipsoid origin for survey ENU, and a measured transformation from the FCU local frame. Check east, north, up and four headings against independent references. Distinguish true and magnetic headings. In ENU, yaw is positive CCW from east. Only a true clockwise-from-north heading converts as `yaw = π/2 − heading`. Never convert an already ENU quaternion a second time. |
| Time and reset | Map verified samples to `survey_utc`. Keep original timestamps, segment and uncertainty. Stop the survey on reset, unknown origin or stale sync. The offline 0.2 s maximum gap and one-second sync freshness are existing policies, not flight accuracy limits. Choose a maximum gap from observed residuals at representative acceleration and rotation. |
| Position reference | Identify whether the estimator reports the antenna, IMU, body origin or another compensated point. Measure camera and antenna lever arms in FLU with signs and uncertainty. Apply the difference once. Verify the transform by rotating about a surveyed pivot and checking the recovered point. |
| Velocity and attitude | Verify the installed MAVROS plugin and logs against [ROS Odometry](https://github.com/ros2/common_interfaces/blob/08434490d3e4abd37ccc5462cdde69b88853b5b8/nav_msgs/msg/Odometry.msg) and [upstream local position code](https://github.com/mavlink/mavros/blob/f6c1bc8cfb421a059c170576858713a5ea897d35/mavros/src/plugins/local_position.cpp). Check body twist versus parent pose, XYZW order, FLU→ENU rotation and ENU angular rate for left perturbations. Avoid double fusion of IMU data already used by the FCU. |
| Water height | Record camera optical-centre height above the local water surface in the same frame. Home, takeoff deck, barometric relative height, MSL and ellipsoid height have different meanings. Track deck motion, barometric drift, waves, sensor tilt and vertical offset. With a direct height measurement, model shared vertical error between camera and plane so it cancels appropriately. |
| Covariance | Estimate within-run residual, between-run bias and autocorrelation against independent truth. Keep nonzero uncertainty for unobserved biases. Reject unsupported quality, stale GNSS evidence and unresolved datum. The adapter's same-segment last fix still needs a maximum age and health test. |

Normalize original bracketing samples **once**. Let [PoseProvider](drone/maritime_perception/timing.py) interpolate position and SLERP attitude, preserving common sample sensitivities. Feeding an interpolated pose back as a new independent sample per image would discard correlation. Compare normalized replay with diagnostic lookups at identical epochs. Test exact samples, boundaries, duplicate headers, lost fixes, sign-equivalent quaternions and reboot during a pass.

### 4. Retain the projection, validate its inputs

For raw pixels use the correct distortion inverse. For rectified pixels use the effective output matrix. Restore detector coordinates exactly once. The existing [camera processor](drone/maritime_perception/adapters/camera_calibration.py) computes an optimal matrix then applies a pixel-centre resize. In this review, the packaged YAML at 3840×2160, rectification α=0 and 1280×720 output yielded `(fx,fy,cx,cy) ≈ (635.91,738.07,618.26,341.99)` with zero output distortion. These values reproduce one software path. Always load the delivered model. [SP-05](drone/TASKS.md) accepts the current setup's intrinsics while [packaged provenance](drone/maritime_perception/config/calibration_provenance.json) still describes a historical candidate. Retain the baseline, attach serial, focus, lens, sensor crop, calibration residuals and held-out verification to a new immutable rig record.

For optical x right, y down, z forward, let `R_EB` rotate FLU body to ENU, `R_BC` rotate optical to body, and `l` be body-frame offsets. The [current geometry](drone/maritime_perception/geometry.py) implements this horizontal special case.

```text
C = p_reference + R_EB (l_camera − l_reference)
d = normalize(R_EB R_BC [x_undistorted, y_undistorted, 1])
s = (water_up − C_up) / d_up
hit_EN = (C + s d)_EN
```

Require the camera above water, finite pixels inside the calibrated region, a sufficiently downward ray, positive bounded range and a valid pose and time. Reject samples whose uncertainty reaches the horizon or invalid image border. A fixed homography across changing attitude and height is inappropriate. A per-pose homography for rectified planar points is a possible optimization. Dense meshes or GPU graphics ray tracing cannot recover missing depth from water texture.

**Independent cross-check.** [ROS Sports IPM](https://github.com/ros-sports/ipm/blob/8003178ba83aa102e7fb9740c8d1403a1d6cdebf/ipm_library/ipm_library/utils.py) uses K, binning, optional distortion and plane intersection. [ROS image_geometry](https://github.com/ros-perception/vision_opencv/blob/9800f67cea477c44cfb64e349854bcb6a09dc9ce/image_geometry/src/pinhole_camera_model.cpp) back-projects rectified points with P and returns z=1. Respect [CameraInfo semantics](https://github.com/ros2/common_interfaces/blob/08434490d3e4abd37ccc5462cdde69b88853b5b8/sensor_msgs/msg/CameraInfo.msg). Feed IPM a consistent effective K and zero D for this rectified stream. Normalize before cosine and slant-range tests. Compare centre, corners, crop, nonzero lever arm, oblique and behind-camera cases using independently measured targets. Keep the portable implementation unless parity and measured deployment benefits justify changing [the package decision](docs/ros2_geolocation_packages.md).

### 5. Give the detector a measurable physical target

[UltralyticsDetector](drone/maritime_perception/adapters/ultralytics_detector.py) computes a bounding-box midpoint and defaults to `bbox_centre_unvalidated`. The processor accepts `water_centre` only. Supplying that string would leave the pixel unchanged. Keep this rejection until there is evidence for a real reference estimator. Never equate a high class score with a small position covariance.

1. Define the map point as the horizontal centre of the fender footprint at water level. Label visible body, reflection, occlusion, approximate axis, water contact when visible, and whether the reference can be inferred. Record independent dimensions and freeboard. A bottom-of-box contact heuristic breaks for overhead views and reflected water.
2. Compare on identical crops: manually selected centre, current body-box centre as a diagnostic, a body mask with axis/height correction, and a learned keypoint with visibility. For an elevated point directly above the desired centre, projection to water overshoots by `h × tan(θ)` for ray angle θ from vertical. At h=0.30 m and θ=40° the error is 0.252 m. Lean, off-centre anchors and near-side waterlines require additional geometry. When hidden, return uncertain or reject.
3. Preserve confidence, original box/mask, selected pixel, method version, occlusion flag, inference preprocessing and weight digest in an evidence record. Estimate anisotropic pixel residuals by angle, target size, glare and method. Separate common reference bias from scatter. Validate tile offsets, edge clipping, mask resizing and cross-tile duplicate suppression. The wrapper already receives boxes restored to its input image.
4. Keep YOLO26n as the first comparison. Test full frame against overlapping tiles only where recall falls with size. [SAHI](https://github.com/obss/sahi) offers a comparison implementation. At 5 m with fx≈636 a hypothetical 0.20 m flat feature spans about 25 horizontal pixels at nadir, about 13 after halving the width. Choose resolution from measured examples. Measure flight-level recall, false tracks per survey, position tails and elapsed time including merge. Benchmark FP16 against the original model on held-out days before quantization. [Ultralytics' Jetson guide](https://docs.ultralytics.com/guides/nvidia-jetson/) is a deployment reference, not a throughput guarantee for concurrent recording.
5. Collect real competition-like fenders across sun directions, cloudy water, wakes, wet lens, shore clutter, repeated colors, occlusions and empty areas. Split by entire flight/day/site. Use the [Aerial Water Buoys Dataset](https://zenodo.org/records/7755621) and [SeaDronesSee](https://github.com/Ben93kie/SeaDronesSee) for stress testing after checking rights and class definitions. Use [MODS evaluation](https://github.com/bborja/mods_evaluation) as an example of maritime evaluation separate from model training. None supplies this mount's water-centre truth.

### 6. Preserve shared errors and manage identity over a complete survey

[Projection uncertainty](drone/maritime_perception/uncertainty.py) differentiates 20 variables. [Tracking](drone/maritime_perception/tracking.py) retains signed common factors, gates with a difference covariance and assigns globally with dummy misses. Preserve that work. If two estimates have shared loadings A and B, their difference includes `(A−B)(A−B)ᵀ`. Adding independent absolute ellipses would count a shared translation twice. Treat independent frame jitter, clock drift, lens/mount, position drift, water, antenna survey and pixel-reference bias at their actual timescales. Add factors or bounded residuals for omitted distortion, rolling shutter and interpolation model error.

**Concrete changes in order**

* Persist each association outcome in a session ledger. `Track.predict` clears ambiguity each step, and the final report contains that frame's diagnostics. Keep unresolved conflicts, missed intervals and evidence images in the completed survey. A blank frame cannot resolve an identity conflict.
* Distinguish provisional candidates, active tracks, dormant confirmed landmarks and retired clutter. Expire unsupported tentative detections under measured criteria. Keep confirmed landmarks for checked reacquisition. Record retired positions as unresolved hazards when appropriate. Surface `track_capacity` as an incomplete survey. Increasing the limit postpones saturation and can hide false objects.
* The miss cost follows the largest gated cost plus a margin. Compare with explicit missed-detection and clutter likelihoods by visibility. Require evidence from different viewpoints or times for critical IDs. Use immutable identities through GCS edits. Evaluate symmetric pairs, crossing wakes, close repeated colors, partial passes, revisits after drift and one target briefly split into two detections. Compare multi-hypothesis association only if conflicts persist. [Stone Soup's JPDA example](https://github.com/dstl/Stone-Soup/blob/main/docs/tutorials/08_JPDATutorial.py) is a useful offline benchmark. Guard against close tracks coalescing.
* The random walk grows uncertainty without predicting a direction. Fit displacement versus lag for tethered buoys separately from free-floating objects. Use a bounded motion allowance or measured quantile for tethered items. A drifting case needs shorter validity or local reacquisition. Do not extrapolate a constant velocity across an entire competition by default.
* Profile before replacing numerical code. Each observation uses one nominal projection plus 40 perturbation projections. The tracker retains pose factors and repeatedly serializes them, and the pipeline retains frame IDs. Measure full-duration memory, per-frame latency, report size and transport time. If necessary cache immutable calibration roots, batch rays and validate analytic derivatives against finite differences and Monte Carlo. Marginalize factors only after preserving correlations needed for later associations and pairwise clearance.

### 7. Publish a completed survey and qualify a particular route

Preserve v1 as an immutable measurement snapshot. Add a separately versioned completed-survey record or a negotiated successor, with compatibility tests in [drone](drone/tests/test_pipeline.py) and [GCS](gcs/tests/test_track_report_import.py). A survey needs evidence of **where the camera had a valid opportunity to see**, including regions with no detections. A missing point is not proof of empty water.

| Record | Minimum content |
| --- | --- |
| Session | Survey ID and revision, exact report digest, source and synthetic flags, frame origin and vertical datum, reset segment, camera/mount/clock/water IDs, code and detector versions, first/last capture, unexplained losses, qualification profile and evidence references |
| Coverage | Planned corridor and boundaries, usable footprint from accepted pose, angle, visibility and resolution, last usable view by area, independent pass count, health gaps, glare masks and exclusions |
| Object | Immutable ID, evidence frames, reference method, status history, latest real observation, motion class, geometry/radius uncertainty, covariance with shared IDs, bias allowance, operator modifications with reason |
| Route approval | Reviewed map digest and revision, selected physical roles and pass sides, hull, load and tracking profile, speed, route and finish, latest allowed start, passage windows, weakest margin and rejection reasons |

Implement one backend decision shared by review, Upload and Start. Require full semantic validation, valid provenance, qualified measurement profile, bounded age at **latest credible passage**, resolved critical associations, covered swept corridor, all required roles and positive remaining clearance. Recompute after edits, retry, delayed launch, changed vehicle, lost clock, new survey or changed start. Unknown hazards remain obstacles or block the corridor. Never erase evidence by exporting, reimporting or editing a point. Preserve the separate manually supplied boat route workflow.

Extend [session persistence](gcs/app/sessions.py) and [course files](gcs/app/course_files.py) to retain the qualification binding. Show the raw and edited positions, oldest critical observation, coverage holes and reason for rejection. Expose review-only, eligible and expired states. Test a map that expires between Upload and Start. Retain [boat readback, pre-arm checks, takeover and explicit Start](boat/boat_app/executor.py). Never block Stop on map validation. Test lost acknowledgement, restart, link loss and delayed messages over the intended field transport. The current local HTTP development path does not establish radio performance.

## Work backwards from the hull

The quantity to budget is the minimum separation between the actual hull and each actual obstacle over time. [Shared clearance](shared/clearance.py) uses operator-selected totals with [object-specific zones](shared/avoidance.py). Review [point versus surface distances](shared/course.py) explicitly. A GPS point needs object extent in its total. A distance already measured to a circle or polygon surface must not pay that extent twice.

For a given leg, object and closest-approach direction n, screen the available space with

```text
margin = nominal reference-to-object-centre distance
       − object extent along n − swept hull support along −n
       − required residual clearance − bounded systematic error
       − motion allowance at passage − uncertain relative excursion
```

Use the actual navigation reference and hull polygon, including overhangs, yaw during turns and load. For a centred rectangle at heading error ψ, lateral support is `(beam |cos ψ| + length |sin ψ|)/2`. Evaluate the continuous swept path, turn overshoot, first leg, exit, stopping drift and finish disk. A midpoint crossing does not certify stern clearance.

**Illustrative screen, no field dimensions assumed.** The [simulator scenario](simulation/scenarios/competition.json) estimates a 4 m gate and 0.24 m buoy radius. Suppose centres are 4 m apart, beam 1 m, length 3 m, passage is centred and residual clearance is 0.25 m. There is `2 − 0.24 − 0.50 − 0.25 = 1.01 m` per side for all other errors at zero yaw. At 15° the lateral half-width grows to 0.871 m and only 0.639 m remains. If tracking, motion and reserve consume 0.30, 0.10 and 0.10 m as conservative bounds, the remaining map-to-boat allowance is **0.139 m**. These example allocations illustrate why a universal “sub-metre GPS” target is inadequate.

For stochastic terms estimate `P_rel = P_map + P_boat − C − Cᵀ` using the cross-covariance at the actual delay. Project with `σ_n = sqrt(nᵀ P_rel n)`. Include controller deviation and drift once, either in measured joint excursions or as separate allowances. Unknown correlation is not evidence of cancellation. With no defensible joint model, stress common, independent and adverse signs and use conservative component bounds. A one-sided Gaussian multiplier requires validated residuals. A 95% per-point ellipse is not a 95% safe route. Sample whole correlated voyages and measure the distribution of the minimum clearance, preserving common navigation offsets, tracking lag and motion across legs.

**Measure relative navigation first.** Put both actual receivers on a known baseline, power electronics as in service, and compare synchronized then delayed position differences over repeated cold starts and days. Follow with a moving boat against surveyed marks and independent tracking. Include waits matching recovery, review and passage. Establish absolute control by an independent survey and tape or total-station checks of local distances. A simultaneous relative test alone misses delayed drift. [GPS.gov](https://www.gps.gov/gps-accuracy) explains receiver and environmental dependence. [OpenDroneMap](https://docs.opendronemap.org/map-accuracy/) illustrates how a locally accurate map can be globally shifted. No RTK infrastructure is assumed.

**Check conversion at course scale.** [Drone geodesy](drone/maritime_perception/geodesy.py) uses WGS84 ECEF/topocentric conversion. [Shared geometry](shared/geometry.py) uses fixed metres per degree and mean-latitude cosine. Using an illustrative origin (41.70238808°, −85.02280627°, 300 m ellipsoidal), converting ENU to GPS with the former and back with the latter produced 99.847 m for 100 m east and 100.222 m for 100 m north. A 4 m north separation became 4.009 m. The discrepancy is scale-dependent. It is not automatically a 22 cm steering error because local conversions may cancel. Keep WGS84 as interchange, transform covariance consistently, and compare map, routes and actual controller readback against independent checkpoints before changing the simulator convention.

### Sensitivity and flight design

For camera height H, look angle θ from vertical and horizontal range `r = H tan θ`, linearize in radians. The examples below use **H=5 m**, θ=40°, 2 m/s translation and 20°/s rotation purely for design comparison. [The hardware plan](docs/hardware.md) prefers below 5 m. Actual safe operating limits need flight-team and organizer approval.

| Perturbation in isolation | Approximate horizontal effect | Interpretation |
| --- | ---: | --- |
| 1 px horizontal near nadir, fx=636 | 0.008 m | `H/fx` for this output model |
| 0.20 m height error | 0.168 m | `tan θ × δH` |
| 1° tilt in look plane | 0.149 m | `H sec²θ × δθ` |
| 1° heading | 0.073 m | `r × δψ` |
| 20 ms timing, translation only | 0.040 m | `v × δt` |
| 20 ms timing, tilt rate only | 0.059 m | `H sec²θ × ω × δt` |
| 68.26 ms timing, aligned translation and tilt contributions | 0.340 m | Illustrates omitting a correction of this size. The measured offset is not a residual jitter estimate. |
| 0.50 m common horizontal offset | 0.500 m | Persists as frame count increases |

If timing may consume only 5 cm, the aligned bound above gives `δt ≤ 0.05 / (2 + 5 sec²40° × 0.349) ≈ 10 ms`. Include rotating lever-arm velocity, actual dynamics and clock drift in the field budget. A 20 Hz bracket width is a sampling interval, not automatically a 50 ms timestamp error. For smooth bounded acceleration the linear interpolation remainder is at most `a_max Δt² / 8` in position. Verify attitude interpolation empirically during turns.

At 5 m the example matrix yields approximate level footprints of 10.1 × 4.88 m before validity masks. A 30° cone has radius 2.89 m and clips the image. Plan using the intersection of the valid calibrated footprint and the cone, eroded by navigation uncertainty and glare. For a **guaranteed rectangular interior** of along-track length L and cross-track width W, speed v and usable frame rate f, require `v/f ≤ L(1−overlap_along)` and lane spacing `≤ W(1−overlap_across)`. As a trial choose a 3 × 3 m interior, 60% along and 50% across. At 1.54 usable Hz this implies ≤1.85 m/s and lanes ≤1.5 m apart. Check the longest actual time gap, since averages conceal holes. Remeasure the interior at lower height, tilt and after cropping.

Estimate flight cost as area divided by usable lane spacing and speed, plus turns, second looks, launch and recovery. At 1.5 m spacing and 1.5 m/s a hypothetical 1,000 m² single sweep takes at least 444 s. Prioritize the permitted critical corridor, straight segments and offset reciprocal looks. Mark fast turns unusable until validated. Repeat critical gates close to mission time when permitted. Earlier observations may expire while finishing the course. A very low flight gains pixels and sacrifices swath, endurance and clearance.

## Hardware decisions

**Options outside the four-month software plan.** Use existing equipment for the current work. If measurements later justify a hardware trial, start with the measurement setup. For a future trial, consider a rigid, indexed mount with repeatable focus, strain relief, a splash-protected optical window and visible witness marks. Possible equipment includes a measured calibration board, timing LED and photodiode, independent surveyed targets, a logging method for voltage/current and adequate storage. Borrow before buying where useful and record fair market value. The table gives a decision sequence, not quotes or certified compatibility.

| Candidate | When it earns a trial | Integration check and rejection criterion |
| --- | --- | --- |
| Existing fixed IMX519, shield and optional polarizer | Baseline. Compare bare lens against hood and rotated polarizer on repeated sun headings. | Recheck focus and corner distortion through the final window. Compare exposure, blur, glare mask and recall. Drop the filter if loss of light or view-dependent contrast hurts the worst heading. Check powered vibration and mount flex. |
| [Arducam Jetvariety AR0234](https://docs.arducam.com/Nvidia-Jetson-Camera/Jetvariety-Camera/AR0234/) color global shutter with external trigger | Row-dependent residuals remain over budget after measuring time and limiting motion. | Vendor documents 1920×1200, trigger support and no ISP output. Confirm exact Orin carrier, L4T kernel driver, trigger levels/latency, capture path, demosaic, field of view and effective pixels per buoy. Retest calibration and color model. Global shutter removes row skew but does not fix clock offset or exposure blur. |
| [Ainstein US-D1](https://ainstein.ai/us-d1-all-weather-radar-altimeter/) downward radar | Range residual changes with height or off-nadir angle and manual pixels already pass at nadir. Log as an independent sensor first. | Vendor lists 0.5–50 m, UART/CAN, 100 Hz, 110 g, 2 W and 43° × 30° field. At 5 m that spans roughly 3.94 × 2.68 m. A deck, payload or dock can dominate the return. Test signal quality, lag, dropouts, water states, tilt, splash, electromagnetic compatibility and endurance. Reject contaminated returns. Do not couple directly to flight control for this experiment. |
| Existing GNSS installation, then [u-blox NEO-F10N](https://www.u-blox.com/en/product/neo-f10n-module) evaluation hardware | Delayed inter-vehicle bias dominates after checking antenna placement, sky view, power and interference. | L1/L5 standalone is a comparison candidate. Verify dual-band antenna, firmware and FCU interface. Compare matched baseline histories both stationary and moving. A meter-class product does not promise decimetre passage. No RTK dependency. Check [ArduPilot log diagnostics](https://ardupilot.org/copter/docs/common-diagnosing-problems-using-logs.html) for magnetic and vibration effects if applicable. |
| Existing boat camera, single forward view first | Camera-free clearance fails because the map is stale or common translation is unobservable. | Verify stock by serial. [Stereolabs](https://docs.stereolabs.com/docs/products/cameras) distinguishes ZED Mini USB 3 and ZED X Mini GMSL2 with capture hardware. Check glare, low mounting height, horizon motion, spray, USB bandwidth and useful range. Score gate bearing and cross-track residual offline before any use in control. |
| Lidar, stereo, second view, gimbal or new computer | Only after a measured gap in range, visibility, stabilization or sustained throughput. | [LightWare's water tests](https://lightwarelidar.com/lightware-lrf-performance-over-water-a-practical-test/) describe missed and subsurface returns. Stereo correspondence on reflective water is unreliable. A gimbal needs measured joint angles at exposure. New compute changes power and heat. Test the intended surface and failure conditions. |

The [Rönne river UAS hydrometry dataset](https://pmc.ncbi.nlm.nih.gov/articles/PMC11840033/) illustrates synchronized range and navigation with attitude correction. Its high-precision positioning and research payload differ from this platform. For a narrow beam hitting the centreline ray on a horizontal plane, vertical distance is slant range times the downward cosine. A wide-beam strongest return can come from elsewhere. Verify the measurement model before applying that correction. Time-align to the camera, transform sensor offsets, require plausible continuity and compare against independent height. If camera-relative water height is observed directly, translation of the absolute vertical datum should not alter the horizontal hit.

### What professional systems and other teams actually show

Public sources reveal interfaces and sensor combinations. They do not establish proprietary algorithms, probability of detection on these buoys or a purchasing requirement.

| Evidence reviewed | Applicable decision |
| --- | --- |
| Helgesen et al., [Low Altitude Georeferencing for Imaging Sensors in Maritime Tracking](https://edmundfo.folk.ntnu.no/papers/okhGeoref.pdf) | Sea-plane geometry, box refinement and track reliability are coupled. Their low-mounted vessel views differ from nadir aerial fenders. Compare reference-pixel residuals and track continuity separately. |
| [Saab EOS 500](https://www.saab.com/products/eos-500) and [Gremsy VIO](https://gremsy.com/products/vio) | Stabilized pointing, multiple imaging channels and independent range serve distinct measurement functions. For this course, first measure pointing and distance to the known plane. Their public pages do not specify this project's ray model. |
| [Sea Machines AI-ris](https://sea-machines.com/product/ai-ris-computer-vision-center/) and [SM300-SP](https://sea-machines.com/sm300-sp/) | Camera classification, recorded tracks, guard zones and a common operator view of navigation sources are useful patterns. Show operator evidence, uncertainty and stale warnings. AIS is not a locator for ordinary uninstrumented fenders. |
| [SEA.AI FAQ](https://www.sea.ai/faq/) | Separate unknown hazards from recognized classes. Keep an unlabeled obstruction in clearance review even when its color or mission role is unknown. |
| Team Inspiration's [RoboBoat projection code](https://github.com/InspirationRobotics/roboboat_2026/blob/b396f59d489fdcae9df27a20acf8db138872f22f/roboboat_2026/mapping/LidarCameraProjection.py) and [WaterScenes](https://github.com/waterscenes/waterscenes) | Both make sensor alignment explicit. If adding boat range, log raw data, timestamps, individual calibration and overlay residuals. A projected point inside a box still needs association and outlier tests. |

For local fallback, begin with a passive comparison of expected versus observed left/right bearings to two verified gate buoys. A single bearing is not a range. Compare repeated observations against independent boat pose, gate extent and motion. If confidence or stopping distance is insufficient, keep the mission ineligible. Any automatic intervention requires a separate control and takeover review. This preserves independent boat execution and avoids making a new perception dependency part of the last rehearsal.

## Release plan

Use the [December 24 recorded SITL results](docs/milestone1.md#competition-sitl-checks-on-2026-12-24) as regression cases. At 0.5 m/s and a 1.5 m planning buffer, all eight runs met the 0.25 m hull criterion and settling condition on simulator maps. Two seed 45 slaloms nonetheless reversed the exit stern crossing by 0.053 and 0.054 m. A regenerated route with an edited finish passed once. The smallest passing clearance of 0.744 m leaves just 0.494 m above that test threshold on that trajectory. This difference cannot be allocated entirely to aerial error or transferred to the physical LPV.

Add a finish constraint that the stern clears the exit plane and stays clear through the final turn and settling interval. Test alternative finish headings, turn radii and current, including the original failing trajectories. Preserve the evaluator's contact qualification. Count an inconclusive recorder as missing evidence. Use [the independent simulator evaluator](simulation/scripts/evaluate_run.py) and separate rendered truth from the noisy object map used by planning. Keep synthetic field safeguards intact. Use an isolated simulation harness for execution tests.

### Stages and owners by function

The [software priorities](#four-month-software-priorities) govern near-term sensing work. The following team-wide milestones depend on facility access. Dates are planning targets. Retain logged failures and freeze each evaluation set before tuning. Use authorized test facilities and weather-appropriate trials. A missed trial leaves the associated capability unqualified.

| Target | Work package | Exit evidence |
| --- | --- | --- |
| Early January · boat/GCS + sensing, SP-01–07 | Measure hull, reference point, actual gate and fenders. Verify rules and inventory. Agree required clearance, reserve, approach speed and age. Add final-track and GCS rejection regression cases. | Signed-off numeric allowance by mission, measured baseline geometry and a reproducible failing case for each P0 issue. |
| January · camera + navigation, SP-04–06, 09, 41–42 | Joint bench capture, independent timing and cold-start tests, verified normalized state, measured mount and water reference. Repeat after reassembly. | Reconstruct every used frame, bound residual timing at the selected speed, reject gaps and resets, and pass held-out manual targets on multiple headings. |
| February · sensing + simulation, SP-11–17, 44 | Compare manual reference, box, keypoint or mask. Replay bias, tilt, time shifts, burst losses, drift and ambiguous groups on fixed, seed 45 and held-out layouts. Train only on development sessions. | Complete critical objects, no unresolved split or merge, calibrated residual bounds and an operator-visible coverage map. Record worst conditions and failures alongside averages. |
| February to early March · integration | Rehearse one surveyed gate end to end, then Slalom and Channel. Compare controller against independent position and task evidence. Repeat at realistic delay and load. | Approved camera-free envelope or a documented no-go. Document any remaining gap for a separate decision. |
| March · operations | Freeze rig, firmware, model, transforms, thresholds and configuration. Repeat with second operators, interrupted upload, warm restart, sun changes, delayed start and independent takeover. | Reproducible run package, measured time budget, failure drills, budget ledger and report evidence ready before April 2. |
| April · competition crew | Recheck bulletins and inspection, relay range, calibration witness marks, clock health, free storage and on-site GNSS baseline. | Use only a qualified profile inside its verified conditions. Revalidate after any permitted change. |

### Acceptance tests that should decide deployment

1. **Geometry isolation.** Use independent targets spanning centre, corners, multiple heights and opposite headings. Hold out complete positions and days. Compare static manual, moving manual and detector replay on identical frames. Log signed ENU bias, radial and cross-track median/p95/max, tails versus angle/row/rate, reference uncertainty and rejected fraction. A speed-dependent residual reversing with travel suggests timing. A radial residual growing with angle suggests height or focal error. A body-fixed residual rotating with heading suggests mount or lever arm. Test competing explanations with separate changes.
2. **Time and evidence faults.** Shift poses ±20 and ±50 ms on a continuous measured trajectory, vary drift and row timing, drop bursts, duplicate frames, reorder states, restart sync, reset origin, remove images and interrupt disk writes. Do not use discontinuous scripted viewpoints to infer flight rates. Require no cross-reset interpolation, no synthetic substitution, no falsely complete coverage and an actionable reason for each refusal.
3. **Track and uncertainty qualification.** Count all truth objects including those with no valid pixel. Score per-object recall, duplicates, merges, switches, rejected opportunities, false hazards per pass, decision latency and the oldest required track. Test empirical ellipse inclusion and size on withheld sessions, with reference uncertainty accounted for. Use survey/day clusters for confidence intervals. Never tune solely for large ellipses. Require one resolved identity per required object and no unresolved hazard in the swept corridor.
4. **Import and execution.** Round-trip saved courses and edits. Reject coordinate, age, factor, datum, provenance and revision inconsistencies. Confirm that synthetic, unqualified, expired or incomplete survey routes cannot reach field execution, including expiry after readback. Ensure manual boat tests, takeover and Stop remain independent. Inject lost acknowledgements, stale telemetry, disconnection and displaced starts. Measure p95 and worst time from first capture through approved Start and final passage.
5. **Mission qualification.** Replay maps through the real planning/approval logic with missing or duplicated objects, common shifts, independent jitter, local projection differences and object drift. Include measured tracking-error traces, turns and stopping. Compare whole-hull margin, order, side, stern, contact, settling and interventions with independent truth. Require every planned margin positive, no contact, no reversed passage and all critical tasks demonstrated within the agreed envelope. A planner refusal is an availability failure to record, even when it prevents a collision.

Do not infer high reliability from a few passes. With zero failures in n independent, representative trials, the one-sided 95% upper failure probability is `1 − 0.05^(1/n)`. Three successes still allow about 63% failure, and 59 successes bring that bound just below 5%. Repeat simulations across many layouts, report physical trials separately and disclose correlated runs. These are illustrative statistics, not event requirements. No numerical field accuracy or failure probability is certified here.

**Race-day decision.** If evidence is incomplete, review the reason and reacquire only the affected area when allowed. If the remaining margin is negative, change the route or speed within a previously validated profile and reapprove. If no route qualifies, withhold autonomous Start. Use only separately permitted and rehearsed alternatives. Record time lost, intervention and any change needing inspection.

## Reproduce the review

Use the baseline revision from the repository root with [the drone uv workflow](drone/README.md). The tests below are portable. Use a fresh output directory for each run. The inline experiment writes only synthetic evidence below `simulation/logs/` and uses truth only for scoring. It neither changes settings in source nor talks to a vehicle.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r drone/requirements-test.txt -e ./drone -r gcs/requirements.txt -r gcs/requirements-test.txt
uv run --no-project --python .venv/bin/python python -m pytest drone/tests -q
uv run --no-project --python .venv/bin/python python -m pytest gcs/tests/test_track_report_import.py -q
```

<details>
<summary>Replay both baselines, six pose cases, four angle checks and the offline import probe</summary>

The original review ran the generators, perturbations and scoring in separate steps. I also ran this combined version from a fresh output directory and verified the table. The final output columns give case, projection count and p95, final track count, capacity refusals, represented targets, unique confirmed count, unique-subset p95 and ellipse hits.

```bash
uv run --no-project --python .venv/bin/python python - <<'PY'
import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import mkdtemp

import numpy as np
from scipy.spatial.transform import Rotation

from gcs.app.track_reports import track_report_map
from maritime_perception.replay import replay_session
from perception_synthetic.iris_course import course_inputs, run, score

logs = Path("simulation/logs")
logs.mkdir(parents=True, exist_ok=True)
root = Path(mkdtemp(dir=logs, prefix="ray-review-"))
print(root)
origin, _, targets, _ = course_inputs("simulation")
truth = {t["marker_id"]: np.array(t["enu"][:2]) for t in targets}


def evaluate(out, stats):
    ids = json.loads((root / "iris1/detection-targets.json").read_text())
    reports = [json.loads(r) for r in (out / "result/reports.jsonl").read_text().splitlines()]
    assert not (out / "result/replay_errors.jsonl").read_text()
    hits = defaultdict(set)
    refusals = 0
    for report in reports:
        for d in report["diagnostics"]:
            refusals += d.get("reason") == "track_capacity"
            if d["status"] in ("initiated", "matched"):
                hits[d["track_id"]].add(ids[d["detection_id"]])
    counts = Counter(i for h in hits.values() for i in h)
    tracks = reports[-1]["tracks"]
    errors, inside = [], 0
    for t in tracks:
        h = hits[t["id"]]
        if len(h) != 1 or counts[next(iter(h))] != 1 or t["association_status"] != "confirmed":
            continue
        v = np.array(t["position_enu_m"][:2]) - truth[next(iter(h))]
        errors.append(np.linalg.norm(v))
        inside += int(v @ np.linalg.solve(t["uncertainty"]["covariance_en_m2"], v) <= 5.991465)
    print(out.name, stats["accepted_observations"], round(stats["horizontal_error_m"]["p95"], 4),
          len(tracks), refusals, len(counts), len(errors),
          round(float(np.quantile(errors, .95)), 4) if errors else None, inside)
    if out.name == "iris1":
        print(Counter(t["estimate_status"] for t in tracks), max(t["age_s"] for t in tracks))
        tracks[0]["position_enu_m"][0] += 100
        try:
            print("Points after ENU mismatch", len(track_report_map(reports[-1])["buoys"]))
        except ValueError as error:
            print("Rejected ENU mismatch", error)


for noise in (1, 4):
    out = root / f"iris{noise}"
    evaluate(out, run("simulation", out, pixel_noise_px=float(noise)))

base = root / "iris1"
ids = json.loads((base / "detection-targets.json").read_text())
for name, axis, shift, sigma, cosine in [
    ("east", 0, .50, 0, .25), ("up", 2, .20, 0, .25),
    ("tilt", 3, 1., 0, .25), ("yaw", 5, 1., 0, .25),
    ("up_model", 2, .20, .20, .25), ("east_model", 0, .50, .50, .25),
    ("base30", 2, 0, 0, .8660254), ("base45", 2, 0, 0, .70710678),
    ("up30", 2, .20, 0, .8660254), ("up45", 2, .20, 0, .70710678)
]:
    out = root / name
    session = out / "session"
    session.mkdir(parents=True)
    config = json.loads((base / "session/config.json").read_text())
    config["projection_limits"]["minimum_down_cosine"] = cosine
    (session / "config.json").write_text(json.dumps(config))
    with (session / "measurements.jsonl").open("w") as stream:
        for raw in (base / "session/measurements.jsonl").read_text().splitlines():
            row = json.loads(raw)
            if row["kind"] == "vehicle_state":
                state = row["data"]
                if axis < 3:
                    state["position_enu_m"][axis] += shift
                else:
                    delta = Rotation.from_euler("xyz"[axis-3], shift, degrees=True)
                    q = Rotation.from_quat(state["quaternion_xyzw"])
                    state["quaternion_xyzw"] = (delta * q).as_quat().tolist()
                state["shared_pose_covariance"][axis][axis] = sigma**2
            print(json.dumps(row), file=stream)
    replay_session(session, out / "result")
    evaluate(out, score(out / "result", out, origin, targets, ids))
PY
```

</details>
