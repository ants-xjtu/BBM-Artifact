"""DRAM-bandwidth customizations for the pathological scenario."""

import numpy as np

from scripts.common import styles as palette


def customize_dt_bandwidth(plot, data, scenario):
    """Add the DRAM peak and average labels to DT bandwidth."""
    peak_gbps = scenario.peak_dram_bandwidth_gbps
    attain_gbps = scenario.attain_dram_bandwidth_gbps

    plot.ax.set_ylim(0, peak_gbps * 1.1)

    plot.ax.axhline(
        peak_gbps,
        color=palette.ROSE,
        linestyle="-",
        linewidth=2,
        # label="Peak",
        zorder=100,
    )
    label_time_us = 55
    plot.ax.text(
        scenario.max_time_us - 1,
        peak_gbps + 5,
        r"Datasheet Peak",
        ha="right",
        va="bottom",
        color="black",
    )

    plot.ax.axhline(
        attain_gbps,
        color=palette.ROSE,
        linestyle="--",
        linewidth=2,
        # label="Peak",
        zorder=100,
    )
    plot.ax.text(
        scenario.max_time_us - 1,
        attain_gbps - 5,
        r"Attainable Max",
        ha="right",
        va="top",
        color="black",
    )


    average_start_us = 35
    average_end_us = 85
    label_time_us = 55
    read_window = (
        (data["read_time_us"] >= average_start_us)
        & (data["read_time_us"] <= average_end_us)
    )
    write_window = (
        (data["write_time_us"] >= average_start_us)
        & (data["write_time_us"] <= average_end_us)
    )
    average_read_gbps = data["read_gbps"][read_window].mean()
    average_write_gbps = data["write_gbps"][write_window].mean()
    read_at_label = np.interp(
        label_time_us, data["read_time_us"], data["read_gbps"]
    )
    write_at_label = np.interp(
        label_time_us, data["write_time_us"], data["write_gbps"]
    )

    plot.ax.text(
        label_time_us,
        read_at_label / 2,
        r"Read: $\sim${:.0f}Gbps".format(average_read_gbps),
        ha="center",
        va="bottom",
        color="white",
    )
    plot.ax.text(
        label_time_us,
        read_at_label + write_at_label / 2 - 50,
        r"Write: $\sim${:.0f}Gbps".format(average_write_gbps),
        ha="center",
        va="bottom",
        color="white",
    )
    label_time_us = 5
    read_at_label = np.interp(
        label_time_us, data["read_time_us"], data["read_gbps"]
    )
    write_at_label = np.interp(
        label_time_us, data["write_time_us"], data["write_gbps"]
    )
    plot.ax.annotate(
        "",
        xy=(label_time_us, peak_gbps),
        xytext=(label_time_us, attain_gbps),
        arrowprops={
            "arrowstyle": "<->, head_width=0.1, head_length=0.2",
            "color": "0.25",
            "linewidth": 1.2,
        },
    )
    plot.ax.text(
        label_time_us + 2,
        (peak_gbps + attain_gbps)/2,
        "Gap due to "
        r"ACT/PRE, R-W Turnaround, Refresh, etc.",
        ha="left",
        va="center",
        color=palette.BANDWIDTH_TEXT,
        bbox={
            "boxstyle": "round,pad=0.2",
            "facecolor": "white",
            "edgecolor": "none",
            "alpha": 0.5,
        },
    )


def customize_2d2s_bandwidth(plot, data, scenario):
    peak_gbps = scenario.peak_dram_bandwidth_gbps
    attain_gbps = scenario.attain_dram_bandwidth_gbps

    plot.ax.set_ylim(0, peak_gbps * 1.1)

    plot.ax.axhline(
        attain_gbps,
        color=palette.ROSE,
        linestyle="--",
        linewidth=2,
        # label="Peak",
        zorder=100,
    )
    plot.ax.text(
        scenario.max_time_us - 1,
        attain_gbps + 5,
        r"Attainable Max Bandwidth",
        ha="right",
        va="bottom",
        color="black",
    )

    label_time_us = 64
    average_start_us = 35
    average_end_us = 85
    read_window = (
        (data["read_time_us"] >= average_start_us)
        & (data["read_time_us"] <= average_end_us)
    )
    average_read_gbps = data["read_gbps"][read_window].mean()
    read_at_label = np.interp(
        label_time_us, data["read_time_us"], data["read_gbps"]
    )
    plot.ax.text(
        label_time_us,
        read_at_label / 2,
        r"Read: $\sim${:.0f}Gbps".format(average_read_gbps),
        ha="center",
        va="bottom",
        color="white",
    )

    label_time_us = 44
    average_start_us = 35
    average_end_us = 55
    write_window = (
        (data["write_time_us"] >= average_start_us)
        & (data["write_time_us"] <= average_end_us)
    )
    average_write_gbps = data["write_gbps"][write_window].mean()
    write_at_label = np.interp(
        label_time_us, data["write_time_us"], data["write_gbps"]
    )
    plot.ax.text(
        label_time_us,
        read_at_label + write_at_label / 2 - 50,
        r"Write: "
        "\n"
        r"$\sim${:.0f}Gbps".format(average_write_gbps),
        ha="center",
        va="bottom",
        color="white",
    )
    peak_gbps = scenario.peak_dram_bandwidth_gbps
