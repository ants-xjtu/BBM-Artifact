"""Render every paper panel for the pathological FPGA scenario."""

from pathlib import Path

from scripts.fpga.common.renderers import render_figure
from scripts.fpga.common.port_utilization import render_port_utilization
from scripts.fpga.common.queue_occupancy import render_memory_queue_figures
from . import config, evaluation


def render(data: Path, output: Path) -> None:
    data, output = Path(data), Path(output)
    for bm in ("dt", "dt-2d2s"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
        render_figure(config.SCENARIO, "bandwidth", bm, data, output)
    evaluation.render_bbm_occupancy(data, output)
    evaluation.render_bbm_bandwidth(data, output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
    render_memory_queue_figures(config.QUEUE_OCCUPANCY_CONFIG, data, output)
