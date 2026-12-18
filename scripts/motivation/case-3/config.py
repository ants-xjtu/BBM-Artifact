"""Scenario 3 configuration for Figure 6."""

from .buffer import (
    customize_buffer_with_packet_drops,
    customize_route_admin_buffer,
)
from scripts.common.fpga.config import ScenarioSpec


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
