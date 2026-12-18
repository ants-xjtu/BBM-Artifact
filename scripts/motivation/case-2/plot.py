"""Render the motivation panels for FPGA case 2."""

from pathlib import Path

from scripts.common.fpga.renderers import render_drop_comparison_figure, render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 5 from one case 2 capture directory."""
    data, output = Path(data), Path(output)
    for bm in ("dt", "small_dram", "large_dram"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
    render_drop_comparison_figure(config.SCENARIO, data, output)
