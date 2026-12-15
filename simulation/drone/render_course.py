"""Build the Iris survey scene from the existing competition coordinates."""

import argparse
import csv
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import cv2
from cv2 import aruco

from competition_scene import render_objects


ASSETS = Path(__file__).resolve().parent
DICTIONARY = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
COURSE_MARKER_SIDE_M = 0.48
TAKEOFF_PLATFORM_SIDE_M = 0.6096
DROP_MARKER_SIDE_M = 1.2
SURFACE_OFFSET_M = 0.002
DECK_HEIGHT_M = 0.16


def add_marker_visual(link, marker_id, height, size, *, north=0, quiet_zone=True):
    if hasattr(aruco, "generateImageMarker"):
        tag = aruco.generateImageMarker(DICTIONARY, marker_id, 384)
    else:
        tag = aruco.drawMarker(DICTIONARY, marker_id, 384)
    # Free-standing tags have a one-cell white margin. The takeoff platform
    # supplies the white background for both tags drawn on it.
    if quiet_zone:
        tag = cv2.copyMakeBorder(tag, 64, 64, 64, 64, cv2.BORDER_CONSTANT, value=255)
    filename = f"aruco_{marker_id:02d}.png"
    if not cv2.imwrite(str(ASSETS / filename), cv2.cvtColor(tag, cv2.COLOR_GRAY2BGR)):
        raise RuntimeError(f"Could not write {filename}")

    # Lift the visual off its supporting surface to avoid z-fighting.
    link.append(ET.fromstring(f"""
      <visual name="aruco_{marker_id:02d}">
        <pose>0 {north} {height + SURFACE_OFFSET_M} 0 0 0</pose>
        <cast_shadows>false</cast_shadows>
        <geometry><plane><normal>0 0 1</normal><size>{size} {size}</size></plane></geometry>
        <material>
          <ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse>
          <pbr><metal>
            <albedo_map>{ASSETS / filename}</albedo_map>
            <metalness>0</metalness><roughness>1</roughness>
          </metal></pbr>
        </material>
      </visual>
    """))


def add_ground_marker(world, marker_id, source_name, x, y, size):
    model = ET.SubElement(world, "model", name=f"aruco_{marker_id:02d}")
    ET.SubElement(model, "static").text = "true"
    ET.SubElement(model, "pose").text = f"{x} {y} 0 0 0 0"
    link = ET.SubElement(model, "link", name="marker")
    add_marker_visual(link, marker_id, 0, size)
    return marker_id, source_name, x, y, size * 0.75, SURFACE_OFFSET_M


def add_takeoff_platform(world):
    size = TAKEOFF_PLATFORM_SIDE_M
    model = ET.SubElement(world, "model", name="takeoff_platform")
    ET.SubElement(model, "static").text = "true"
    link = ET.SubElement(model, "link", name="platform")
    link.append(ET.fromstring(f"""
      <visual name="white_pad">
        <pose>0 0 {SURFACE_OFFSET_M} 0 0 0</pose>
        <cast_shadows>false</cast_shadows>
        <geometry><plane><normal>0 0 1</normal><size>{size} {size}</size></plane></geometry>
        <material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse></material>
      </visual>
    """))
    rows = []
    # Measure each tag's top edge from the platform's north edge.
    for marker_id, name, tag_size, top in (
        (0, "takeoff", 0.30, 0.05),
        (1, "takeoff_small", 0.10, 0.40),
    ):
        north = round(size / 2 - top - tag_size / 2, 4)
        add_marker_visual(link, marker_id, SURFACE_OFFSET_M, tag_size, north=north, quiet_zone=False)
        rows.append((marker_id, name, 0, north, tag_size, 2 * SURFACE_OFFSET_M))
    return rows


