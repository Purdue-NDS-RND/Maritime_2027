#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$PROJECT_DIR"

build_mode=if-missing
action=up
interactive=1

usage() {
    cat <<'EOF'
Usage: make run|build|rebuild|down

Internal form: scripts/run.sh [--build|--build-only|--rebuild-only|--down|--non-interactive|--help]

  no option       Start the simulation, building the image if absent
  --build         Rebuild the image, then start the simulation
  --build-only    Build the image without starting the simulation
  --rebuild-only  Force a clean image rebuild without starting
  --down          Stop and remove this project's container
  --non-interactive Start with environment/defaults without the setup menu

Defaults: calm water, cameras off, fixed competition course.
In a terminal, starting without WORLD or SCENARIO opens a quick setup menu.
Explicit WORLD/SCENARIO selections and redirected input/output skip the menu.

Environment:
  SCENARIO=one|gate|multi|repeated_red|slalom|competition  Launch a Gazebo buoy scenario (default competition)
  BUOY_SEED=<integer>      Deterministically randomize the selected scenario
  COURSE_SEED=<integer>    Rotate/deform the full competition course reproducibly
  COURSE_VARIATION=mild|moderate|strong  Layout variation (default moderate)
  COURSE_ROTATION_DEG=<degrees> Optional fixed rotation, otherwise seeded 0..360
  BOAT_MODEL=single|dual   Select forward or -45/+45 degree camera boat
  WATER=calm|normal|harsh  Override water independently (default calm)
  SIM_GPU=auto|nvidia|mesa Prefer working NVIDIA graphics, or select a renderer
  SIM_IMAGE=<tag>         Runtime/build image (default maritime-sim:latest)
  CAMERAS=on|off         Explicitly enable/disable scenario cameras (default off)
  MAVLINK_STREAMRATE=4|10|20 Telemetry stream rate in Hz (default 4)
  CAMERA_FPS=15           RGB-D capture rate in simulation Hz (8..60; 30 supported)
  STACK_STARTUP_TIMEOUT=180 Bounded readiness timeout per service (seconds)
EOF
}

case "${1:-}" in
    "") ;;
    --build) build_mode=always ;;
    --build-only) build_mode=always; action=build ;;
    --rebuild-only) build_mode=no-cache; action=build ;;
    --down) action=down ;;
    --non-interactive) interactive=0 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "ERROR: unknown option: $1" >&2; usage >&2; exit 2 ;;
esac

if [[ $action == up && $interactive == 1 && -t 0 && -t 1 && -z ${WORLD:-} && -z ${SCENARIO:-} ]]; then
    source "$PROJECT_DIR/scripts/run-menu.sh"
    configure_simulation
fi

# Resolve once for both terminal and unattended launches. Explicit worlds remain supported.
if [[ -z ${WORLD:-} && -z ${SCENARIO:-} ]]; then
    export SCENARIO=competition
fi
export WATER=${WATER:-calm}
export CAMERAS=${CAMERAS:-${BOAT_MODEL:+on}}
export CAMERAS=${CAMERAS:-off}
printf 'Resolved launch: image=%s water=%s cameras=%s scenario=%s world=%s boat=%s seed=%s camera_fps=%s telemetry_hz=%s gpu=%s\n' \
    "${SIM_IMAGE:-maritime-sim:latest}" "$WATER" "$CAMERAS" "${SCENARIO:-none}" "${WORLD:-generated}" \
    "${BOAT_MODEL:-single}" "${BUOY_SEED:-fixed}" "${CAMERA_FPS:-15}" "${MAVLINK_STREAMRATE:-4}" "${SIM_GPU:-auto}"

if [[ $(uname -s) != Linux ]]; then
    echo "ERROR: this project requires native Linux for host networking and X11 forwarding." >&2
    exit 1
fi
if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker Engine is not installed." >&2
    exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
    echo "ERROR: the Docker Compose plugin is unavailable." >&2
    exit 1
fi
if ! docker info >/dev/null 2>&1; then
    cat >&2 <<EOF
ERROR: Docker is installed but this user cannot reach the daemon.
Add ${USER:-your-user} to the docker group, then log out and back in:
  sudo usermod -aG docker "${USER:-your-user}"
EOF
    exit 1
fi

