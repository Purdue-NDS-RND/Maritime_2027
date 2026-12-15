#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export HOST_UID=$(id -u) HOST_GID=$(id -g)
if [[ -f ${XAUTHORITY:-${HOME}/.Xauthority} ]]; then
    export DRONE_XAUTH="${XAUTHORITY:-${HOME}/.Xauthority}"
fi
compose_files=(-f drone/compose.yaml)
compose=(docker compose "${compose_files[@]}")
gui_command=(bash -ec '
    export HOME="/sim/$(cat /sim/latest-run.txt)/state"
    export XDG_RUNTIME_DIR="$HOME/runtime"
    exec gz sim -g
')

require_display() {
    if [[ -z ${DISPLAY:-} ]]; then
        echo 'Drone GUI requires a local X11 display.' >&2
        exit 1
    fi
}

validate_scene() {
    case "${DRONE_WIND:-calm}" in
        calm|steady|gusts) ;;
        *) echo 'DRONE_WIND must be calm, steady, or gusts.' >&2; exit 2 ;;
    esac
    case "${DRONE_DECK:-fixed}" in
        fixed|moving) ;;
        *) echo 'DRONE_DECK must be fixed or moving.' >&2; exit 2 ;;
    esac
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
        validate_scene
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
        require_display
        "${compose[@]}" exec -T -e DISPLAY="$DISPLAY" drone "${gui_command[@]}"
        ;;
    console)
        "${compose[@]}" exec drone bash -ec 'cd "/sim/$(cat /sim/latest-run.txt)"; exec mavproxy.py --master=tcp:127.0.0.1:5762 --logfile=mavlink.tlog'
        ;;
    camera)
        "${compose[@]}" exec -T drone python3 /opt/drone/camera_check.py "${@:2}"
        ;;
    precision|precision-gui)
        validate_scene
        if [[ $1 == precision-gui ]]; then
            require_display
        fi
        source scripts/select-gpu.sh
        configure_vehicle_graphics drone maritime-drone-sitl:latest
        mkdir -p logs/drone-precision
        evidence=$(mktemp -d "$PWD/logs/drone-precision/flight-XXXXXX")
        project="maritime-drone-precision-${evidence##*-}"
        compose=(docker compose -p "${project,,}" "${compose_files[@]}")
        trap '"${compose[@]}" down --remove-orphans' EXIT
        container=$("${compose[@]}" run --pull never -d -T \
            -e DRONE_PRECISION_FLIGHT=1 -v "$evidence:/sim" drone)
        echo "Precision flight logs: $evidence"
        for ((attempt = 0; attempt < 90; attempt++)); do
            health=$(docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' "$container")
            [[ $health == 'running healthy' ]] && break
            if [[ $health != running* || $attempt == 89 ]]; then
                docker logs "$container" >&2
                exit 1
            fi
            sleep 1
        done
        if [[ $1 == precision-gui ]]; then
            echo "Opening Gazebo for this flight. Viewer log: $evidence/gui.log"
            docker exec -e DISPLAY="$DISPLAY" "$container" "${gui_command[@]}" > "$evidence/gui.log" 2>&1 &
        fi
        docker exec "$container" python3 -u /opt/drone/precision_flight.py 2>&1 | tee "$evidence/flight.log"
        ;;
    *) printf 'Unknown drone action: %s\n' "$1" >&2; exit 2 ;;
esac
