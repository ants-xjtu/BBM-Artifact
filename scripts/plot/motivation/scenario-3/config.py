"""Bandwidth allocation granularity in Figure 6."""

from scripts.plot.common.fpga.config import ScenarioSpec
from .buffer import customize_2d1s_buffer, customize_buffer


SCENARIO = ScenarioSpec(
    name="granularity",
    bms=("dt-1d2s", "dt-2d1s", "dt", "route-admin"),
    max_time_s=240e-6,
    max_buffer_bytes=4 * 1024 * 1024,
    max_drops_kb=3000,
    attain_dram_bandwidth_bps=800e9,
    customizations={
        ("buffer", "dt-1d2s"): customize_buffer,
        ("buffer", "dt-2d1s"): customize_2d1s_buffer,
        ("buffer", "dt"): customize_buffer,
        ("buffer", "route-admin"): customize_buffer,
    },
)
