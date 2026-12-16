"""Scenario 3 configuration for Figures 6, 12, 31 and 34."""

from scripts.fpga.granularity.buffer import (
    customize_buffer_with_packet_drops,
    customize_route_admin_buffer,
)
from scripts.fpga.common.config import ScenarioSpec

MEMORIES = ("sram", "dram")
FLOW_WRITE_BIN_US = 5
ACTIVE_QUEUES = (0, 1, 2)
FLOW_SPECS = ((0, "Flow 1"), (1, "Flow 2"), (2, "Flow 3"))
FLOW_WRITE_LABEL_TIME_US = 97.5
FLOW_WRITE_DISPLAY_START_US = 80.0
FLOW_WRITE_DISPLAY_END_US = 120.0
FLOW_WRITE_TIME_TICKS_US = (80, 90, 100, 110, 120)
WINDOW_US = 240.0
TIME_TICKS_US = (0, 60, 120, 180, 240)


SCENARIO = ScenarioSpec(
    name="granularity",
    bms=("dt-1d2s", "dt-2d1s", "dt", "route-admin", "bbm"),
    max_time_s=240e-6,
    max_buffer_bytes=4 * 1024 * 1024,
    max_drops_kb=3000,
    attain_dram_bandwidth_bps=800e9,
    bm_display_names={
        "dt-1d2s": r"One queue $\to$ DRAM",
        "dt-2d1s": r"Two queues $\to$ DRAM",
        "dt": r"Three queues $\to$ DRAM",
        "route-admin": "Route-admin",
        "bbm": "BBM",
    },
    customizations={
        ("buffer", "dt-1d2s"): customize_buffer_with_packet_drops,
        ("buffer", "dt-2d1s"): customize_buffer_with_packet_drops,
        ("buffer", "dt"): customize_buffer_with_packet_drops,
        ("buffer", "route-admin"): customize_route_admin_buffer,
        ("buffer", "bbm"): customize_buffer_with_packet_drops,
    },
)

PORT_UTILIZATION_CONFIG = {
    "name": "granularity",
    "logdir": ".",
    "active_ports": (0, 1, 2),
    "window_us": 240.0,
    "ticks_us": (0, 60, 120, 180, 240),
    "overlay_window_us": 240,
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (('bbm', 'BBM'), ('dt', 'DT (3Q)'), ('dt-1d2s', '1Q $\\to$ DRAM'), ('dt-2d1s', '2Q $\\to$ DRAM'), ('route-admin', '1:3 split')),
}

QUEUE_OCCUPANCY_CONFIG = {
    "name": "granularity",
    "logdir": "bbm",
    "ports": ACTIVE_QUEUES,
    "window_us": WINDOW_US,
    "ticks_us": TIME_TICKS_US,
    "skip_first_color": True,
}
