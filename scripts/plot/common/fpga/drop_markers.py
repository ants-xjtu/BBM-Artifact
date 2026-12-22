"""Packet-drop markers shared by the four motivation scenarios."""

import numpy as np

from scripts.plot.common import styles as palette


def visible_drops(data, scenario):
    """Find SRAM occupancy at each visible increase in the drop counter."""
    times = np.asarray(data["drop_events_us"])
    times = times[(times >= 0) & (times <= scenario.max_time_us)]
    return times, np.interp(times, data["sram_time_us"], data["sram_usage_mb"])


def annotate_packet_drops(plot, times, occupancy, *, markevery, target, position, ha="left"):
    """Sample the crosses independently of the scenario's arrow target."""
    plot.ax.plot(
        times,
        occupancy,
        marker=palette.get_marker_style("x"),
        markersize=12,
        markeredgewidth=4,
        markevery=markevery,
        color=palette.ROSE,
        linestyle="none",
        clip_on=True,
        zorder=200,
    )
    plot.ax.annotate(
        "Packet Drops",
        xy=target,
        xytext=position,
        textcoords="axes fraction",
        ha=ha,
        va="top",
        color=palette.ROSE,
        fontweight="bold",
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": palette.DROP_FACE,
            "edgecolor": palette.ROSE,
            "linewidth": 1.2,
            "alpha": 0.8,
        },
        arrowprops={"arrowstyle": "->", "color": palette.ROSE, "linewidth": 1.6},
        annotation_clip=True,
        zorder=201,
    )
