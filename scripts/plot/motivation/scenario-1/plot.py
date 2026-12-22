"""Render the motivation panels for FPGA scenario 1."""

from pathlib import Path

from scripts.plot.common.fpga.renderers import render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figures 3 and 4 from one scenario 1 capture directory."""
    data, output = Path(data), Path(output)
    for bm in config.SCENARIO.bms:
        render_figure(config.SCENARIO, "buffer", bm, data, output)
        render_figure(config.SCENARIO, "bandwidth", bm, data, output)
