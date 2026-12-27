"""Visual-only waterline test in an isolated Gazebo process. No FCU or motion."""

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

SHAPES = [
    (-2.0, -2.5, "red"),
    (-2.0, -1.8, "red"),
    (0.5, 0.0, "lime"),
    (2.0, 3.0, "red"),
    (3.0, -4.0, "lime"),
]


def world(directory):
    source = Path(__file__).resolve().parent
    tree = ET.parse(source / "flat_course.sdf")
    scene = tree.find("world")
    scene.remove(scene.find("include"))
    # Opaque level plane hides the lower half of the spheres, exactly z=0.
    for item in ("ambient", "diffuse"):
        scene.find(".//visual/material/" + item).text = ".04 .13 .27 1"
    camera = ET.SubElement(scene, "model", name="bench")
    ET.SubElement(camera, "static").text = "true"
    ET.SubElement(camera, "pose").text = "0 0 4.5 0 0 0"
    link = ET.SubElement(camera, "link", name="base_link")
    link.append(ET.parse(source / "down_camera.sdf").getroot())
    for i, (x, y, color) in enumerate(SHAPES):
        rgb = "0.95 0.02 0.02 1" if color == "red" else "0.02 0.95 0.02 1"
        scene.append(
            ET.fromstring(f"""<model name="float_{i}"><static>true</static>
          <pose>{x} {y} 0 0 0 0</pose><link name="shell"><visual name="body">
          <geometry><sphere><radius>.24</radius></sphere></geometry>
          <material><ambient>{rgb}</ambient><diffuse>{rgb}</diffuse></material>
          </visual></link></model>""")
        )
    directory.mkdir(parents=True, exist_ok=False)
    tree.write(directory / "fixture.sdf")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(
        (Path(__file__).resolve().parents[1] / "logs").resolve()
    ):
        parser.error("only simulation/logs output")
    world(args.output)
