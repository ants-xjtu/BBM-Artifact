"""Render the motivation panels for FPGA case 3."""

from pathlib import Path

from scripts.common.fpga.renderers import render_figure
from . import config


def render(data: Path, output: Path) -> None:
    """Render Figure 6 from one case 3 capture directory."""
    data, output = Path(data), Path(output)
    for bm in ("dt-1d2s", "dt-2d1s", "dt", "route-admin"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
