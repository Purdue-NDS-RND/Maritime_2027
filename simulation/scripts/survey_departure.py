"""Isolated planning screen, separate from physics acceptance and field routes."""

import argparse
import math
from pathlib import Path

import numpy as np
from survey_compare import SIM, cards, mock_inputs, read, review, write_json

from gcs.app.course_files import load_course
from gcs.app.run_builder import generate_run
from shared.geometry import to_gps, to_local


def screen(points, origin, normal, polygon, z, settle=1.0, early_turn=0.75):
    """All-yaw support including pitch/roll, an early pivot and the entire finish disk.

    The crossing leg must continue until the enclosing sphere clears. A vehicle
    that stays on this leg with fixed attitude clears monotonically. After that,
    linear segments attain their least signed distance at an endpoint.
    """
    n = np.asarray(normal, dtype=float)
    if (
        not np.all(np.isfinite(n))
        or not np.linalg.norm(n)
        or min(settle, early_turn, z) < 0
    ):
        raise ValueError("invalid gate or envelope")
    distances = (np.asarray(points) - origin) @ (n / np.linalg.norm(n))
    radius = max(math.hypot(x, y, z) for x, y in polygon)
    if not np.all(np.isfinite(distances)) or not math.isfinite(radius):
        raise ValueError("nonfinite route")
    crossings = np.flatnonzero((distances[:-1] <= 0) & (distances[1:] > 0))
    if len(crossings) != 1:
        return {"clear": False, "reason": "no unique forward crossing"}
    i = int(crossings[0]) + 1
    turn = min(distances[i:-1], default=distances[-1]) - radius - early_turn
    finish = distances[-1] - radius - settle
    return {
        "clear": bool(min(turn, finish) > 0),
        "turn_margin_m": float(turn),
        "settle_margin_m": float(finish),
        "radius_m": radius,
        "early_turn_m": early_turn,
        "first_exit_index": i,
    }


