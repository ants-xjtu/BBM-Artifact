"""Render every paper panel for the granularity FPGA scenario."""

from pathlib import Path

from scripts.common.plotting import aligned_exports
from scripts.fpga.common.port_utilization import render_port_utilization
from scripts.fpga.common.queue_occupancy import render_memory_queue_figures
from scripts.fpga.common.renderers import render_figure
from . import config, evaluation, flow_bandwidth


def render(data: Path, output: Path) -> None:
    data, output = Path(data), Path(output)
    for bm in ("dt-1d2s", "dt-2d1s", "dt", "route-admin"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
    with aligned_exports([("granularity-bbm-occupancy.pdf",
                           "granularity-bbm-flow-write-bandwidth.pdf")]):
        evaluation.render_paper_figures(data, output)
        flow_bandwidth.render_bandwidth(data, output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
    render_memory_queue_figures(config.QUEUE_OCCUPANCY_CONFIG, data, output)
