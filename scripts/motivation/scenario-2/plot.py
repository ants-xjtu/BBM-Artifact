"""Render the motivation panels for FPGA scenario 2."""

from pathlib import Path

from scripts.common.fpga.renderers import render_drop_comparison_figure, render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 5 from one scenario 2 capture directory."""
    data, output = Path(data), Path(output)
    for bm in config.SCENARIO.bms:
        render_figure(config.SCENARIO, "buffer", bm, data, output)
    render_drop_comparison_figure(config.SCENARIO, data, output)