export HOST_UID=${HOST_UID:-$(id -u)}
export HOST_GID=${HOST_GID:-$(id -g)}
export VIDEO_GID=${VIDEO_GID:-$(getent group video | cut -d: -f3 || true)}
export RENDER_GID=${RENDER_GID:-$(getent group render | cut -d: -f3 || true)}
VIDEO_GID=${VIDEO_GID:-$HOST_GID}
RENDER_GID=${RENDER_GID:-$HOST_GID}
export VIDEO_GID RENDER_GID
export SIM_IMAGE=${SIM_IMAGE:-maritime-sim:latest}

compose_files=(-f container/compose.yaml)
if [[ -d /dev/dri ]]; then
    compose_files+=(-f container/compose.gpu.yaml)
fi
if [[ $action == down ]]; then
    docker compose "${compose_files[@]}" down --remove-orphans
    # Remove only the exact temporary credential file recorded by this project.
    if [[ -f logs/active-xauth.path ]]; then
        recorded_xauth=$(cat logs/active-xauth.path)
        case "$recorded_xauth" in
            /tmp/ardupilot-blueboat-xauth.*|/run/user/"$HOST_UID"/ardupilot-blueboat-xauth.*)
                rm -f -- "$recorded_xauth" ;;
        esac
        rm -f logs/active-xauth.path
    fi
    exit 0
fi

# A second launcher must not replace a live scenario or its display credentials.
# The lock also covers rendering/build preparation, which writes shared inputs.
# --down remains independent so it can stop an existing launcher.
mkdir -p logs
if ! command -v flock >/dev/null 2>&1; then
    echo "ERROR: flock is required to protect the simulation launch lifecycle." >&2
    exit 1
fi
exec 9>logs/.launcher.lock
if ! flock -n 9; then
    echo "ERROR: another simulation launcher owns this project; use make down before starting a new run." >&2
    exit 1
fi
if [[ $action == up ]] && docker ps --format '{{.Names}}' | grep -q '^maritime-rover-sitl-rover-'; then
    echo "ERROR: Wild Thumper is using the simulator ports; stop the other simulator before boat startup." >&2
    exit 1
fi
for existing_container in ardupilot-blueboat-sim; do
    if docker container inspect "$existing_container" >/dev/null 2>&1; then
        echo "ERROR: existing project container $existing_container would be replaced; use make down first." >&2
        exit 1
    fi
done

case "${BOAT_MODEL:-single}" in
    single|dual) ;;
    *) echo 'ERROR: BOAT_MODEL must be single or dual.' >&2; exit 2 ;;
esac
if [[ -n ${BOAT_MODEL:-} ]]; then
    export CAMERA_ENABLED=1
fi
export CAMERA_FPS=${CAMERA_FPS:-15}
export MAVLINK_STREAMRATE=${MAVLINK_STREAMRATE:-4}
case "$MAVLINK_STREAMRATE" in
    4|10|20) ;;
    *) echo "ERROR: MAVLINK_STREAMRATE must be 4, 10, or 20 Hz." >&2; exit 2 ;;
esac
python3 - "$CAMERA_FPS" <<'PY'
import sys
try:
    rate = float(sys.argv[1])
    assert 8 <= rate <= 60
except (ValueError, AssertionError):
    raise SystemExit('ERROR: CAMERA_FPS must be finite and between 8 and 60.')
PY
case "${CAMERAS:-off}" in
    on|off) ;;
    *) echo 'ERROR: CAMERAS must be on or off.' >&2; exit 2 ;;
esac
if [[ ${CAMERAS:-off} == off && -n ${BOAT_MODEL:-} ]]; then
    echo 'ERROR: CAMERAS=off cannot select a camera BOAT_MODEL.' >&2
    exit 2
fi
scenario=${SCENARIO:-}
case "${WATER:-}" in
    ''|calm|normal|harsh) ;;
    *) echo 'ERROR: WATER must be calm, normal, or harsh.' >&2; exit 2 ;;
esac
if [[ -n $scenario && -n ${WORLD:-} ]]; then
    echo "ERROR: SCENARIO and WORLD are mutually exclusive." >&2
    exit 2
fi
if [[ -n ${BUOY_SEED:-} && ! ${BUOY_SEED} =~ ^-?[0-9]+$ ]]; then
    echo "ERROR: BUOY_SEED must be an integer." >&2
    exit 2
fi
if [[ -n ${BUOY_SEED:-} && -z $scenario ]]; then
    echo "ERROR: BUOY_SEED requires SCENARIO." >&2
    exit 2
