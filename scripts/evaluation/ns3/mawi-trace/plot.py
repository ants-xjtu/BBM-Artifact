"""Render the MAWI-trace ns-3 evaluation panels."""

from pathlib import Path

from scripts.evaluation.ns3 import backbone


def render(loss: dict[str, list[float]], output: Path, upper: float):
    """Render Figures 14(a) and 17(a) from loaded MAWI loss curves."""
    backbone.render(loss, output, "mawi-trace", upper)
