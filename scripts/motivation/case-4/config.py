"""Configuration for the reactive scenario."""

from .buffer import customize_buffer
from .buffer import customize_dt_buffer
from .buffer import customize_proactive_buffer
from scripts.common.fpga.config import ScenarioSpec


SCENARIO = ScenarioSpec(
    name="reactive",
    bms=("dt", "dt-2d", "bbm"),
    max_time_s=160e-6,
    max_buffer_bytes=2 * 1024 * 1024,
    max_drops_kb=1000,
    customizations={
        ("buffer", "dt"): customize_dt_buffer,
        ("buffer", "dt-2d"): customize_proactive_buffer,
        ("buffer", "bbm"): customize_buffer,
    },
)
