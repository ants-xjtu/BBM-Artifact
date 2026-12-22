"""Render the motivation panels for FPGA scenario 4."""

from pathlib import Path

from scripts.plot.common.fpga.data import read_dropped
from scripts.plot.common.fpga.renderers import render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 7 from one scenario 4 capture directory."""
    data, output = Path(data), Path(output)
    for bm in config.SCENARIO.bms:
        render_figure(config.SCENARIO, "buffer", bm, data, output, drops=read_dropped(data / bm))
