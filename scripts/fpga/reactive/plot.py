"""Render every paper panel for the reactive FPGA scenario."""

from pathlib import Path

from scripts.common.plotting import aligned_exports
from scripts.fpga.common.port_utilization import render_port_utilization
from scripts.fpga.common.renderers import render_figure
from . import config, evaluation


def render(data: Path, output: Path) -> None:
    data, output = Path(data), Path(output)
    for bm in ("dt", "dt-2d"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
    with aligned_exports([("reactive-bbm-occupancy.pdf", "reactive-bbm-bandwidth.pdf")]):
        evaluation.render_bbm_occupancy(data, output)
        evaluation.render_bbm_bandwidth(data, output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
