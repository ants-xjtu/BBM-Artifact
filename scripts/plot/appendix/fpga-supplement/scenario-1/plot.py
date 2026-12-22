"""Render supplementary panels for FPGA scenario 1."""

from pathlib import Path

from scripts.plot.common.fpga.port_utilization import render_port_utilization
from scripts.plot.common.fpga.queue_occupancy import render_memory_queue_figures
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figures 31a and 32 from one scenario 1 capture directory."""
    data, output = Path(data), Path(output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
    render_memory_queue_figures(config.QUEUE_OCCUPANCY_CONFIG, data, output)
