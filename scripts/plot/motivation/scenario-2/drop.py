"""Cumulative packet-drop comparison for Figure 5(d)."""


def customize_drop_comparison(plot, scenario):
    # Leave the loss-free policy visible just above the horizontal axis.
    plot.ax.spines["bottom"].set_zorder(0)
    plot.ax.set_ylim(-5, scenario.max_drops_kb)
