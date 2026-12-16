"""Buffer-occupancy customizations for the reactive scenario."""

import numpy as np

from scripts.common import styles as palette
from scripts.fpga.common.drop_markers import annotate_packet_drops
from scripts.fpga.common.queue_events import migration_time_us


TIME_TICK_INTERVALS = 4
TIME_AXIS_RIGHT_PADDING_US = 5
BUFFER_Y_AXIS_STEP_MB = 0.5
BUFFER_Y_AXIS_HEADROOM = 1.10
PACKET_DROP_CALLOUT_POSITION = (0.97, 0.62)
PACKET_DROP_CALLOUT_LABEL = "Packet Drops"
MAX_PACKET_DROP_MARKERS = 6
QUEUE_EVICTION_COLOR = palette.GOLD
QUEUE_EVICTION_LINEWIDTH = 1.6
QUEUE_EVICTION_CALLOUT_POSITION = (0.03, 0.96)
QUEUE_EVICTION_CALLOUT_TARGET_Y = 0.67
DRAM_ABSORPTION_FACE_COLOR = palette.CALLOUT_FACE
DRAM_ABSORPTION_ALPHA = 0.55
SRAM_RESERVE_FACE_COLOR = palette.RESERVE_FACE
SRAM_RESERVE_ALPHA = 0.45
DRAM_ABSORPTION_LABEL_COLOR = palette.CALLOUT_TEXT
SRAM_RESERVE_LABEL_COLOR = palette.RESERVE_TEXT
DRAM_ABSORPTION_LABEL = "DRAM\nAbsorption"
SRAM_RESERVE_LABEL = "SRAM\nCapacity"
MIN_ABSORPTION_CALLOUT_WIDTH_FRACTION = 0.16
MIN_RESERVE_CALLOUT_HEIGHT_FRACTION = 0.40


def reactive_time_ticks_us(scenario):
    """Include the displayed time-window endpoint as a major tick."""
    return tuple(
        scenario.max_time_us * index / TIME_TICK_INTERVALS
        for index in range(TIME_TICK_INTERVALS + 1)
    )


def reactive_buffer_y_limit_mb(plot):
    """Choose a per-figure occupancy ceiling from the visible data peak."""
    finite_values = []
    for line in plot.ax.get_lines():
        values = np.asarray(line.get_ydata(), dtype=float)
        finite_values.extend(values[np.isfinite(values)])

    if not finite_values:
        return BUFFER_Y_AXIS_STEP_MB

    peak_mb = max(0.0, max(finite_values))
    padded_peak_mb = peak_mb * BUFFER_Y_AXIS_HEADROOM
    return max(
        BUFFER_Y_AXIS_STEP_MB,
        np.ceil(padded_peak_mb / BUFFER_Y_AXIS_STEP_MB)
        * BUFFER_Y_AXIS_STEP_MB,
    )


def set_reactive_plot_window(plot, scenario):
    """Keep one trace cycle and fit the y-axis to that figure's peak."""
    for line in plot.ax.get_lines():
        time_us = np.asarray(line.get_xdata())
        values = np.asarray(line.get_ydata())
        in_first_cycle = (time_us >= 0) & (time_us <= scenario.max_time_us)
        line.set_data(time_us[in_first_cycle], values[in_first_cycle])
        line.set_clip_on(True)

    plot.ax.set_xlim(0, scenario.max_time_us + TIME_AXIS_RIGHT_PADDING_US)
    plot.ax.set_xticks(reactive_time_ticks_us(scenario))
    plot.ax.set_ylim(0, reactive_buffer_y_limit_mb(plot))


def customize_buffer(plot, _data, scenario):
    """Apply the shared Scenario 4 window without adding drop markers."""
    set_reactive_plot_window(plot, scenario)
    handles, labels = plot.ax.get_legend_handles_labels()
    if handles:
        plot.ax.legend(handles, labels)


def dram_absorption_interval_us(data, scenario):
    """Return the interval from first DRAM growth to its first peak."""
    dram_time_us = np.asarray(data["dram_time_us"], dtype=float)
    dram_usage_mb = np.asarray(data["dram_usage_mb"], dtype=float)
    finite_dram = np.isfinite(dram_time_us) & np.isfinite(dram_usage_mb)
    dram_time_us = dram_time_us[finite_dram]
    dram_usage_mb = dram_usage_mb[finite_dram]
    if dram_time_us.size < 2:
        raise ValueError("DRAM occupancy trace has fewer than two finite samples")

    growth = np.diff(dram_usage_mb) > 0
    visible_growth = growth & (dram_time_us[1:] <= scenario.max_time_us)
    if not np.any(visible_growth):
        raise ValueError("DRAM occupancy does not grow in the displayed window")
    start_us = float(dram_time_us[1:][np.flatnonzero(visible_growth)[0]])

    visible_dram = (
        (dram_time_us >= start_us)
        & (dram_time_us <= scenario.max_time_us)
    )
    visible_indices = np.flatnonzero(visible_dram)
    visible_usage_mb = dram_usage_mb[visible_indices]
    peak_usage_mb = np.max(visible_usage_mb)
    peak_offset = int(np.flatnonzero(visible_usage_mb == peak_usage_mb)[0])
    end_index = visible_indices[peak_offset]
    end_us = float(dram_time_us[end_index])

    if not start_us < end_us <= scenario.max_time_us:
        raise ValueError(
            "DRAM absorption interval [{}, {}] us is outside the displayed "
            "window".format(start_us, end_us)
        )
    return start_us, end_us


