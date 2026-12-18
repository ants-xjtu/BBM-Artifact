"""Render the motivation panels for FPGA case 1."""

from pathlib import Path

from scripts.common.fpga.renderers import render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figures 3 and 4 from one case 1 capture directory."""
    data, output = Path(data), Path(output)
    for bm in ("dt", "dt-2d2s"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
        render_figure(config.SCENARIO, "bandwidth", bm, data, output)
