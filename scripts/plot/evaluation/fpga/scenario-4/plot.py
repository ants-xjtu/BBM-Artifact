"""Render the evaluation panels for the reactive FPGA scenario."""

from pathlib import Path

from scripts.plot.common.plotting import aligned_exports
from . import evaluation


def render(data: Path, output: Path) -> None:
    """Render the scenario 4 evaluation panels (Figure 13)."""
    data, output = Path(data), Path(output)
    with aligned_exports([("reactive-bbm-occupancy.pdf", "reactive-bbm-bandwidth.pdf")]):
        evaluation.render_bbm_occupancy(data, output)
        evaluation.render_bbm_bandwidth(data, output)