fi
if [[ -n ${COURSE_SEED:-} ]]; then
    [[ $scenario == competition && ${COURSE_SEED} =~ ^-?[0-9]+$ && -z ${BUOY_SEED:-} ]] || {
        echo 'ERROR: COURSE_SEED requires SCENARIO=competition, an integer seed, and no BUOY_SEED.' >&2; exit 2;
    }
    case "${COURSE_VARIATION:-moderate}" in
        mild|moderate|strong) ;;
        *) echo 'ERROR: COURSE_VARIATION must be mild, moderate, or strong.' >&2; exit 2 ;;
    esac
elif [[ -n ${COURSE_VARIATION:-}${COURSE_ROTATION_DEG:-} ]]; then
    echo 'ERROR: COURSE_VARIATION/COURSE_ROTATION_DEG require COURSE_SEED.' >&2; exit 2
fi

if [[ -n $scenario ]]; then
    case "$scenario" in
        one|gate|multi|repeated_red|slalom|competition) ;;
        *) echo "ERROR: SCENARIO must be one, gate, multi, repeated_red, slalom, or competition." >&2; exit 2 ;;
    esac
    mkdir -p logs/generated-worlds
    render_args=(
        --scenario "scenarios/$scenario.json"
        --base-world worlds/blueboat_rgbd_base.sdf
        --output-world logs/generated-worlds/active.sdf
        --manifest logs/generated-worlds/active.manifest.json
        --boat-model "${BOAT_MODEL:-single}"
        --cameras "${CAMERAS:-off}"
    )
    if [[ -n ${BUOY_SEED:-} ]]; then
        render_args+=(--seed "$BUOY_SEED")
    fi
    if [[ -n ${COURSE_SEED:-} ]]; then
        render_args+=(--course-seed "$COURSE_SEED" --variation "${COURSE_VARIATION:-moderate}")
        [[ -z ${COURSE_ROTATION_DEG:-} ]] || render_args+=(--rotation-deg "$COURSE_ROTATION_DEG")
        printf 'Random course: seed=%s variation=%s rotation=%s\n' "$COURSE_SEED" "${COURSE_VARIATION:-moderate}" "${COURSE_ROTATION_DEG:-seeded}"
    fi
    python3 scripts/render_scenario.py "${render_args[@]}"
    export WORLD=active.sdf CAMERA_ENABLED=1
    [[ ${CAMERAS:-off} != off ]] || export CAMERA_ENABLED=0
else
    mkdir -p logs/generated-worlds
    selected_world=${WORLD:-blueboat_waves.sdf}
    if [[ $selected_world == blueboat_rgbd_base.sdf || -n ${BOAT_MODEL:-} ]]; then
        export CAMERA_ENABLED=1
    else
        export CAMERA_ENABLED=0
    fi
fi

if [[ -n ${BOAT_MODEL:-} ]]; then
    boat_source="worlds/${WORLD:-blueboat_waves.sdf}"
    [[ -z $scenario ]] || boat_source=logs/generated-worlds/active.sdf
    python3 scripts/render_boat.py --source "$boat_source" --output logs/generated-worlds/boat.sdf --boat-model "$BOAT_MODEL"
    export WORLD=boat.sdf
fi

if [[ -n ${WATER:-} ]]; then
    water_source="worlds/${WORLD:-blueboat_waves.sdf}"
    [[ -z $scenario ]] || water_source=logs/generated-worlds/active.sdf
    [[ -z ${BOAT_MODEL:-} ]] || water_source=logs/generated-worlds/boat.sdf
    water_args=(--source "$water_source" --output logs/generated-worlds/water.sdf --water "$WATER"
                --metadata logs/generated-worlds/water.json)
    python3 scripts/render_water.py "${water_args[@]}"
    export WORLD=water.sdf
fi

camera_model_dir=blueboat_rgbd
[[ ${BOAT_MODEL:-single} != dual ]] || camera_model_dir=blueboat_dual_rgbd
case $build_mode in
    no-cache)
        echo "Rebuilding $SIM_IMAGE without cache..."
        ../scripts/with-build-provenance.sh docker compose "${compose_files[@]}" build --no-cache
        ;;
    always)
        echo "Rebuilding $SIM_IMAGE..."
        ../scripts/with-build-provenance.sh docker compose "${compose_files[@]}" build
        ;;
    if-missing)
        need_build=0
        if ! docker image inspect "$SIM_IMAGE" >/dev/null 2>&1; then
            need_build=1
        elif [[ $CAMERA_ENABLED == 1 ]] && ! docker run --rm --entrypoint test "$SIM_IMAGE" -f "/opt/boat_sim/models/$camera_model_dir/model.sdf"; then
            need_build=1
        fi
        if [[ $need_build == 1 ]]; then
            echo "Building required simulator images (the first build can take several minutes)..."
            ../scripts/with-build-provenance.sh docker compose "${compose_files[@]}" build
        else
            echo "Reusing existing images"
        fi
        ;;
