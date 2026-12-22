"""Render supplementary panels for FPGA scenario 4."""

from pathlib import Path

from scripts.plot.common.fpga.port_utilization import render_port_utilization
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 31d from one scenario 4 capture directory."""
    data, output = Path(data), Path(output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
