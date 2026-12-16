"""Render every paper panel for the differentiation FPGA scenario."""

from pathlib import Path

from scripts.common.plotting import aligned_exports
from scripts.fpga.common.renderers import render_drop_comparison_figure, render_figure
from scripts.fpga.common.port_utilization import render_port_utilization
from . import config, evaluation, queue_occupancy


def render(data: Path, output: Path) -> None:
    data, output = Path(data), Path(output)
    for bm in ("dt", "small_dram", "large_dram"):
        render_figure(config.SCENARIO, "buffer", bm, data, output)
    render_drop_comparison_figure(config.SCENARIO, data, output)
    with aligned_exports([("differentiation-dram-per-queue-occupancy.pdf",
                           "differentiation-bandwidth.pdf")]):
        evaluation.render_per_queue_occupancy(data, output, "dram")
        evaluation.render_bandwidth_allocation(data, output)
    render_port_utilization(config.PORT_UTILIZATION_CONFIG, data, output)
    queue_occupancy.render_paper_figures(data, output)
