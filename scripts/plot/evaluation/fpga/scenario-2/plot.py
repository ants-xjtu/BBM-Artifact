"""Render the evaluation panels for the differentiation FPGA scenario."""

from pathlib import Path

from scripts.plot.common.plotting import aligned_exports
from . import evaluation


def render(data: Path, output: Path) -> None:
    """Render the scenario 2 evaluation panels (Figure 11)."""
    data, output = Path(data), Path(output)
    with aligned_exports([("differentiation-dram-per-queue-occupancy.pdf",
                           "differentiation-bandwidth.pdf")]):
        evaluation.render_per_queue_occupancy(data, output, "dram")
        evaluation.render_bandwidth_allocation(data, output)
