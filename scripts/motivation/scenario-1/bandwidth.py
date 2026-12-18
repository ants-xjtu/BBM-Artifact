"""Attainable DRAM bandwidth and window averages for Figures 3(b) and 4(b)."""

import numpy as np

from scripts.common import styles as palette
from scripts.common.plotting import tex_line_metrics


def _attainable_bandwidth(ax, scenario):
    limit = scenario.attain_dram_bandwidth_gbps
    ax.axhline(limit, color=palette.ROSE, linestyle="--", linewidth=2, zorder=100)
    ax.text(
        scenario.max_time_us - 1, limit + 5, "Attainable Max Bandwidth",
        ha="right", va="bottom", fontsize=22, fontweight="bold", color="black",
    )


def _label_averages(ax, data, *, read_x, write_x, read_offset, write_end, multiline):
    read = data["read_gbps"]
    write = data["write_gbps"]
    read_time = data["read_time_us"]
    write_time = data["write_time_us"]
    read_mean = read[read_time.between(35, 85)].mean()
    write_mean = write[write_time.between(35, write_end)].mean()

    # The original panels position both labels relative to the read label's baseline.
    read_height = np.interp(read_x, read_time, read)
    write_height = np.interp(write_x, write_time, write)
    style = dict(ha="center", va="bottom", fontsize=24, fontweight="bold", color="white")
    ax.text(
        read_x, read_height / 2 + read_offset,
        r"Read: $\sim${:.0f}Gbps".format(read_mean), **style,
    )
    write_y = read_height + write_height / 2 - 50
    value = r"$\sim${:.0f}Gbps".format(write_mean)
    if multiline:
        # Anchor the value on the curve and place the heading in font units.
        ax.text(write_x, write_y, value, **style)
        height, gap = tex_line_metrics(value, style["fontsize"])
        ax.annotate("Write:", xy=(write_x, write_y), xytext=(0, height + gap),
                    textcoords="offset points", **style)
    else:
        ax.text(write_x, write_y, "Write: " + value, **style)


def customize_dt_bandwidth(plot, data, scenario):
    plot.ax.legend(
        loc="center left", fontsize=24, handlelength=1.2, labelspacing=0.2,
        handletextpad=0.5,
    )
    _attainable_bandwidth(plot.ax, scenario)
    _label_averages(
        plot.ax, data, read_x=60, write_x=60, read_offset=0, write_end=85, multiline=False,
    )


def customize_2d2s_bandwidth(plot, data, scenario):
    _attainable_bandwidth(plot.ax, scenario)
    _label_averages(
        plot.ax, data, read_x=64, write_x=48, read_offset=-20, write_end=55, multiline=True,
    )
