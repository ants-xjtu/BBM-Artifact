"""Buffer-occupancy customizations for the pathological scenario."""

import numpy as np

from scripts.common import styles as palette
from scripts.common.fpga.drop_markers import annotate_packet_drops
from scripts.common.fpga.queue_events import migration_time_us


def customize_dt_buffer(plot, data, scenario):
    """Add the migration event and packet-drop markers to DT occupancy."""
    incident_time_us = migration_time_us(data["bm_logdir"])
    incident_sram_mb = np.interp(
        incident_time_us, data["sram_time_us"], data["sram_usage_mb"]
    )
    plot.ax.axvline(
        incident_time_us,
        color=palette.GOLD,
        linestyle="dashed",
        linewidth=1.6,
        zorder=200,
    )
    text_position = (incident_time_us + 5, incident_sram_mb - 0.8)
    plot.ax.annotate(
        r"$t={}\mu$s:"
        "\n"
        "Queues migrate to DRAM".format(incident_time_us),
        xytext=text_position,
        xy=(incident_time_us, 0.8),
        ha="left",
        va="center",
        color=palette.PHASE_TEXT,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": palette.PHASE_FACE,
            "edgecolor": palette.GOLD,
            "linewidth": 1.2,
            "alpha": 0.5,
        },
        arrowprops={
            "arrowstyle": "->",
            "color": palette.GOLD,
            "linewidth": 1.6,
        },
        zorder=201,
    )

    full_sram = data["sram_usage_mb"] > 1.78
    saturation_times_us = data["sram_time_us"][full_sram]
    annotate_packet_drops(
        plot,
        data,
        scenario,
        annotation_xytext=(0.02, 0.9),
        event_times_us=saturation_times_us,
    )


def customize_2d2s_buffer(plot, data, scenario):
    plot.ax.legend()
    incident_time_us = migration_time_us(data["bm_logdir"])
    incident_sram_mb = np.interp(
        incident_time_us, data["sram_time_us"], data["sram_usage_mb"]
    )
    plot.ax.axvline(
        incident_time_us,
        color=palette.GOLD,
        linestyle="dashed",
        linewidth=1.6,
        zorder=200,
    )
    text_position = (
        incident_time_us + 5,
        min(incident_sram_mb + 0.1, scenario.max_buffer_mb - 0.2),
    )
    plot.ax.annotate(
        r"$t={}\mu$s:"
        "\n"
        "2 queues migrate to DRAM".format(incident_time_us),
        xytext=text_position,
        xy=(incident_time_us, incident_sram_mb + 0.1),
        ha="left",
        va="center",
        color=palette.PHASE_TEXT,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": palette.PHASE_FACE,
            "edgecolor": palette.GOLD,
            "linewidth": 1.2,
            "alpha": 0.5,
        },
        arrowprops={
            "arrowstyle": "->",
            "color": palette.GOLD,
            "linewidth": 1.6,
        },
        zorder=201,
    )