def add_drop_target_ring(link, height, radius):
    # Use one flat annular mesh so the tag and the dark pad stay visible inside it.
    segments = 64
    outer_radius = radius - 0.05
    inner_radius = outer_radius - 0.18
    mesh_path = ASSETS / "drop_target_ring.obj"
    with mesh_path.open("w") as mesh:
        mesh.write("vn 0 0 1\n")
        for segment in range(segments):
            angle = math.tau * segment / segments
            for edge in (outer_radius, inner_radius):
                mesh.write(f"v {edge * math.cos(angle)} {edge * math.sin(angle)} 0\n")
        for segment in range(segments):
            outer = 2 * segment + 1
            next_outer = 2 * ((segment + 1) % segments) + 1
            mesh.write(f"f {outer}//1 {next_outer}//1 {outer + 1}//1\n")
            mesh.write(f"f {next_outer}//1 {next_outer + 1}//1 {outer + 1}//1\n")

    link.append(ET.fromstring(f"""
      <visual name="drop_target_ring">
        <pose>0 0 {height + SURFACE_OFFSET_M} 0 0 0</pose>
        <cast_shadows>false</cast_shadows>
        <geometry><mesh><uri>{mesh_path}</uri></mesh></geometry>
        <material>
          <ambient>1 0.55 0.02 1</ambient>
          <diffuse>1 0.55 0.02 1</diffuse>
        </material>
      </visual>
    """))


def make_moving_deck(world):
    model = world.find("model[@name='takeoff_platform']")
    model.find("static").text = "false"
    model.find("link").append(ET.fromstring("""
      <collision name="deck_surface">
        <pose>0 0 -0.06 0 0 0</pose>
        <geometry><box><size>1.1 1.3 0.12</size></box></geometry>
      </collision>
    """))
    model.find("link").append(ET.fromstring(f"""
      <visual name="deck_hull">
        <pose>0 0 {-DECK_HEIGHT_M / 2} 0 0 0</pose>
        <geometry><box><size>1.1 1.3 {DECK_HEIGHT_M}</size></box></geometry>
        <material><ambient>0.04 0.19 0.36 1</ambient><diffuse>0.04 0.19 0.36 1</diffuse></material>
      </visual>
    """))
    model.append(ET.fromstring(f"<pose>0 0 {DECK_HEIGHT_M} 0 0 0</pose>"))
    model.append(ET.fromstring("""
      <joint name="drift" type="prismatic">
        <parent>world</parent><child>platform</child>
        <axis><xyz>1 0 0</xyz><limit><lower>-0.1</lower><upper>1.3</upper></limit></axis>
      </joint>
    """))
    model.append(ET.fromstring("""
      <plugin filename="gz-sim-joint-controller-system"
              name="gz::sim::systems::JointController">
        <joint_name>drift</joint_name>
        <topic>/iris/deck/drift_velocity</topic>
      </plugin>
    """))
    # Raise the Iris spawn by the deck height and preserve its heading.
    spawn = world.find("include[name='iris']/pose")
    coords = spawn.text.split()
    coords[2] = f"{float(coords[2]) + DECK_HEIGHT_M:.3f}"
    spawn.text = " ".join(coords)