def draw_dram_absorption_and_sram_reserve(
    plot,
    data,
    scenario,
    sram_end_time_us=None,
):
    """Show the DRAM absorption time and SRAM capacity retained for later."""
    is_reactive = sram_end_time_us is not None
    start_us, dram_end_us = dram_absorption_interval_us(data, scenario)
    sram_time_us = np.asarray(data["sram_time_us"], dtype=float)
    sram_usage_mb = np.asarray(data["sram_usage_mb"], dtype=float)
    if sram_end_time_us is None:
        visible_sram = (
            np.isfinite(sram_time_us)
            & np.isfinite(sram_usage_mb)
            & (sram_time_us >= start_us)
            & (sram_time_us <= scenario.max_time_us)
        )
        if not np.any(visible_sram):
            raise ValueError("no SRAM occupancy samples after DRAM starts growing")
        visible_indices = np.flatnonzero(visible_sram)
        visible_usage_mb = sram_usage_mb[visible_indices]
        peak_usage_mb = np.max(visible_usage_mb)
        peak_offsets = np.flatnonzero(visible_usage_mb == peak_usage_mb)
        sram_end_index = visible_indices[int(peak_offsets[-1])]
        sram_end_time_us = float(sram_time_us[sram_end_index])
    else:
        sram_end_time_us = float(sram_end_time_us)
    if not start_us < sram_end_time_us <= scenario.max_time_us:
        raise ValueError(
            "SRAM capacity interval [{}, {}] us is outside the displayed "
            "window".format(start_us, sram_end_time_us)
        )
    start_sram_mb = float(np.interp(start_us, sram_time_us, sram_usage_mb))
    end_sram_mb = float(
        np.interp(sram_end_time_us, sram_time_us, sram_usage_mb)
    )
    reserve_low_mb, reserve_high_mb = sorted((start_sram_mb, end_sram_mb))
    if reserve_high_mb <= reserve_low_mb:
        raise ValueError("SRAM reserve interval must have positive height")

    plot.ax.axvspan(
        start_us,
        dram_end_us,
        facecolor=DRAM_ABSORPTION_FACE_COLOR,
        edgecolor="none",
        alpha=DRAM_ABSORPTION_ALPHA,
        linewidth=0,
        zorder=0,
    )
    plot.ax.axhspan(
        reserve_low_mb,
        reserve_high_mb,
        facecolor=SRAM_RESERVE_FACE_COLOR,
        edgecolor="none",
        alpha=SRAM_RESERVE_ALPHA,
        linewidth=0,
        zorder=1,
    )
    y_min_mb, y_max_mb = plot.ax.get_ylim()
    x_min_us, x_max_us = plot.ax.get_xlim()
    absorption_fraction = (dram_end_us - start_us) / (
        x_max_us - x_min_us
    )
    absorption_callout = {
        "ha": "center",
        "va": "center",
        "color": DRAM_ABSORPTION_LABEL_COLOR,
        "bbox": {
            "boxstyle": "round,pad=0.2",
            "facecolor": DRAM_ABSORPTION_FACE_COLOR,
            "edgecolor": DRAM_ABSORPTION_LABEL_COLOR,
            "linewidth": 0.9,
            "alpha": 0.85,
        },
        "annotation_clip": True,
        "zorder": 21,
    }
    if absorption_fraction >= MIN_ABSORPTION_CALLOUT_WIDTH_FRACTION:
        plot.ax.annotate(
            DRAM_ABSORPTION_LABEL,
            xy=(
                (start_us + dram_end_us) / 2,
                y_min_mb + 0.12 * (y_max_mb - y_min_mb),
            ),
            xycoords="data",
            **absorption_callout,
        )
    else:
        absorption_label_position = (0.30, 0.16)
        plot.ax.annotate(
            DRAM_ABSORPTION_LABEL,
            xy=(
                (start_us + dram_end_us) / 2,
                y_min_mb + 0.30 * (y_max_mb - y_min_mb),
            ),
            xycoords="data",
            xytext=absorption_label_position,
            textcoords="axes fraction",
            arrowprops={
                "arrowstyle": "->",
                "color": DRAM_ABSORPTION_LABEL_COLOR,
                "linewidth": 1.1,
            },
            **absorption_callout,
        )

    reserve_fraction = (reserve_high_mb - reserve_low_mb) / (
        y_max_mb - y_min_mb
    )
    reserve_callout = {
        "ha": "center",
        "va": "center",
        "color": SRAM_RESERVE_LABEL_COLOR,
        "bbox": {
            "boxstyle": "round,pad=0.2",
            "facecolor": SRAM_RESERVE_FACE_COLOR,
            "edgecolor": SRAM_RESERVE_LABEL_COLOR,
            "linewidth": 0.9,
            "alpha": 0.85,
        },
        "annotation_clip": True,
        "zorder": 21,
    }
    if reserve_fraction >= MIN_RESERVE_CALLOUT_HEIGHT_FRACTION:
        plot.ax.annotate(
            SRAM_RESERVE_LABEL,
            xy=(
                scenario.max_time_us * 0.58,
                (reserve_low_mb + reserve_high_mb) / 2,
            ),
            xycoords="data",
            **reserve_callout,
        )
    else:
        plot.ax.annotate(
            SRAM_RESERVE_LABEL,
            xy=(
                scenario.max_time_us * 0.45,
                reserve_low_mb + 0.18 * (reserve_high_mb - reserve_low_mb),
            ),
            xycoords="data",
            xytext=(0.62, 0.18),
            textcoords="axes fraction",
            arrowprops={
                "arrowstyle": "->",
                "color": SRAM_RESERVE_LABEL_COLOR,
                "linewidth": 1.1,
            },
            **reserve_callout,
        )
    return start_us, dram_end_us, reserve_low_mb, reserve_high_mb


