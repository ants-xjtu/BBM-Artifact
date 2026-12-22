"""Render supplementary panels for FPGA scenario 2."""

from pathlib import Path

from scripts.plot.common.fpga.port_utilization import render_port_utilization
from . import config, queue_occupancy


def render(data: Path, output: Path) -> None:
    """Render Figures 31b and 33 from one scenario 2 capture directory."""
    data, output = Path(data), Path(output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
    queue_occupancy.render_paper_figures(data, output)
