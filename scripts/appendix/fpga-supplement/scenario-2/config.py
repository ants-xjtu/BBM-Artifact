"""Supplementary plotting configuration for FPGA scenario 2."""


PORT_UTILIZATION_CONFIG = {
    "name": "differentiation",
    "logdir": ".",
    "active_ports": (0, 1),
    "window_us": 307.2,
    "ticks_us": (0, 75, 150, 225, 300),
    "overlay_window_us": {0: 250, 1: 300},
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (("bbm", "BBM"), ("dt", "BM1"),
                ("small_dram", "BM2"), ("large_dram", "BM3")),
}
