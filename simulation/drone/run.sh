#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export HOST_UID=$(id -u) HOST_GID=$(id -g)
if [[ -f ${XAUTHORITY:-${HOME}/.Xauthority} ]]; then
    export DRONE_XAUTH="${XAUTHORITY:-${HOME}/.Xauthority}"
fi
compose_files=(-f drone/compose.yaml)
compose=(docker compose "${compose_files[@]}")
raycast_image=maritime-iris-raycast:local

raycast() {
    local directory=$1
    shift
    printf 'Raycast files: %s\n' "$directory"
    docker run --rm --pull never --network none --user "$HOST_UID:$HOST_GID" \
        -e HOME=/tmp -e UV_NO_CACHE=1 \
        -v "$PWD:/simulation:ro" -v "$directory:/data" --entrypoint uv "$raycast_image" \
        run --no-project --python /opt/perception-venv/bin/python python \
        -m perception_synthetic.iris_course --simulation /simulation \
        --output /data/raycast --pixel-noise-px "${PIXEL_NOISE_PX:-0}" "$@"
}

case "${1:-run}" in
    build)
        export MARITIME_SOURCE_REVISION=$(git rev-parse HEAD)
        export MARITIME_SOURCE_BRANCH=$(git branch --show-current)
        export MARITIME_SOURCE_DIRTY=false
        if [[ -n $(git status --porcelain --untracked-files=normal) ]]; then
            export MARITIME_SOURCE_DIRTY=true
        fi
        "${compose[@]}" build
        ;;
    validate) "${compose[@]}" config --quiet ;;
    run)
        source scripts/select-gpu.sh
        configure_vehicle_graphics drone maritime-drone-sitl:latest
        mkdir -p logs/drone-sitl
        docker compose "${compose_files[@]}" up -d --no-build --pull never --wait --wait-timeout 90
        printf 'Drone ready. MAVLink TCP 127.0.0.1:%s. Run logs: logs/drone-sitl/%s\n' \
            "${DRONE_MAVLINK_PORT:-5764}" "$(<logs/drone-sitl/latest-run.txt)"
        ;;
    down) "${compose[@]}" down ;;
    logs) "${compose[@]}" logs -f ;;
    gui)
        if [[ -z ${DISPLAY:-} ]]; then
            echo 'Drone GUI requires a local X11 display.' >&2
            exit 1
        fi
        "${compose[@]}" exec -T -e DISPLAY="$DISPLAY" drone bash -ec '
            export HOME="/sim/$(cat /sim/latest-run.txt)/state"
            export XDG_RUNTIME_DIR="$HOME/runtime"
            exec gz sim -g
        '
        ;;
    console)
        "${compose[@]}" exec drone bash -ec 'cd "/sim/$(cat /sim/latest-run.txt)"; exec mavproxy.py --master=tcp:127.0.0.1:5762 --logfile=mavlink.tlog'
        ;;
    camera)
        "${compose[@]}" exec -T drone python3 /opt/drone/camera_check.py "${@:2}"
        ;;
    raycast-build)
        docker build -f ../drone/container/Dockerfile -t "$raycast_image" ../drone
        ;;
    raycast-demo)
        mkdir -p logs/drone-sitl
        run_dir=$(mktemp -d "$PWD/logs/drone-sitl/raycast-demo-XXXXXX")
        raycast "$run_dir"
        ;;
    raycast-live)
        docker image inspect "$raycast_image" >/dev/null
        run_name=$(<logs/drone-sitl/latest-run.txt)
        if [[ ! $run_name =~ ^[0-9]{8}T[0-9]{6}Z-[[:alnum:]]{6}$ ]]; then
            echo 'Invalid simulator run name. Start with make drone-run.' >&2
            exit 1
        fi
        run_dir=$(mktemp -d "$PWD/logs/drone-sitl/$run_name/raycast-live-XXXXXX")
        "${compose[@]}" exec -T drone python3 /opt/drone/record_raycast.py \
            --frames "${RAYCAST_FRAMES:-30}" --timeout "${RAYCAST_TIMEOUT:-30}" > "$run_dir/capture.json"
        raycast "$run_dir" --capture /data/capture.json
        ;;
    *) printf 'Unknown drone action: %s\n' "$1" >&2; exit 2 ;;
esac
