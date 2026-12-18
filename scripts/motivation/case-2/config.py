"""Configuration for the differentiation scenario."""

from scripts.common.fpga.config import ScenarioSpec
from .buffer import customize_dt_buffer
from .buffer import customize_small_dram_buffer
from .buffer import customize_large_dram_buffer


SCENARIO = ScenarioSpec(
    name="differentiation",
    bms=("dt", "small_dram", "large_dram", "bbm"),
    max_time_s=300e-6,
    max_buffer_bytes=4 * 1024 * 1024,
    max_drops_kb=750,
    bm_display_names={
        "dt": "BM1",
        "small_dram": "BM2",
        "large_dram": "BM3",
        "bbm": "BBM",
    },
    customizations={
        ("buffer", "dt"): customize_dt_buffer,
        ("buffer", "small_dram"): customize_small_dram_buffer,
        ("buffer", "large_dram"): customize_large_dram_buffer,
    }
)
