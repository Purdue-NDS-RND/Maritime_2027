#!/usr/bin/env bash
# Run from repo root. At most three isolated bridge networks, each with its own
# simulator, GCS, ROS boat, filesystem, UDP namespace and Gazebo partition.
set -Eeuo pipefail
root=${1:?supply a prepared simulation/logs directory}
jobs=${JOBS:-1}
[[ $jobs =~ ^[123]$ ]] || exit 2
mkdir -p "$root/motion"
run_survey_case() {
    local port=$1 layout=$2 variant=$3 task=$4 water=$5
    local out="$root/motion/$layout-$variant-$task"
    local -a options=()
    [[ ! -e $out ]] || { echo "Existing case: $out"; return; }
    if [[ $variant != ideal ]]; then options+=(--synthetic-fixture); fi
    if [[ $layout != seed45 || $task == slalom ]]; then options+=(--manual-start); fi
    if [[ $task == channel && $layout != seed45 ]]; then options+=(--spawn-at-start); fi
    echo "Starting $out on $water"
    uv run --no-project --python .venv/bin/python python simulation/scripts/survey_runner.py execute \
        --parallel-isolated --streamrate 10 --port "$port" --scenario "$root/$layout/scenario.json" \
        --case "$root/$layout/$variant-$task" --output "$out" --water "$water" \
        "${options[@]}" >"$root/$port.log" 2>&1 || echo "Inspect $root/$port.log"
}
while read -r port layout variant task water; do
    [[ -z $port ]] && continue
    while (( $(jobs -pr | wc -l) >= jobs )); do wait -n || true; done
    run_survey_case "$port" "$layout" "$variant" "$task" "$water" &
done < "${2:-simulation/scripts/survey_series.txt}"
wait
