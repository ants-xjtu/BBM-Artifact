"""Configuration for the reactive scenario."""

from scripts.fpga.reactive.buffer import customize_buffer
from scripts.fpga.reactive.buffer import customize_dt_buffer
from scripts.fpga.reactive.buffer import customize_proactive_buffer
from scripts.fpga.common.config import ScenarioSpec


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


PORT_UTILIZATION_CONFIG = {
    'name': 'reactive',
    'logdir': '.',
    'active_ports': (0, 1),
    'window_us': 160.0,
    'ticks_us': (0, 40, 80, 120, 160),
    "overlay_window_us": 160,
    "capture_window": "all",
    "utilization_window": "backlogged",
    "methods": (('bbm', 'BBM'), ('dt', 'DT'), ('dt-2d', 'Early DT')),
}
