"""Configuration and customization selection for the pathological scenario."""

from .bandwidth import customize_dt_bandwidth
from .bandwidth import customize_2d2s_bandwidth
from .buffer import customize_dt_buffer
from .buffer import customize_2d2s_buffer
from scripts.common.fpga.config import ScenarioSpec


SCENARIO = ScenarioSpec(
    name="pathological",
    bms=("dt", "dt-2d2s", "bbm"),
    max_time_s=100e-6,
    max_buffer_bytes=2 * 1024 * 1024,
    max_drops_kb=750,
    customizations={
        ("buffer", "dt"): customize_dt_buffer,
        ("buffer", "dt-2d2s"): customize_2d2s_buffer,
        ("bandwidth", "dt"): customize_dt_bandwidth,
        ("bandwidth", "dt-2d2s"): customize_2d2s_bandwidth,
    },
)
