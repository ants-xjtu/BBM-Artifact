"""Configuration and customization selection for the pathological scenario."""

from scripts.fpga.pathological.bandwidth import customize_dt_bandwidth
from scripts.fpga.pathological.bandwidth import customize_2d2s_bandwidth
from scripts.fpga.pathological.buffer import customize_dt_buffer
from scripts.fpga.pathological.buffer import customize_2d2s_buffer
from scripts.fpga.common.config import ScenarioSpec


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


PORT_UTILIZATION_CONFIG = {
    'name': 'pathological',
    'logdir': '.',
    'active_ports': (0, 1, 2, 3),
    'window_us': 102.4,
    'ticks_us': (0, 25, 50, 75, 100),
    "overlay_window_us": 100,
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (("bbm", "BBM"), ("dt", "DT"), ("dt-2d2s", r"2Q $\to$ DRAM")),
}

QUEUE_OCCUPANCY_CONFIG = {
    "name": "pathological",
    'logdir': 'bbm',
    'ports': (0, 1, 2, 3),
    'window_us': 100,
    'ticks_us': (0, 25, 50, 75, 100),
}
