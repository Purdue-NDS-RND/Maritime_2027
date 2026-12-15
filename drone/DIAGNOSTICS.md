# Perception diagnostics dashboard

Run the dashboard in a separate terminal from the repository root. Set
`RUN` to the run directory used by your capture or replay, for example
`RUN=simulation/logs/perception/joint-test-01`. Give it the
output directories of active tests, or explicit files. It watches
`source_checks.jsonl`, `reports.jsonl`, `diagnostics.jsonl` and
`replay_errors.jsonl` directly under each run directory. A directory may appear
after the dashboard starts. Reinstall the editable package for the
`perception_diagnostics` entry point, or use the module directly.

```bash
uv run --no-project --python .venv/bin/python python -m \
  maritime_perception.diagnostic_dashboard "$RUN/source-check" "$RUN/replay"
```

During the joint camera and MAVROS capture, run the read-only ROS checker while
the camera, MAVROS and bag recorder are running. Use its output path in the
dashboard. Adjust the duration to cover the part of the run you want to watch.

```bash
uv run --no-project --python .venv-ros/bin/python python -m \
  maritime_perception.adapters.hardware_source_check --ros --duration-s 180 \
  --output "$RUN/source-check"
```

Press **/** to filter by words such as `clock`, `tf_static_republished`,
`pose_not_bracketed` or a frame or topic ID. Press **s** to cycle minimum
severity, **↑/↓** to select a row, **End** to return to the newest row and **q**
to quit. The terminal retains the last 2,000 diagnostic rows. For a plain
snapshot or a continuous text stream, use `--plain` or `--plain --follow`.

```bash
uv run --no-project --python .venv/bin/python python -m \
  maritime_perception.diagnostic_dashboard "$RUN/replay" --plain --follow \
  --level warning --kind pose --kind clock
```

For Student B's raw adapter, pass a finished JSON report explicitly, for
example `"$DECODED/reset-bag-pose.json"`. Reset events show their bag receive
time. Deliberate adapter checks appear as information. A rejected
`--query-ns` lookup appears as an error.

Hardware warnings report observations such as missing time-sync evidence,
an FCU disconnect or a backward header. A camera companion can be unmatched
temporarily. Compare live counts with the completed bag audit. Replay uses
the report publication time and shows the state epoch in the details.
Early rejects may carry only a source or arrival clock, or a line number.
The dashboard labels the time base and preserves the reason. Explanations
suggest checks based on that evidence. An asynchronous admission reject can
also appear in a raycast report, so counts refer to diagnostic rows.
The viewer only needs access to the files.
