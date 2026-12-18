"""Render the SNDlib ns-3 evaluation panels."""

from pathlib import Path

from scripts.evaluation.ns3 import backbone


def render(loss: dict[str, list[float]], output: Path, upper: float):
    """Render Figures 14(b) and 17(b) from loaded SNDlib loss curves."""
    backbone.render(loss, output, "sndlib", upper)
