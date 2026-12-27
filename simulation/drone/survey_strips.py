"""Inside the dedicated Iris container only. Survey strips in local NED metres."""

import json
import os
import sys
import time
from pathlib import Path


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pattern", choices=("control", "dogleg", "overlap"), default="control"
    )
    pattern = parser.parse_args().pattern
    # Keep the field and console paths separate from simulator patterns.
    route = [(0, 3), (0, -74), (-18, -74), (-18, 0), (0, 0)]
    if pattern == "overlap":
        route = [
            (1, 4),
            (1, -76),
            (-18, -76),
            (-18, 4),
            (-10, 4),
            (-10, -76),
            (-2, -76),
            (-2, 4),
            (0, 0),
        ]
    if pattern == "dogleg":
        # Operator strip bounds in N,E. Cross both short ends and re-fly
        # the north strip from a second lateral offset. No tag feedback.
        route = [
            (1, 4),
            (1, -76),
            (-20, -76),
            (-20, -37),
            (-14, -56),
            (-14, -76),
            (-3, -76),
            (-3, 4),
            (0, 0),
        ]
    if (
        os.getenv("GZ_PARTITION") != "maritime_drone_sitl"
        or not Path("/tmp/drone-ready").is_file()
    ):
        raise RuntimeError("Run inside the dedicated ready Iris SITL container")
    sys.path.insert(0, "/opt/drone")
    from camera_check import aruco, cv2, frames, mavutil

    out = Path("/sim") / Path("/sim/latest-run.txt").read_text().strip()
    link = mavutil.mavlink_connection("tcp:127.0.0.1:5762")
    heartbeat = link.wait_heartbeat(timeout=15)
    if heartbeat is None or heartbeat.type != mavutil.mavlink.MAV_TYPE_QUADROTOR:
        raise RuntimeError("Expected the dedicated quadcopter simulation")
    link.mav.request_data_stream_send(1, 1, 0, 20, 1)
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    detect = (
        aruco.ArucoDetector(dictionary).detectMarkers
        if hasattr(aruco, "ArucoDetector")
        else lambda a: aruco.detectMarkers(a, dictionary)[0:3]
    )
    telemetry = (out / "telemetry.jsonl").open("x", buffering=1)
    images = (out / "images.jsonl").open("x", buffering=1)

    def receive():
        while m := link.recv_match():
            if m.get_type() == "STATUSTEXT":
                print(m.text, flush=True)
            if m.get_type() in (
                "LOCAL_POSITION_NED",
                "GLOBAL_POSITION_INT",
                "ATTITUDE",
            ):
                print(json.dumps(m.to_dict()), file=telemetry)

    def wait_for(check, seconds=45):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            receive()
            if check():
                return
            time.sleep(0.05)
        raise RuntimeError(str(link.messages.get("LOCAL_POSITION_NED")))

    if pattern != "control":
        # Wait for navigation to settle before requesting an ordinary arm.
        wait_for(
            lambda: (
                "LOCAL_POSITION_NED" in link.messages
                and link.messages["LOCAL_POSITION_NED"].time_boot_ms > 35000
            ),
            240,
        )
    link.set_mode("GUIDED")
    wait_for(lambda: link.flightmode == "GUIDED")
    try:
        link.arducopter_arm()
        wait_for(link.motors_armed)
        link.mav.command_long_send(1, 1, 22, 0, 0, 0, 0, 0, 0, 0, 4.5)
        wait_for(
            lambda: (
                "LOCAL_POSITION_NED" in link.messages
                and link.messages["LOCAL_POSITION_NED"].z < -4
            )
        )
        for north, east in route:
            print("strip end", north, east, flush=True)
            link.mav.set_position_target_local_ned_send(
                0, 1, 1, 1, 3576, north, east, -4.5, *([0] * 8)
            )
            last = 0
            for (s, ns), rgb in frames(180):
                receive()
                stamp = s * 10**9 + ns
                if stamp - last < 180000000:
                    continue
                last = stamp
                pos = link.messages["LOCAL_POSITION_NED"]
                corners, ids, _ = detect(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
                tags = (
                    {}
                    if ids is None
                    else {
                        int(i): c.reshape(4, 2).tolist()
                        for i, c in zip(ids.ravel(), corners)
                    }
                )
                if tags or pattern != "control":
                    cv2.imwrite(
                        str(out / f"{stamp}.png"), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
                    )
                print(
                    json.dumps(
                        {
                            "sim_ns": stamp,
                            "boot_ms": pos.time_boot_ms,
                            "tags": tags,
                            "shape": rgb.shape,
                        }
                    ),
                    file=images,
                )
                if (pos.x - north) ** 2 + (pos.y - east) ** 2 < 0.4:
                    break
            else:
                raise TimeoutError("strip")
    finally:
        link.set_mode("LAND")
        wait_for(lambda: not link.motors_armed(), 120)
        print("landed, disarmed")


if __name__ == "__main__":
    main()