esac

if [[ $action == build ]]; then
    exit 0
fi

if [[ -z ${DISPLAY:-} ]]; then
    echo "ERROR: DISPLAY is empty. Run from the logged-in Linux desktop session." >&2
    exit 1
fi
if ! command -v xauth >/dev/null 2>&1; then
    echo "ERROR: xauth is required. Install it with: sudo apt install xauth" >&2
    exit 1
fi
if [[ ! -d /tmp/.X11-unix ]]; then
    echo "ERROR: /tmp/.X11-unix is unavailable; X11/Xwayland cannot be forwarded." >&2
    exit 1
fi

software=${SOFTWARE_RENDERING:-0}
case "${software,,}" in
    1|true|yes|on)
        export SOFTWARE_RENDERING=1 LIBGL_ALWAYS_SOFTWARE=1
        ;;
    0|false|no|off|"")
        export SOFTWARE_RENDERING=0 LIBGL_ALWAYS_SOFTWARE=0
        if [[ ! -d /dev/dri ]]; then
            echo "ERROR: /dev/dri is unavailable. Retry with SOFTWARE_RENDERING=1 make run" >&2
            exit 1
        fi
        ;;
    *) echo "ERROR: SOFTWARE_RENDERING must be a boolean value." >&2; exit 2 ;;
esac

source "$PROJECT_DIR/scripts/select-gpu.sh"
select_simulation_gpu

mkdir -p logs
if [[ ! -w logs ]]; then
    echo "ERROR: $PROJECT_DIR/logs is not writable by UID $HOST_UID." >&2
    exit 1
fi

