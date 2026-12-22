"""Supplementary plotting configuration for FPGA scenario 3."""


PORT_UTILIZATION_CONFIG = {
    "name": "granularity",
    "logdir": ".",
    "active_ports": (0, 1, 2),
    "window_us": 240.0,
    "ticks_us": (0, 60, 120, 180, 240),
    "overlay_window_us": 240,
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (("bbm", "BBM"), ("dt", "DT (3Q)"),
                ("dt-1d2s", "1Q $\\to$ DRAM"),
                ("dt-2d1s", "2Q $\\to$ DRAM"), ("route-admin", "1:3 split")),
}

QUEUE_OCCUPANCY_CONFIG = {
    "name": "granularity",
    "logdir": "bbm",
    "ports": (0, 1, 2),
    "window_us": 240.0,
    "ticks_us": (0, 60, 120, 180, 240),
    "skip_first_color": True,
}
