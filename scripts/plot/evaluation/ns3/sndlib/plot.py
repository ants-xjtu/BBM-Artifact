"""Render the SNDlib ns-3 evaluation panels."""

from pathlib import Path

from scripts.plot.evaluation.ns3 import backbone


def render(data: Path, output: Path):
    """Render Figure 14(b) from SNDlib loss curves."""
    backbone.render(data, output, "sndlib")