def draw_queue_eviction_line(plot, data, scenario):
    """Mark when every participating queue has moved from SRAM to DRAM."""
    eviction_time_us = migration_time_us(data["bm_logdir"])
    if not 0 <= eviction_time_us <= scenario.max_time_us:
        raise ValueError(
            "queue eviction at {} us is outside the displayed window".format(
                eviction_time_us
            )
        )
    plot.ax.axvline(
        eviction_time_us,
        color=QUEUE_EVICTION_COLOR,
        linestyle="dashed",
        linewidth=QUEUE_EVICTION_LINEWIDTH,
        clip_on=True,
        zorder=200,
    )
    return eviction_time_us


def annotate_queue_eviction(plot, eviction_time_us):
    """Explain the measured eviction event using the Scenario 1 callout style."""
    y_max_mb = plot.ax.get_ylim()[1]
    plot.ax.annotate(
        r"$t={:g}\,\mu$s:" "\n" "Queues migrate to DRAM".format(
            eviction_time_us
        ),
        xy=(eviction_time_us, y_max_mb * QUEUE_EVICTION_CALLOUT_TARGET_Y),
        xycoords="data",
        xytext=QUEUE_EVICTION_CALLOUT_POSITION,
        textcoords="axes fraction",
        ha="left",
        va="top",
        color=palette.PHASE_TEXT,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": palette.PHASE_FACE,
            "edgecolor": QUEUE_EVICTION_COLOR,
            "linewidth": 1.2,
            "alpha": 0.65,
        },
        arrowprops={
            "arrowstyle": "->",
            "color": QUEUE_EVICTION_COLOR,
            "linewidth": QUEUE_EVICTION_LINEWIDTH,
        },
        annotation_clip=True,
        zorder=202,
    )


def customize_dt_buffer(plot, data, scenario):
    """Mark the reactive DT baseline's measured packet-drop interval."""
    customize_buffer(plot, data, scenario)
    eviction_time_us = draw_queue_eviction_line(plot, data, scenario)
    drop_events_us = np.asarray(data["drop_events_us"], dtype=float)
    visible_drop_events_us = drop_events_us[
        np.isfinite(drop_events_us)
        & (drop_events_us > eviction_time_us)
        & (drop_events_us <= scenario.max_time_us)
    ]
    if visible_drop_events_us.size == 0:
        raise ValueError(
            "reactive DT buffer figure requires packet-drop events after "
            "queue eviction in the configured time window"
        )
    first_drop_time_us = float(np.min(visible_drop_events_us))
    draw_dram_absorption_and_sram_reserve(
        plot,
        data,
        scenario,
        sram_end_time_us=first_drop_time_us,
    )
    annotate_queue_eviction(plot, eviction_time_us)
    annotated = annotate_packet_drops(
        plot,
        data,
        scenario,
        annotation_xytext=PACKET_DROP_CALLOUT_POSITION,
        annotation_anchor="last",
        annotation_ha="right",
        max_markers=MAX_PACKET_DROP_MARKERS,
        annotation_text=PACKET_DROP_CALLOUT_LABEL,
    )
    if not annotated:
        raise ValueError(
            "reactive DT buffer figure requires packet-drop events in the "
            "configured time window"
        )


def customize_proactive_buffer(plot, data, scenario):
    """Mark the proactive reference's measured queue-eviction time."""
    customize_buffer(plot, data, scenario)
    eviction_time_us = draw_queue_eviction_line(plot, data, scenario)
    draw_dram_absorption_and_sram_reserve(plot, data, scenario)
    annotate_queue_eviction(plot, eviction_time_us)