runtime_dir=${XDG_RUNTIME_DIR:-/tmp}
XAUTH_FILE=$(mktemp "$runtime_dir/ardupilot-blueboat-xauth.XXXXXX")
export XAUTH_FILE
printf '%s\n' "$XAUTH_FILE" > logs/active-xauth.path
container_started=0
log_pid=
export RUN_ID=$(date -u +%Y%m%dT%H%M%S)-$$
startup_timeout=${STACK_STARTUP_TIMEOUT:-180}
if [[ ! $startup_timeout =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: STACK_STARTUP_TIMEOUT must be a positive integer." >&2
    rm -f -- "$XAUTH_FILE" logs/active-xauth.path
    exit 2
fi
cleanup() {
    status=$?
    trap - EXIT INT TERM
    if [[ $container_started == 1 ]]; then
        docker compose "${compose_files[@]}" down --remove-orphans || true
    fi
    if [[ -n $log_pid ]]; then
        kill "$log_pid" 2>/dev/null || true
        wait "$log_pid" 2>/dev/null || true
    fi
    rm -f -- "$XAUTH_FILE" logs/active-xauth.path
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cookie=$(xauth nlist "$DISPLAY" 2>/dev/null || true)
if [[ -z $cookie ]]; then
    echo "ERROR: no Xauthority cookie exists for DISPLAY=$DISPLAY." >&2
    exit 1
fi
printf '%s\n' "$cookie" | sed -e 's/^..../ffff/' | xauth -f "$XAUTH_FILE" nmerge -
chmod 0600 "$XAUTH_FILE"

display_number=${DISPLAY##*:}
display_number=${display_number%%.*}
if [[ ! -S /tmp/.X11-unix/X${display_number} ]]; then
    echo "ERROR: DISPLAY=$DISPLAY does not match /tmp/.X11-unix/X${display_number}." >&2
    exit 1
fi

echo "Host IDs: uid=$HOST_UID gid=$HOST_GID video_gid=$VIDEO_GID render_gid=$RENDER_GID"
echo "Boat model: ${BOAT_MODEL:-single}"
echo "Graphics: $SIM_GPU_RESOLVED (requested ${SIM_GPU:-auto})"
echo "World: ${WORLD:-blueboat_waves.sdf}; scenario: ${scenario:-none}; display: $DISPLAY"
echo "MAVLink: ${MAVLINK_QGC:-udp:127.0.0.1:14550} (QGC), ${MAVLINK_API:-udp:127.0.0.1:14551} (student API)"
echo "MAVLink stream rate: $MAVLINK_STREAMRATE Hz"
if pgrep -f '[Q]GroundControl' >/dev/null 2>&1; then
    echo "QGroundControl is running and should auto-connect on UDP 14550."
else
    echo "Start /home/ppatel/Applications/QGroundControl-v5.1.4-x86_64.AppImage to use the ground station."
fi

# Save the resolved configuration and immutable scenario copy for this run.
# Simulation startup launches no perception, navigation, or mission processes.
export RUN_CONFIG_SHA256=recording
run_dir="logs/runs/$RUN_ID"
mkdir -p "$run_dir"
docker compose "${compose_files[@]}" config > "$run_dir/compose.yaml"
export RUN_CONFIG_SHA256=$(sha256sum "$run_dir/compose.yaml" | cut -d ' ' -f1)
if [[ -n $scenario && -f logs/generated-worlds/active.manifest.json ]]; then
    cp logs/generated-worlds/active.manifest.json "$run_dir/scenario.manifest.json"
fi
if [[ -n ${WATER:-} ]]; then
    cp logs/generated-worlds/water.json "$run_dir/water.json"
fi
git rev-parse HEAD > "$run_dir/source-commit.txt"
git diff --binary HEAD > "$run_dir/source.patch"
git status --porcelain=v1 > "$run_dir/source-status.txt"
git -C .. ls-files -z --cached --others --exclude-standard |
    while IFS= read -r -d '' source_path; do
        # Tracked files can be deleted in an uncommitted working tree.
        if [[ -e ../$source_path || -L ../$source_path ]]; then
            printf '%s\0' "$source_path"
        fi
    done | tar -C .. --null -T - -czf "$PROJECT_DIR/$run_dir/source.tar.gz"
docker image inspect "$SIM_IMAGE" > "$run_dir/image.json"
printf 'run_id=%s\nconfiguration_sha256=%s\napplication_state=not_started\n' \
    "$RUN_ID" "$RUN_CONFIG_SHA256" > "$run_dir/identity.txt"

capture_failure() {
    echo "ERROR: $*; readiness and process evidence: $run_dir/failure.log" >&2
    docker compose "${compose_files[@]}" ps -a > "$run_dir/failure.log" 2>&1 || true
    docker compose "${compose_files[@]}" logs --tail=150 >> "$run_dir/failure.log" 2>&1 || true
    cat "$run_dir/failure.log" >&2
    return 1
}

wait_service() {
    local service=$1 category=$2 container=$3
    local deadline=$((SECONDS + startup_timeout))
    local state health prior
    while ((SECONDS < deadline)); do
        for prior in "${required_containers[@]}"; do
            state=$(docker inspect -f '{{.State.Status}}' "$prior" 2>/dev/null || true)
            if [[ $state != running ]]; then
                capture_failure "$category: preceding required service $prior exited"
                return 1
            fi
        done
        state=$(docker inspect -f '{{.State.Status}}' "$container" 2>/dev/null || true)
        health=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$container" 2>/dev/null || true)
        [[ $state == running && $health == healthy ]] && return 0
        if [[ $state == exited || $state == dead ]]; then
            capture_failure "$category: $service exited during startup"
            return 1
        fi
        sleep 2
    done
    capture_failure "$category: $service readiness timed out after ${startup_timeout}s"
}

required_containers=()
container_started=1
docker compose "${compose_files[@]}" up -d --no-deps --remove-orphans simulator
wait_service simulator gazebo_vehicle_sitl ardupilot-blueboat-sim
required_containers=(ardupilot-blueboat-sim)
echo "Simulator startup passed. Run: $RUN_ID"
docker compose "${compose_files[@]}" logs -f > "$run_dir/services.log" 2>&1 &
log_pid=$!
# Compose dependencies gate startup only. Continue supervising required services
# so a child exit or sustained semantic health failure terminates the whole run.
while true; do
    for container in "${required_containers[@]}"; do
        state=$(docker inspect -f '{{.State.Status}}' "$container" 2>/dev/null || true)
        health=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$container" 2>/dev/null || true)
        if [[ $state != running || $health == unhealthy ]]; then
            capture_failure "required service $container failed: process=$state readiness=$health"
            exit 1
        fi
    done
    sleep 2
done