def write_worlds(tree, world, stem):
    ET.indent(tree)
    tree.write(ASSETS / f"{stem}.sdf", encoding="utf-8", xml_declaration=True)

    wind = ET.SubElement(world, "wind")
    velocity = ET.SubElement(wind, "linear_velocity")
    velocity.text = "4 0 0"
    plugin = ET.SubElement(world, "plugin", {
        "filename": "gz-sim-wind-effects-system", "name": "gz::sim::systems::WindEffects",
    })
    # Gazebo Harmonic squares the scalar shorthand. An explicit constant
    # field gives the intended force coefficient directly.
    force_scale = ET.SubElement(plugin, "force_approximation_scaling_factor")
    ET.SubElement(force_scale, "k").text = "0.12"
    ET.SubElement(force_scale, "px").text = "0 0 0 1"
    magnitude = ET.SubElement(ET.SubElement(plugin, "horizontal"), "magnitude")
    ET.SubElement(magnitude, "time_for_rise").text = "0.5"
    ET.indent(tree)
    tree.write(ASSETS / f"{stem}_steady.sdf", encoding="utf-8", xml_declaration=True)

    # Vary the 6 m/s wind by 50 percent on an eight-second cycle.
    velocity.text = "6 0 0"
    gust = ET.SubElement(magnitude, "sin")
    ET.SubElement(gust, "amplitude_percent").text = "0.5"
    ET.SubElement(gust, "period").text = "8"
    ET.indent(tree)
    tree.write(ASSETS / f"{stem}_gusts.sdf", encoding="utf-8", xml_declaration=True)
    world.remove(wind)
    world.remove(plugin)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iris_sdf", type=Path)
    args = parser.parse_args()

    tree = ET.parse(ASSETS / "flat_course.sdf")
    world = tree.find("world")
    course = json.loads((ASSETS / "competition.json").read_text())
    props = render_objects(world, course, [])
    towers = [prop for prop in props if prop["kind"] == "detector"]
    target = next(prop for prop in props if prop["name"] == "launch_target")
    first_buoy_id = 2 + len(course["buoys"]) + len(towers)
    if first_buoy_id >= 50:
        raise SystemExit("Takeoff, buoy, tower and drop target markers must fit in DICT_4X4_50")
    takeoff, small_takeoff = add_takeoff_platform(world)
    rows = [takeoff]
    for buoy_index, buoy in enumerate(course["buoys"], start=1):
        # ID 1 belongs to the physical takeoff layout. Move only the first buoy.
        marker_id = first_buoy_id if buoy_index == 1 else buoy_index
        pose = buoy["pose"]
        rows.append(add_ground_marker(
            world, marker_id, buoy["name"], pose["x"], pose["y"], COURSE_MARKER_SIDE_M
        ))
    for marker_id, tower in enumerate(towers, start=len(rows)):
        name = tower["gazebo_model_name"]
        link = world.find(f"model[@name='{name}']/link[@name='base_link']")
        width, depth, height = tower["size_m"]
        size = min(COURSE_MARKER_SIDE_M, width, depth)
        add_marker_visual(link, marker_id, height, size)
        pose = tower["model_pose"]
        rows.append((marker_id, name, pose["x"], pose["y"], size * 0.75,
                     pose["z"] + height + SURFACE_OFFSET_M))

    # Number the target after the towers.
    target_name = target["gazebo_model_name"]
    target_link = world.find(f"model[@name='{target_name}']/link[@name='base_link']")
    target_height = target["height_m"]
    target_pose = target["model_pose"]
    target_id = len(rows)
    add_marker_visual(target_link, target_id, target_height, DROP_MARKER_SIDE_M)
    add_drop_target_ring(target_link, target_height, target["radius_m"])
    rows.append((target_id, target_name, target_pose["x"], target_pose["y"],
                 DROP_MARKER_SIDE_M * 0.75, target_pose["z"] + target_height + SURFACE_OFFSET_M))
    rows.append(small_takeoff)

    write_worlds(tree, world, "iris_competition")
    make_moving_deck(world)
    write_worlds(tree, world, "iris_competition_deck")
    for filename, deck_height in (("markers.csv", 0), ("markers_deck.csv", DECK_HEIGHT_M)):
        with (ASSETS / filename).open("w", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("id", "source_name", "east_m", "north_m", "tag_side_m", "up_m"))
            for marker_id, name, east, north, width, height in sorted(rows):
                altitude = height + deck_height if name in ("takeoff", "takeoff_small") else height
                writer.writerow((marker_id, name, east, north, width, altitude))
    origin = world.find("spherical_coordinates")
    (ASSETS / "sitl-home.txt").write_text(",".join(
        origin.findtext(field) for field in ("latitude_deg", "longitude_deg", "elevation", "heading_deg")
    ) + "\n")

    iris = ET.parse(args.iris_sdf)
    body = iris.find("./model/link[@name='base_link']")
    if body is None or body.find("sensor[@name='down_camera']") is not None:
        raise SystemExit("Expected an unmodified Iris base_link")
    ET.SubElement(body, "enable_wind").text = "true"
    body.append(ET.parse(ASSETS / "down_camera.sdf").getroot())
    iris.write(args.iris_sdf, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
