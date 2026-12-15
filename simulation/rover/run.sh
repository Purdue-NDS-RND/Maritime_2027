#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export HOST_UID=$(id -u) HOST_GID=$(id -g)
export ROVER_RUN_DIR="$PWD/logs/rover-sitl"
compose_files=(-f rover/compose.yaml)
compose=(docker compose "${compose_files[@]}")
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
    down) "${compose[@]}" down ;;
    logs) "${compose[@]}" logs -f ;;
    run)
        mkdir -p logs
        exec 9>logs/.launcher.lock
        flock -n 9 || { echo 'ERROR: another simulator launcher is active' >&2; exit 1; }
        # Never stop or attach to an existing simulator. Consumers on 14550/14551
        # are allowed; competing producers and JSON physics ports are not.
        if docker ps --format '{{.Names}}' | grep -Eq 'ardupilot-blueboat-sim|maritime-rover-sitl'; then
            echo 'ERROR: simulator already running; stop it explicitly first' >&2; exit 1
        fi
        if pgrep -x ardurover >/dev/null || pgrep -f '[s]im_vehicle.py' >/dev/null || pgrep -f '[m]avproxy.py' >/dev/null; then
            echo 'ERROR: existing SITL/MAVProxy process; stop it explicitly first' >&2; exit 1
        fi
        mkdir -p "$ROVER_RUN_DIR"
        export ROVER_RUN_DIR=$(mktemp -d "$ROVER_RUN_DIR/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
        printf '%s\n' "$ROVER_RUN_DIR" > logs/rover-sitl/latest-run.txt
        xauth_file=${XAUTHORITY:-$HOME/.Xauthority}
        if [[ -f $xauth_file ]]; then export ROVER_XAUTH=$xauth_file; fi
        source scripts/select-gpu.sh
        configure_vehicle_graphics rover maritime-rover-sitl:latest
        compose=(docker compose "${compose_files[@]}")
        "${compose[@]}" up -d --no-build
        container=$("${compose[@]}" ps -q rover)
        for _ in {1..125}; do
            health=$(docker inspect --format '{{.State.Health.Status}}' "$container")
            if [[ $health == healthy ]]; then
                echo "Rover ready: advancing Gazebo physics, ground-rover heartbeat and fresh GPS. Logs: $ROVER_RUN_DIR"
                exit 0
            fi
            state=$(docker inspect --format '{{.State.Status}}' "$container")
            [[ $state == running ]] || { "${compose[@]}" logs; exit 1; }
            sleep 1
        done
        echo "ERROR: rover readiness timed out; logs: $ROVER_RUN_DIR" >&2
        "${compose[@]}" down
        exit 1
        ;;
    smoke) "${compose[@]}" exec -T rover python3 /opt/rover/lifecycle.py ;;
    *) echo "unknown rover action: $1" >&2; exit 2 ;;
esac
