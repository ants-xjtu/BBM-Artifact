"""Render the leaf-spine AI ns-3 evaluation panels."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

from scripts.plot.common import plotting as myplot
from scripts.plot.evaluation.ns3 import ai


def _bar(values, ylabel, output: Path) -> None:
    styles = myplot.comparison_bar_styles(tuple(key for key, _ in ai.METHODS),
                                          skip_first_color=False)
    chart = myplot.BarPlot()
    try:
        for method, label in ai.METHODS:
            chart.insert_yvals(values[method], label=label, **styles[method])
        chart.plot(xlabels=[str(size) for size in ai.MESSAGE_SIZES])
        chart.ax.set_xlabel("Message Size (MB)")
        chart.ax.set_ylabel(ylabel)
        myplot.comparison_y_ticks(chart.ax)
        myplot.inside_bar_comparison_legend(chart.ax)
        myplot.savefig(chart.fig, output, fixed_canvas=True)
    finally:
        plt.close(chart.fig)


def render(data: Path, output: Path) -> None:
    """Render Figures 15 and 16 from one processed AI summary directory."""
    data, output = Path(data), Path(output)
    methods = tuple(key for key, _ in ai.METHODS)
    selected = ai.rows(data / "ai-workload-summary.csv", set(methods))

    prefix = f"leaf-spine-ai-group-{ai.GROUP_SIZE}"
    for label, field in (("average", "avg_jct_ns"), ("max", "max_jct_ns")):
        _bar(ai.normalized(selected, field, "bbm", methods),
             "Normalized CCT", output / f"{prefix}-normalized-{label}-cct.pdf")

    fields = {"average": "avg_switch_loss_rate", "worst": "worst_switch_loss_rate"}
    names = [f"{prefix}-{label}-packet-loss.pdf" for label in fields]
    with myplot.aligned_exports((names,)):
        for name, field in zip(names, fields.values()):
            loss = {bm: [100 * float(selected[size, bm][field])
                         for size in ai.MESSAGE_SIZES]
                    for bm in methods}
            _bar(loss, r"Packet Loss Rate (\%)", output / name)
