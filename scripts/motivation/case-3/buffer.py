"""Buffer-occupancy customizations for the granularity scenario."""

import numpy as np

from scripts.common.fpga.accumulation_phase import (
    draw_joint_accumulation_phase,
)
from scripts.common.fpga.drop_markers import annotate_packet_drops


TIME_TICK_INTERVALS = 4
SRAM_DRAM_BANDWIDTH_PARTITIONING_LABEL = (
    "SRAM–DRAM bandwidth\npartitioning"
)


def granularity_time_ticks_us(scenario):
    """Include the time-window endpoint as a major tick.

    The common plot style exports with a tight bounding box and no padding.
    Scenarios 1 and 2 naturally place a tick at their right x-axis limit; do
    the same here so the terminal tick label preserves the right-side margin.
    """
    return tuple(
        scenario.max_time_us * index / TIME_TICK_INTERVALS
        for index in range(TIME_TICK_INTERVALS + 1)
    )


def set_granularity_time_window(plot, scenario):
    """Keep one cycle and fix the x-axis upper bound at 240 us."""
    for line in plot.ax.get_lines():
        time_us = np.asarray(line.get_xdata())
        values = np.asarray(line.get_ydata())
        in_first_cycle = time_us <= scenario.max_time_us
        line.set_data(time_us[in_first_cycle], values[in_first_cycle])

    plot.ax.set_xlim(0, scenario.max_time_us)
    plot.ax.set_xticks(granularity_time_ticks_us(scenario))


def customize_buffer_with_packet_drops(plot, data, scenario):
    """Mark packet-drop times without obscuring the occupancy trajectories."""
    set_granularity_time_window(plot, scenario)
    for line in plot.ax.get_lines():
        if line.get_label() == "DRAM":
            line.set_dashes((4, 2))
    annotate_packet_drops(
        plot,
        data,
        scenario,
        annotation_xytext=(0.97, 0.70),
        annotation_anchor="last",
        annotation_ha="right",
    )


def dram_accumulation_start_time_us(data, scenario):
    """Return the first displayed sample at which DRAM occupancy increases."""
    time_us = np.asarray(data["dram_time_us"], dtype=float)
    usage_mb = np.asarray(data["dram_usage_mb"], dtype=float)
    finite = np.isfinite(time_us) & np.isfinite(usage_mb)
    time_us = time_us[finite]
    usage_mb = usage_mb[finite]
    if time_us.size < 2:
        raise ValueError("DRAM occupancy trace has fewer than two finite samples")

    growth = np.diff(usage_mb) > 0
    visible_growth = growth & (time_us[1:] <= scenario.max_time_us)
    if not np.any(visible_growth):
        raise ValueError("DRAM occupancy does not grow in the displayed window")
    return float(time_us[1:][np.flatnonzero(visible_growth)[0]])


def customize_route_admin_buffer(plot, data, scenario):
    """Mark the phase in which bandwidth is allocated to both memory tiers."""
    set_granularity_time_window(plot, scenario)
    for line in plot.ax.get_lines():
        if line.get_label() == "DRAM":
            line.set_dashes((4, 2))
    start_time_us = dram_accumulation_start_time_us(data, scenario)
    draw_joint_accumulation_phase(
        plot,
        data,
        scenario.max_time_us,
        start_time_us,
        label=SRAM_DRAM_BANDWIDTH_PARTITIONING_LABEL,
        refine_start_to_sram_minimum=False,
        label_y_fraction=0.93,
        label_vertical_alignment="top",
        draw_arrows=False,
    )
