#!/usr/bin/env bash
# Sourced after the simulator image is available; never used by build or down.
select_simulation_gpu() {
    local image=${1:-${SIM_IMAGE:-maritime-sim:latest}}
    local nvidia_compose=${2:-container/compose.nvidia.yaml}
    local requested=${SIM_GPU:-auto} probe
    case "$requested" in
        auto|mesa|nvidia) ;;
        *) echo 'ERROR: SIM_GPU must be auto, mesa, or nvidia.' >&2; return 2 ;;
    esac
    SIM_GPU_RESOLVED=mesa
    if [[ ${SOFTWARE_RENDERING:-0} == 1 ]]; then
        if [[ $requested == nvidia ]]; then
            echo 'ERROR: SIM_GPU=nvidia conflicts with SOFTWARE_RENDERING=1.' >&2
            return 2
        fi
        SIM_GPU_RESOLVED=software
        return
    fi
    [[ $requested != mesa ]] || return 0
    # A registered runtime is insufficient: OS upgrades can leave its Docker
    # entry behind while removing nvidia-container-runtime. Exercise it first.
    if [[ $requested == nvidia || -e /dev/nvidiactl ]]; then
        if probe=$(timeout 15 docker run --rm --runtime=nvidia \
            -e NVIDIA_VISIBLE_DEVICES=all -e NVIDIA_DRIVER_CAPABILITIES=utility \
            --entrypoint nvidia-smi "$image" -L 2>&1); then
            compose_files+=(-f "$nvidia_compose")
            SIM_GPU_RESOLVED=nvidia
        elif [[ $requested == nvidia ]]; then
            printf 'ERROR: NVIDIA container graphics is unavailable:\n%s\n' "$probe" >&2
            echo 'Install NVIDIA Container Toolkit, or select SIM_GPU=mesa.' >&2
            return 1
        else
            printf 'WARNING: NVIDIA GPU detected but its container runtime failed:\n%s\n' "$probe" >&2
            echo 'Using Mesa. See docs/PERFORMANCE.md to enable the discrete GPU.' >&2
        fi
    fi
}

configure_vehicle_graphics() {
    local directory=$1 image=$2 software=${SOFTWARE_RENDERING:-${LIBGL_ALWAYS_SOFTWARE:-0}}
    case "${software,,}" in
        1|true|yes|on) export SOFTWARE_RENDERING=1 ;;
        0|false|no|off|"") export SOFTWARE_RENDERING=0 ;;
        *) echo 'ERROR: SOFTWARE_RENDERING must be a boolean value.' >&2; return 2 ;;
    esac

    select_simulation_gpu "$image" "$directory/compose.nvidia.yaml" || return
    if [[ $SIM_GPU_RESOLVED == mesa ]]; then
        if [[ -d /dev/dri ]]; then
            VIDEO_GID=${VIDEO_GID:-$(getent group video | cut -d: -f3 || true)}
            RENDER_GID=${RENDER_GID:-$(getent group render | cut -d: -f3 || true)}
            export VIDEO_GID=${VIDEO_GID:-$HOST_GID}
            export RENDER_GID=${RENDER_GID:-$VIDEO_GID}
            compose_files+=(-f "$directory/compose.gpu.yaml")
            if [[ $VIDEO_GID != "$RENDER_GID" ]]; then
                compose_files+=(-f "$directory/compose.video-group.yaml")
            fi
        else
            echo 'WARNING: /dev/dri is unavailable. Using software rendering.' >&2
            SIM_GPU_RESOLVED=software
        fi
    fi

    export LIBGL_ALWAYS_SOFTWARE=0
    if [[ $SIM_GPU_RESOLVED == software ]]; then
        export LIBGL_ALWAYS_SOFTWARE=1
    fi
    echo "Graphics: $SIM_GPU_RESOLVED (requested ${SIM_GPU:-auto})"
}
