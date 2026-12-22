"""Render the evaluation panels for the pathological FPGA scenario."""

from pathlib import Path

from . import evaluation


def render(data: Path, output: Path) -> None:
    """Render the scenario 1 evaluation panels (Figure 10)."""
    data, output = Path(data), Path(output)
    evaluation.render_bbm_occupancy(data, output)
    evaluation.render_bbm_bandwidth(data, output)
