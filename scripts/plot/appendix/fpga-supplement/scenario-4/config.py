"""Supplementary plotting configuration for FPGA scenario 4."""


PORT_UTILIZATION_CONFIG = {
    "name": "reactive",
    "logdir": ".",
    "active_ports": (0, 1),
    "window_us": 160.0,
    "ticks_us": (0, 40, 80, 120, 160),
    "overlay_window_us": 160,
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (("bbm", "BBM"), ("dt", "DT"), ("dt-2d", "Early DT")),
}
