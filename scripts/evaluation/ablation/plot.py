"""Render the Section 6.3 component ablation panels (Figure 17)."""

from pathlib import Path

import matplotlib.pyplot as plt

from scripts.common import plotting as myplot
from scripts.evaluation.ns3 import backbone
from .summarize import METHODS


def render(data: Path, output: Path, workload: str) -> None:
    path = output / f"ablation-{backbone.workload_slug(workload)}-packet-loss.pdf"
    table = data / "bm-summary.csv"
    if not table.is_file():
        table = data / "across-load/bm-summary.csv"
    loss = backbone.loss_curves(table, METHODS)
    styles = myplot.comparison_line_styles(METHODS, skip_first_color=False)
    plot = myplot.LinePointPlot()
    try:
        for method, label in METHODS.items():
            plot.plot(backbone.LOADS, loss[method], label=label, **styles[method])
        plot.ax.set_xticks(backbone.LOADS, [str(value) for value in backbone.LOADS])
        plot.ax.legend()
        plot.ax.set_xlabel(r"Load (\%)")
        plot.ax.set_ylabel(r"Packet Loss Rate (\%)")
        peak = max(max(curve) for curve in loss.values())
        plot.ax.set_ylim(0, max(peak * 1.25, 1.0))
        myplot.comparison_y_ticks(plot.ax)
        myplot.compact_line_legend(plot.ax)
        myplot.savefig(plot.fig, path, fixed_canvas=True)
    finally:
        plt.close(plot.fig)
