"""Reactive queue migration in Figure 7."""

from scripts.plot.common.fpga.config import ScenarioSpec
from .buffer import customize_2d_buffer, customize_dt_buffer


SCENARIO = ScenarioSpec(
    name="reactive",
    bms=("dt", "dt-2d"),
    max_time_s=160e-6,
    max_buffer_bytes=3 * 1024 * 1024,
    max_drops_kb=1000,
    customizations={
        ("buffer", "dt"): customize_dt_buffer,
        ("buffer", "dt-2d"): customize_2d_buffer,
    },
)
