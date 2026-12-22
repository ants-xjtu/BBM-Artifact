"""Traffic differentiation in Figure 5."""

from scripts.plot.common.fpga.config import ScenarioSpec
from .buffer import customize_buffer
from .drop import customize_drop_comparison


SCENARIO = ScenarioSpec(
    name="differentiation",
    bms=("dt", "small_dram", "large_dram"),
    max_time_s=280e-6,
    max_buffer_bytes=4 * 1024 * 1024,
    max_drops_kb=800,
    bm_display_names={"dt": "BM1", "small_dram": "BM2", "large_dram": "BM3"},
    customizations={
        ("buffer", "dt"): customize_buffer,
        ("buffer", "small_dram"): customize_buffer,
        ("buffer", "large_dram"): customize_buffer,
    },
    customize_drop_comparison=customize_drop_comparison,
)
