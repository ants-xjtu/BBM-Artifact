"""Supplementary plotting configuration for FPGA scenario 1."""


PORT_UTILIZATION_CONFIG = {
    "name": "pathological",
    "logdir": ".",
    "active_ports": (0, 1, 2, 3),
    "window_us": 102.4,
    "ticks_us": (0, 25, 50, 75, 100),
    "overlay_window_us": 100,
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (("bbm", "BBM"), ("dt", "DT"), ("dt-2d2s", r"2Q $\to$ DRAM")),
}

QUEUE_OCCUPANCY_CONFIG = {
    "name": "pathological",
    "logdir": "bbm",
    "ports": (0, 1, 2, 3),
    "window_us": 100,
    "ticks_us": (0, 25, 50, 75, 100),
}
