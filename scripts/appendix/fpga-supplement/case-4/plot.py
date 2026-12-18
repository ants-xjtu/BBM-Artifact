"""Render supplementary panels for FPGA case 4."""

from pathlib import Path

from scripts.common.fpga.port_utilization import render_port_utilization
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 31d from one case 4 capture directory."""
    data, output = Path(data), Path(output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
