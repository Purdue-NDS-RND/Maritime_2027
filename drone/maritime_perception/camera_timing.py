"""Camera clock conversion for the IMX519 GPIO LED bench recording."""
from .validation import Unavailable, timestamp


IMX519_LED_BENCH = "imx519_gpio_led_bench"
IMX519_LED_CORRECTION_NS = -68_261_182
IMX519_LED_CONTROLS = {
    "adapter": "argus", "sensor_id": 0, "sensor_mode": 1, "publish_hz": 5.0,
    "shutter_speed": 1000.0, "exposure_us": 0.0, "exposure_min_us": 0.0,
    "exposure_max_us": 0.0, "rectify": True,
}


def gpio_led_bench_stamp(frame, pipeline_base_time_ns):
    """Estimate exposure in host UTC using the frame's recorded clock samples."""
    session = frame.get("capture_session_id")
    if (not isinstance(session, str) or not session
            or frame.get("clock_id") != "gstreamer_" + session
            or frame.get("stamp_semantics") != "gstreamer_running_time_unverified"
            or frame.get("synthetic") is not False):
        raise Unavailable("gpio_led_bench_capture_required")

    controls = frame.get("requested_controls")
    if (not isinstance(controls, dict)
            or any(controls.get(key) != value for key, value in IMX519_LED_CONTROLS.items())
            or frame.get("negotiated_size") != [3840, 2160]
            or frame.get("negotiated_fps") != "17/1"
            or frame.get("input_image_size") != [1280, 720]
            or frame.get("image_domain") != "rectified"):
        raise Unavailable("gpio_led_bench_camera_mode_mismatch")

    base = timestamp(frame.get("pipeline_base_time_ns"))
    if base != pipeline_base_time_ns:
        raise Unavailable("gpio_led_bench_pipeline_base_time_changed")
    low, high = frame.get("gst_minus_host_low_ns"), frame.get("gst_minus_host_high_ns")
    if type(low) is not int or type(high) is not int or low > high:
        raise Unavailable("gpio_led_bench_clock_bracket_unavailable")

    gst_stamp = base + timestamp(frame["stamp_ns"])
    exposure_mono = timestamp(gst_stamp - (low + high)//2 + IMX519_LED_CORRECTION_NS)
    arrival_mono = timestamp(frame.get("arrival_monotonic_ns"))
    if exposure_mono > arrival_mono:
        raise Unavailable("gpio_led_bench_exposure_after_arrival")

    # New captures bracket the wall clock read. Archived captures paired the
    # two reads in sequence. This anchor converts epochs without replacing PTS.
    anchor_mono = timestamp(frame.get("arrival_monotonic_before_ns", arrival_mono))
    if anchor_mono > arrival_mono:
        raise Unavailable("gpio_led_bench_utc_bracket_invalid")
    anchor_mono = (anchor_mono + arrival_mono)//2
    return timestamp(timestamp(frame.get("arrival_unix_ns")) + exposure_mono - anchor_mono)