def inspect(m, draft, hull):
    ref = m["geographic_reference"]
    points = [to_local(x, ref) for x in [draft["start"], *draft["waypoints"]]]
    setup = draft["steps"][-1]["setup"]
    gate = setup["passages"][-1]
    objects = {x["id"]: np.array(to_local(x["centre"], ref)) for x in m["buoys"]}
    a, b = objects[gate["red"]], objects[gate["green"]]
    x, y = a - b
    n = np.array([y, -x])
    if n @ setup["direction"] < 0:
        n = -n
    return screen(
        points,
        (a + b) / 2,
        n,
        hull["polygon"],
        hull["max_abs_z_m"],
        draft["finish_radius_m"],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("footprint", type=Path)
    p.add_argument("--adjusted-overlap", action="store_true")
    p.add_argument("--screen-existing", action="store_true")
    p.add_argument(
        "--overlap", action="store_true", help="review a matched live Gate subset"
    )
    args = p.parse_args()
    root = args.root.resolve()
    if not root.is_relative_to((SIM / "logs").resolve()):
        p.error("ignored output required")
    hull = read(args.footprint)
    if args.screen_existing:
        for card in ("004-raw-slalom", "finish3-slalom", "finish4-slalom"):
            directory = root / "seed45" / card
            trials = list(candidates(directory, hull))
            write_json(directory / "departure-grid.json", trials)
            print(card, sum(t["valid"] and t["clear"] for t in trials))
        return
    trials = [
        ("built-in", "rendered", "fallback", "gate", None),
        ("built-in", "001", "fallback", "channel", None),
        ("seed45", "004", "fallback", "slalom", None),
        ("seed45", "004", "raw", "slalom", (-1.25, -58)),
        ("seed45", "004", "raw", "slalom", (-4, -57)),
        ("seed45", "004", "raw", "slalom", (1.5, -57)),
        ("seed93", "013", "adjusted", "gate", (-12, 7)),
    ]
    if args.overlap:
        trials = [
            ("built-in", "overlap", name, "gate", None)
            for name in ("raw", "plane", "hybrid")
        ]
    if args.adjusted_overlap:
        trials = [("built-in", "overlap", "adjusted", "gate", None)]
    for index, (layout, case, method, task, end) in enumerate(trials):
        name = f"{case}-{method}-{task}" if not end else f"finish{index}-{task}"
        out = root / layout / name
        _, roles, props = mock_inputs(root, layout)
        if args.adjusted_overlap:
            assisted = root / "assisted/overlap"
            (assisted / "raw").mkdir(parents=True)
            fit = read(root / "distance/overlap-hybrid.json")
            if (
                fit["report"] != read(root / "live/results/overlap/hybrid/report.json")
                or not fit["applied"]
            ):
                raise ValueError("distance fit missing or unrelated")
            write_json(assisted / "raw/fit.json", fit)
            write_json(
                assisted / "raw/operator.json",
                read(root / "live/results/overlap/hybrid/operator.json"),
            )
            course, m = review(assisted, "adjusted", roles, props)
        elif args.overlap:
            course, m = review(root / "live/results" / case, method, roles, props)
        elif method in ("raw", "adjusted"):
            source = root / layout / f"{case}-{method}-{task}" / "survey.json"
            course = read(source)
            m = load_course(source.read_text())["map"]
        else:
            course, m = review(root / "results" / case, method, roles, props)
        run = cards(layout)[task]
        if end:
            run["steps"][0]["setup"]["finish"] = to_gps(*end, m["geographic_reference"])
        out.mkdir()
        write_json(out / "survey.json", course)
        result = generate_run(m, run)
        write_json(out / "generation.json", result)
        check = (
            inspect(m, result["draft"], hull)
            if result["success"] and task != "channel"
            else result["diagnostics"]
        )
        write_json(out / "screen.json", check)
        print(name, result["success"], check, flush=True)


def candidates(directory, hull):
    """Screen straight departures in review, never inject waypoints into a mission."""
    from copy import deepcopy

    from shared.run_builder import validate_run

    m = load_course((directory / "survey.json").read_text())["map"]
    draft = read(directory / "generation.json")["draft"]
    ref = m["geographic_reference"]
    gate = draft["steps"][-1]["setup"]["passages"][-1]
    objects = {x["id"]: np.array(to_local(x["centre"], ref)) for x in m["buoys"]}
    a, b = objects[gate["red"]], objects[gate["green"]]
    centre = (a + b) / 2
    check = inspect(m, draft, hull)
    yield dict(kind="as_generated", valid=validate_run(m, draft)["valid"], **check)
    index = check["first_exit_index"] - 1
    for offset in (-0.3, 0, 0.3):
        for angle in (-15, 0, 15):
            for distance in (1.6, 2.0, 2.5):
                direction = np.array(
                    [math.sin(math.radians(angle)), -math.cos(math.radians(angle))]
                )
                pivot = centre + [offset, 0]
                run = deepcopy(draft)
                waypoints = run["waypoints"]
                waypoints[index : index + 2] = [
                    to_gps(*(pivot + d * direction), ref) for d in (-2, distance)
                ]
                run["blocks"][0]["waypoint_end"] = len(waypoints)
                run["route_sections"] = [
                    {
                        "leg": i,
                        "instance_id": "slalom",
                        "kind": "task",
                        "start": start,
                        "end": end,
                    }
                    for i, (start, end) in enumerate(
                        zip([run["start"], *waypoints], waypoints)
                    )
                ]
                verdict = validate_run(m, run)
                yield dict(
                    kind="candidate",
                    angle_deg=angle,
                    offset_east_m=offset,
                    departure_m=distance,
                    valid=verdict["valid"],
                    errors=verdict["errors"],
                    **inspect(m, run, hull),
                )


if __name__ == "__main__":
    main()
