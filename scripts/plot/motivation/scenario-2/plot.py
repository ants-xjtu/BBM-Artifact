"""Render the motivation panels for FPGA scenario 2."""

from pathlib import Path

from scripts.plot.common.fpga.data import read_dropped
from scripts.plot.common.fpga.renderers import render_drop_comparison_figure, render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 5 from one scenario 2 capture directory."""
    data, output = Path(data), Path(output)
    drops = {bm: read_dropped(data / bm) for bm in config.SCENARIO.bms}
    for bm, trace in drops.items():
        render_figure(config.SCENARIO, "buffer", bm, data, output, drops=trace)
    render_drop_comparison_figure(config.SCENARIO, drops, output)
