"""Exercise the normal raycast replay with the Iris course and generated detection pixels."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from pyproj import Geod
from scipy.spatial.transform import Rotation

from .map_score import evaluate

from maritime_perception.contracts import VehicleState
from maritime_perception.geodesy import GeodeticConverter
from maritime_perception.replay import line, replay_session, write_json
from maritime_perception.timing import PoseProvider
from maritime_perception.validation import Unavailable, finite_nonnegative, load_json, rotation, timestamp

from .generator import EPOCH_NS, diagonal, forward_pixel


ASSET_PATHS = ("scenarios/competition.json", "drone/flat_course.sdf", "drone/down_camera.sdf")
MAX_POSE_GAP_S = .125


def course_inputs(simulation):
    course_path, world_path, camera_path = [Path(simulation)/path for path in ASSET_PATHS]
    assets = {path: hashlib.sha256(file.read_bytes()).hexdigest()
              for path, file in zip(ASSET_PATHS, (course_path, world_path, camera_path))}
    world = ET.parse(world_path).getroot().find("world")
    reference = world.find("spherical_coordinates")
    if (reference.findtext("surface_model"), reference.findtext("world_frame_orientation"),
            float(reference.findtext("heading_deg"))) != ("EARTH_WGS84", "ENU", 0.):
        raise Unavailable("iris_course_requires_unrotated_wgs84_enu")
    origin = dict(origin_id="iris_course_origin", latitude_deg=float(reference.findtext("latitude_deg")),
                  longitude_deg=float(reference.findtext("longitude_deg")),
                  ellipsoid_height_m=float(reference.findtext("elevation")), provenance="gazebo_sdf_spherical_coordinates")

    sensor = ET.parse(camera_path).getroot()
    camera_pose = sensor.find("pose")
    x, y, z, roll, pitch, yaw = map(float, camera_pose.text.split())
    gazebo_to_body = Rotation.from_euler("xyz", [roll, pitch, yaw], degrees=camera_pose.get("degrees") == "true")
    # OpenCV right/down/forward expressed in Gazebo camera forward/left/up.
    optical_to_gazebo = Rotation.from_matrix([[0., 0., 1.], [-1., 0., 0.], [0., -1., 0.]])
    camera = sensor.find("camera")
    intrinsics = camera.find("lens/intrinsics")
    cal = dict(calibration_id="iris_sdf_"+assets[ASSET_PATHS[2]][:12], synthetic=True,
               width=int(camera.findtext("image/width")), height=int(camera.findtext("image/height")),
               fx_fy_cx_cy=[float(intrinsics.findtext(key)) for key in ("fx", "fy", "cx", "cy")],
               distortion_model="plumb_bob", distortion=[0.]*5,
               optical_to_body_xyzw=(gazebo_to_body*optical_to_gazebo).as_quat().tolist(),
               camera_in_body_m=[x, y, z], antenna_in_body_m=[0.]*3,
               intrinsics_covariance=diagonal([0.]*4), mount_covariance=diagonal([0.]*6))
    course = load_json(course_path)
    # Takeoff uses ID 1. Follow the renderer's ID allocation after towers and the drop pad.
    tower_count = sum(prop["kind"] == "detector" for prop in course["props"])
    first_buoy_id = 2 + len(course["buoys"]) + tower_count
    targets = [dict(marker_id=first_buoy_id if index == 1 else index, name=buoy["name"],
                    enu=[buoy["pose"]["x"], buoy["pose"]["y"], 0.])
               for index, buoy in enumerate(course["buoys"], 1)]
    if not targets:
        raise Unavailable("iris_course_targets_required")
    return origin, cal, targets, assets


def scripted_capture(cal, targets):
    poses, frames = [], []
    for target in targets:
        x, y, _ = target["enu"]
        for offset in (-.35, 0., .35):
            stamp = (len(frames)+1)*200_000_000
            poses.append(dict(sim_ns=stamp, position=[x+offset, y-.25, 5.],
                              quaternion_xyzw=Rotation.from_euler("xyz", [3., -2., 27.*target["marker_id"]],
                                                                 degrees=True).as_quat().tolist()))
            frames.append(dict(sim_ns=stamp, width=cal["width"], height=cal["height"]))
    return dict(poses=poses, frames=frames)


def state_rows(poses, origin_id):
    stamps = [timestamp(pose["sim_ns"]) for pose in poses]
    if not stamps or any(a >= b for a, b in zip(stamps, stamps[1:])):
        raise Unavailable("iris_pose_timestamps_must_increase")
    positions = np.asarray([pose["position"] for pose in poses])
    attitudes = [rotation(pose["quaternion_xyzw"]) for pose in poses]
    for index, (stamp, position, attitude) in enumerate(zip(stamps, positions, attitudes)):
        left, right = max(0, index-1), min(len(stamps)-1, index+1)
        span = (stamps[right]-stamps[left])*1e-9
        if 0 < span <= 2*MAX_POSE_GAP_S:
            velocity = (positions[right]-positions[left])/span
            rate = (attitudes[right]*attitudes[left].inv()).as_rotvec()/span
        else:
            velocity = rate = np.zeros(3)
        yield dict(stamp_ns=EPOCH_NS+stamp, clock_id="survey_utc", frame_id="survey_enu", body_frame="FLU",
                   origin_id=origin_id, epoch_id="iris_sim_epoch", position_reference="body",
                   position_enu_m=position.tolist(), quaternion_xyzw=attitude.as_quat().tolist(),
                   velocity_enu_m_s=velocity.tolist(), angular_velocity_enu_rad_s=rate.tolist(),
                   sample_pose_covariance=diagonal([0.]*6), shared_pose_covariance=diagonal([0.]*6),
                   shared_model_id="iris_sim_truth_pose",
                   quality=dict(position_valid=True, heading_valid=True, height_valid=True))


def measurement_session(session, capture, origin, cal, targets, source_mode, pixel_noise_px):
    session.mkdir(parents=True, exist_ok=False)
    origin_id = origin["origin_id"]
    clock_id = "iris_sim_clock"
    settings = dict(
        survey_id="iris_course_"+source_mode, source_mode=source_mode, synthetic=True,
        origin=origin, calibration=cal, max_pose_gap_s=MAX_POSE_GAP_S, pose_history_s=30.,
        water_surface=dict(model="horizontal_plane", up_m=0., shared_sigma_m=0., model_id="iris_ground"),
        clocks={"survey_utc": dict(reference_ns=EPOCH_NS, offset_ns=0, drift_ppm=0.,
                                    independent_sigma_s=0., shared_sigma_s=0., mapping_id=clock_id)},
        projection_limits=dict(minimum_down_cosine=.25, maximum_range_m=75.),
        tracking=dict(random_walk_m2_s=0., stale_after_s=1.5, confirm_hits=2, maximum_tracks=32,
                      gate_probability=.999, ambiguity_cost_margin=.5))
    write_json(session/"config.json", settings)
    states = iter(state_rows(capture["poses"], origin_id))
    provider = PoseProvider(origin_id, MAX_POSE_GAP_S)
    state = next(states)
    rng = np.random.default_rng(0)
    association = {}
    skipped = {}
    frames = capture["frames"]
    stamps = [timestamp(frame["sim_ns"]) for frame in frames]
    if not stamps or any(a >= b for a, b in zip(stamps, stamps[1:])):
        raise Unavailable("iris_camera_timestamps_must_increase")
    size = [cal["width"], cal["height"]]
    with (session/"measurements.jsonl").open("x") as stream:
        for index, (frame, sim_ns) in enumerate(zip(frames, stamps)):
            if [frame["width"], frame["height"]] != size:
                raise Unavailable("iris_camera_dimensions_do_not_match_sdf")
            stamp = EPOCH_NS+sim_ns
            while state is not None and (not provider.samples or provider.samples[-1].stamp_ns < stamp):
                provider.add(VehicleState.from_dict(state))
                stream.write(line(dict(kind="vehicle_state", data=state)))
                state = next(states, None)
            try:
                pose = provider.at(stamp)
            except Unavailable as exc:
                skipped[str(exc)] = skipped.get(str(exc), 0)+1
                continue
            frame_id = f"iris_{index:04d}"
            detections = []
            for target in targets:
                pixel = forward_pixel(target["enu"], pose.position, pose.attitude, cal)
                if pixel is None or np.any(pixel < 0) or np.any(pixel >= size):
                    continue
                if pixel_noise_px:
                    pixel += rng.normal(0., pixel_noise_px, 2)
                detection_id = f"{frame_id}_d{len(detections):02d}"
                detections.append(dict(id=detection_id, class_id="buoy", pixel_uv=pixel.tolist(),
                                       pixel_covariance=diagonal([max(.5, pixel_noise_px)]*2),
                                       reference_method="water_centre"))
                association[detection_id] = target["marker_id"]
            data = dict(id=frame_id, stamp_ns=stamp, published_ns=stamp, clock_id="survey_utc",
                        origin_id=origin_id, stamp_semantics="exposure_midpoint", image_domain="rectified",
                        calibration_id=cal["calibration_id"], source_image_size=size, input_image_size=size,
                        source_from_input=np.eye(3).tolist(), detections=detections)
            stream.write(line(dict(kind="frame", data=data)))
    return association, skipped


def score(result, output, origin, targets, association):
    geo = GeodeticConverter(origin)
    geodesic = Geod(ellps="WGS84")
    known = {t["marker_id"]: dict(t, **geo.to_wgs84(t["enu"])) for t in targets}
    with (output/"target-gps.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["marker_id", "target_name", "east_m", "north_m", "up_m",
                         "latitude_deg", "longitude_deg", "ellipsoid_height_m"])
        for target in known.values():
            writer.writerow([target["marker_id"], target["name"], *target["enu"], target["latitude_deg"],
                             target["longitude_deg"], target["ellipsoid_height_m"]])
    errors, seen = [], set()
    with (result/"observations.jsonl").open() as observations, (output/"comparison.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["frame_id", "detection_id", "marker_id", "target_name", "truth_latitude_deg",
                         "truth_longitude_deg", "estimated_latitude_deg", "estimated_longitude_deg", "horizontal_error_m"])
        for row in observations:
            observation = json.loads(row)
            marker_id = association[observation["detection_id"]]
            truth = known[marker_id]
            estimate = geo.to_wgs84([*observation["mean_en_m"], 0.])
            _, _, distance = geodesic.inv(truth["longitude_deg"], truth["latitude_deg"],
                                          estimate["longitude_deg"], estimate["latitude_deg"])
            seen.add(marker_id)
            errors.append(distance)
            writer.writerow([observation["frame_id"], observation["detection_id"], marker_id, truth["name"],
                             truth["latitude_deg"], truth["longitude_deg"], estimate["latitude_deg"],
                             estimate["longitude_deg"], distance])
    with (result/"reports.jsonl").open() as reports, (result/"observations.jsonl").open() as observations:
        final_map = evaluate({k: t["enu"][:2] for k, t in known.items()}, association,
                             list(map(json.loads, reports)), list(map(json.loads, observations)))
    return dict(final_map=final_map, known_targets=len(known), observed_targets=len(seen), missing_marker_ids=sorted(known.keys()-seen),
                injected_detections=len(association), accepted_observations=len(errors),
                horizontal_error_m=dict(median=float(np.median(errors)) if errors else None,
                                        p95=float(np.quantile(errors, .95)) if errors else None,
                                        max=max(errors, default=None)))


def run(simulation, output, *, capture_path=None, pixel_noise_px=0.):
    finite_nonnegative(pixel_noise_px, "pixel_noise")
    origin, cal, targets, assets = course_inputs(simulation)
    if capture_path is None:
        source_mode, capture = "synthetic", scripted_capture(cal, targets)
    else:
        source_mode, capture = "gazebo", load_json(capture_path)
        if capture.get("asset_sha256") != assets:
            raise Unavailable("iris_capture_assets_differ_rebuild_simulator")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise Unavailable("output_directory_must_be_empty")
    session, result = output/"session", output/"result"
    association, skipped = measurement_session(session, capture, origin, cal, targets, source_mode, pixel_noise_px)
    manifest = replay_session(session, result)
    # Scoring keys are written outside the session consumed by production replay.
    write_json(output/"detection-targets.json", association)
    summary = score(result, output, origin, targets, association)
    summary.update(source_mode=source_mode, pose_source="scene_broadcaster" if capture_path else "scripted_viewpoints",
                   pixel_noise_px=pixel_noise_px, camera_frames=len(capture["frames"]),
                   replay_reports=manifest["report_count"], skipped_frames=skipped,
                   replay_errors=len((result/"replay_errors.jsonl").read_text().splitlines()),
                   asset_sha256=assets, physical_accuracy_validated=False)
    write_json(output/"evaluation.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulation", type=Path, required=True, help="Repository simulation directory")
    parser.add_argument("--capture", type=Path, help="Recorded Gazebo image timestamps and Iris model poses")
    parser.add_argument("--output", type=Path, required=True, help="New or empty result directory")
    parser.add_argument("--pixel-noise-px", type=float, default=0., help="Seeded Gaussian pixel noise standard deviation")
    args = parser.parse_args()
    summary = run(args.simulation, args.output, capture_path=args.capture, pixel_noise_px=args.pixel_noise_px)
    print(json.dumps(summary, indent=2))
    if not summary["accepted_observations"] or summary["replay_errors"]:
        raise SystemExit("No usable replay or replay errors; inspect evaluation.json and result diagnostics.")


if __name__ == "__main__":
    main()
