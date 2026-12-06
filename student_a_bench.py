"""Record the Student A checkerboard run from the Maritime repository root."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

CAMERA_TOPICS = (
    "/camera/image_rect",
    "/camera/camera_info",
    "/camera/frame_metadata",
)
CONFIG = Path("drone/maritime_perception/config")
TARGETS = {
    "A": [0, 0],
    "B": [125, 0],
    "C": [125, 175],
}


def run_python(module, *args, **kwargs):
    subprocess.run([sys.executable, "-m", module, *map(str, args)], check=True, **kwargs)


def stop_recorder(recorder):
    if recorder.poll() is None:
        recorder.send_signal(signal.SIGINT)
        try:
            return recorder.wait(timeout=20)
        except subprocess.TimeoutExpired:
            recorder.terminate()
            try:
                recorder.wait(timeout=5)
            except subprocess.TimeoutExpired:
                recorder.kill()
                recorder.wait()
            raise RuntimeError("Recorder did not finalize after SIGINT. Inspect recorder.log.")
    return recorder.returncode


def capture(output, duration, focus, height_mm):
    config = CONFIG / "imx519_bench.json"
    qos = CONFIG / "rosbag_qos.yaml"
    if not config.is_file() or not qos.is_file():
        raise RuntimeError("Run from the Maritime_2027 repository root.")
    if not shutil.which("ros2"):
        raise RuntimeError("Source your Jetson's ROS 2 setup.bash first.")
    import gi  # noqa: F401
    import rclpy  # noqa: F401

    git_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    output.mkdir(parents=True, exist_ok=False)
    board_reference = {
        "square_size_mm": 25,
        "lens_height_above_board_mm": height_mm,
        "datum": "Printed board face; A is origin; +X toward B; +Y from B toward C",
        "target_xy_mm": TARGETS,
        "focus_note": focus,
        "git_commit": git_sha,
    }
    (output / "bench_reference.json").write_text(json.dumps(board_reference, indent=2) + "\n")

    bag = output / "camera-bag"
    with (output / "recorder.log").open("x") as log:
        recorder = subprocess.Popen([
            "ros2", "bag", "record", "-s", "sqlite3", "-o", str(bag),
            "--qos-profile-overrides-path", str(qos), *CAMERA_TOPICS,
        ], stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            time.sleep(2)
            if recorder.poll() is not None:
                raise RuntimeError(f"Recorder exited at startup. See {output / 'recorder.log'}.")
            print(f"Recording for {duration:g} seconds. Keep the camera and board still.", flush=True)
            run_python("maritime_perception.adapters.image_grabber",
                       "--config", config, "--ros", "--duration-s", duration,
                       "--output", output / "camera-capture")
            time.sleep(1)
            if recorder.poll() is not None:
                raise RuntimeError(f"Recorder exited during capture. See {output / 'recorder.log'}.")
        finally:
            recorder_status = stop_recorder(recorder)

    if recorder_status not in (0, 130, -signal.SIGINT) or not (bag / "metadata.yaml").is_file():
        raise RuntimeError(f"Bag did not finalize cleanly. See {output / 'recorder.log'}.")
    with (output / "bag-info.txt").open("x") as info:
        subprocess.run(["ros2", "bag", "info", str(bag)], stdout=info, check=True)
    audit = output / "camera-audit.json"
    with (output / "audit.log").open("x") as log:
        run_python("maritime_perception.adapters.rosbag_audit",
                   "--bag", bag, "--profile", "builtin:mavros_imx519",
                   "--export-camera", output / "camera-export", "--output", audit,
                   stdout=log, stderr=subprocess.STDOUT)

    report = json.loads(audit.read_text())
    for topic in CAMERA_TOPICS:
        details = report["topics"].get(topic, {})
        rate = details.get("mean_received_hz")
        rate_label = f"{rate:.2f} Hz" if rate is not None else "rate unavailable"
        print(f"{topic}: {details.get('count', 0)} messages ({rate_label})")
    print(f"Metadata without image: {report['camera']['metadata_without_image_count']}")
    return output / "camera-export"


def make_picker(export):
    frames = []
    for row in (export / "frames.jsonl").read_text().splitlines():
        frame = json.loads(row)
        image = export / frame["image_file"]
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        if digest != frame["image_sha256"]:
            raise RuntimeError(f"Image checksum mismatch: {image}")
        frames.append({key: frame[key] for key in ("id", "image_file", "image_sha256")})
    if not frames:
        raise RuntimeError("No matched camera frames exported. Review camera-audit.json and recorder.log.")

    page = export / "pick-pixels.html"
    data = json.dumps(frames).replace("<", "\\u003c")
    page.write_text(HTML.replace("__FRAME_DATA__", data), encoding="utf-8")
    print(f"{len(frames)} matched frames. Open {page.resolve()}")
    print(f"Save pixels.csv alongside it in {export.resolve()}.")


HTML = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Student A checkerboard labels</title>
<style>
body { font: 16px system-ui; margin: 24px; color: #16263b; }
select, button { font: inherit; margin: 0 8px 8px 0; }
canvas { max-width: 100%; height: auto; display: block; cursor: crosshair; }
</style>
<h1>Checkerboard pixel labels</h1>
<p>Pick a frame and target, then click its exact checkerboard intersection.
Hide markers before clicking the same target three times to estimate repeatability.
Save the CSV before closing this page.</p>
<label>Frame <select id="frame"></select></label>
<label>Target <select id="target"><option>A</option><option>B</option><option>C</option></select></label>
<label><input id="markers" type="checkbox" checked> Show markers</label>
<button id="undo" type="button">Undo last click for target</button>
<button id="save" type="button">Download pixels.csv</button>
<p id="status" role="status"></p>
<canvas id="view"></canvas>
<script>
const frames = __FRAME_DATA__;
const labels = new Map();
const frame = document.querySelector("#frame");
const target = document.querySelector("#target");
const markers = document.querySelector("#markers");
const view = document.querySelector("#view");
const status = document.querySelector("#status");
const context = view.getContext("2d");
const current = () => frames[Number(frame.value)];
const targetKey = (id) => JSON.stringify([current().id, id]);
let image;
let ready = false;

frames.forEach((item, index) => frame.add(new Option(
    (index + 1) + " · " + item.id, index
)));

function redraw() {
    context.drawImage(image, 0, 0);
    if (markers.checked) {
        for (const [id, color] of [["A", "#ff5757"], ["B", "#ffd43b"], ["C", "#49a6ff"]]) {
            for (const [u, v] of labels.get(targetKey(id)) ?? []) {
                context.fillStyle = color;
                context.fillRect(u - 4, v - 1, 9, 3);
                context.fillRect(u - 1, v - 4, 3, 9);
            }
        }
    }
    const count = (labels.get(targetKey(target.value)) ?? []).length;
    status.textContent = image.naturalWidth + " × " + image.naturalHeight
        + " · " + count + " clicks for this target · " + labels.size + " labeled frame/target pairs";
}

function loadFrame() {
    ready = false;
    status.textContent = "Loading frame";
    const next = new Image();
    image = next;
    next.onload = () => {
        if (image !== next) return;
        view.width = next.naturalWidth;
        view.height = next.naturalHeight;
        ready = true;
        redraw();
    };
    next.onerror = () => {
        if (image === next) status.textContent = "Image unavailable. Keep this file in camera-export beside images/.";
    };
    next.src = current().image_file;
}

frame.onchange = loadFrame;
target.onchange = () => { if (ready) redraw(); };
markers.onchange = () => { if (ready) redraw(); };
view.onclick = (event) => {
    if (!ready) return;
    const bounds = view.getBoundingClientRect();
    const pixel = (position, start, span, size) => Math.max(
        0, Math.min(size - 1, (position - start) * size / span - 0.5)
    );
    const pick = [
        pixel(event.clientX, bounds.left, bounds.width, view.width),
        pixel(event.clientY, bounds.top, bounds.height, view.height)
    ];
    const key = targetKey(target.value);
    labels.set(key, [...(labels.get(key) ?? []), pick]);
    redraw();
};

document.querySelector("#undo").onclick = () => {
    const key = targetKey(target.value);
    const clicks = labels.get(key);
    if (clicks?.length > 1) clicks.pop();
    else labels.delete(key);
    if (ready) redraw();
};

function stats(values) {
    const mean = values.reduce((total, value) => total + value, 0) / values.length;
    const sum = values.reduce((total, value) => total + (value - mean) ** 2, 0);
    const sigma = values.length >= 3 ? Math.sqrt(sum / (values.length - 1)).toFixed(2) : "";
    return [mean.toFixed(2), sigma];
}

document.querySelector("#save").onclick = () => {
    if (!labels.size) {
        status.textContent = "Add a target click before downloading.";
        return;
    }
    const rows = [["frame_id","image_file","image_sha256","target_id","u_px","v_px",
        "sigma_u_px","sigma_v_px","point_definition","notes"]];
    for (const item of frames) {
        for (const id of ["A", "B", "C"]) {
            const clicks = labels.get(JSON.stringify([item.id, id]));
            if (!clicks) continue;
            const [u, sigmaU] = stats(clicks.map((point) => point[0]));
            const [v, sigmaV] = stats(clicks.map((point) => point[1]));
            const notes = clicks.map((point) => point.map((value) => value.toFixed(2)).join("/")).join(" | ");
            rows.push([item.id, item.image_file, item.image_sha256, id, u, v,
                sigmaU, sigmaV, "Marked checkerboard intersection " + id, "Clicks (u/v): " + notes]);
        }
    }
    const quote = (value) => '"' + String(value).replaceAll('"', '""') + '"';
    const csv = rows.map((row) => row.map(quote).join(",")).join("\\r\\n") + "\\r\\n";
    const url = URL.createObjectURL(new Blob([csv], {type: "text/csv;charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "pixels.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
};
loadFrame();
</script>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="New capture directory")
    mode.add_argument("--picker-only", type=Path, metavar="CAMERA_EXPORT", help="Reuse an existing export")
    parser.add_argument("--duration", type=float, default=30, help="Capture duration in seconds")
    parser.add_argument("--focus", default="Focus setting not supplied", help="Recorded focus/lock setting")
    parser.add_argument("--height-mm", type=float, default=700.0875, help="Vertical lens height above the board face in mm")
    args = parser.parse_args()
    if not 0 < args.duration < float("inf") or not 0 < args.height_mm < float("inf"):
        parser.error("duration and height must be finite and positive")

    if args.picker_only:
        make_picker(args.picker_only)
        return

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or Path("simulation/logs/perception") / f"student-a-{stamp}"
    print(f"Run directory: {output.resolve()}", flush=True)
    make_picker(capture(output, args.duration, args.focus, args.height_mm))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ImportError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Student A run stopped: {error}") from error
