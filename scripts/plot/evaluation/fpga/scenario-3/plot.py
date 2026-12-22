"""Render the evaluation panels for the granularity FPGA scenario."""

from pathlib import Path

from scripts.plot.common.plotting import aligned_exports
from . import evaluation, flow_bandwidth


def render(data: Path, output: Path) -> None:
    """Render the scenario 3 evaluation panels (Figure 12)."""
    data, output = Path(data), Path(output)
    with aligned_exports([("granularity-bbm-occupancy.pdf",
                           "granularity-bbm-flow-write-bandwidth.pdf")]):
        evaluation.render_paper_figures(data, output)
        flow_bandwidth.render_bandwidth(data, output)
