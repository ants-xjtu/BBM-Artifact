"""Pathological traffic in Figures 3 and 4."""

from scripts.plot.common.fpga.config import ScenarioSpec
from . import bandwidth, buffer


SCENARIO = ScenarioSpec(
    name="pathological",
    bms=("dt", "dt-2d2s"),
    max_time_s=100e-6,
    max_buffer_bytes=2 * 1024 * 1024,
    max_drops_kb=750,
    customizations={
        ("buffer", "dt"): buffer.customize_dt_buffer,
        ("buffer", "dt-2d2s"): buffer.customize_2d2s_buffer,
        ("bandwidth", "dt"): bandwidth.customize_dt_bandwidth,
        ("bandwidth", "dt-2d2s"): bandwidth.customize_2d2s_bandwidth,
    },
)
