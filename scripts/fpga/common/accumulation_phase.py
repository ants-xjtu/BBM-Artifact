"""Shared annotations for concurrent SRAM--DRAM accumulation phases."""

import numpy as np

from scripts.common import styles as palette


JOINT_ACCUMULATION_FACE_COLOR = palette.ACCUMULATION_FACE
JOINT_ACCUMULATION_ALPHA = 0.72
JOINT_ACCUMULATION_LABEL = "Concurrent accumulation"
JOINT_ACCUMULATION_LABEL_FACE_COLOR = palette.CALLOUT_FACE
JOINT_ACCUMULATION_LABEL_TEXT_COLOR = palette.CALLOUT_TEXT
JOINT_ACCUMULATION_LABEL_EDGE_COLOR = palette.CALLOUT_TEXT


def joint_accumulation_interval_us(
    data,
    scenario,
    start_time_us,
    end_time_us=None,
    refine_start_to_sram_minimum=True,
):
    """Return a measured concurrent-accumulation interval."""
    sram_time_us = np.asarray(data["sram_time_us"], dtype=float)
    sram_usage_mb = np.asarray(data["sram_usage_mb"], dtype=float)
    dram_time_us = np.asarray(data["dram_time_us"], dtype=float)
    dram_usage_mb = np.asarray(data["dram_usage_mb"], dtype=float)

    visible = (
        np.isfinite(sram_time_us)
        & np.isfinite(sram_usage_mb)
        & (sram_time_us >= start_time_us)
        & (sram_time_us <= scenario.max_time_us)
    )
    if end_time_us is not None:
        if not start_time_us < end_time_us <= scenario.max_time_us:
            raise ValueError(
                "joint accumulation end at {} us must follow its start "
                "at {} us and remain inside the displayed window".format(
                    end_time_us,
                    start_time_us,
                )
            )
        visible &= sram_time_us <= end_time_us
    if not np.any(visible):
        raise ValueError("no SRAM occupancy samples after accumulation starts")

    visible_indices = np.flatnonzero(visible)
    if end_time_us is None:
        aligned_dram_mb = np.interp(
            sram_time_us[visible_indices], dram_time_us, dram_usage_mb
        )
        total_occupancy_mb = sram_usage_mb[visible_indices] + aligned_dram_mb
        end_offset = int(np.argmax(total_occupancy_mb))
        candidate_indices = visible_indices[: end_offset + 1]
        end_us = float(sram_time_us[visible_indices[end_offset]])
    else:
        candidate_indices = visible_indices
        end_us = float(end_time_us)
    if refine_start_to_sram_minimum:
        start_index = candidate_indices[
            int(np.argmin(sram_usage_mb[candidate_indices]))
        ]
        start_us = float(sram_time_us[start_index])
    else:
        start_us = float(start_time_us)
    if end_us <= start_us:
        raise ValueError(
            "joint accumulation interval is empty: [{}, {}] us".format(
                start_us, end_us
            )
        )
    return start_us, end_us


def draw_joint_accumulation_phase(
    plot,
    data,
    scenario,
    start_time_us,
    end_time_us=None,
    label=JOINT_ACCUMULATION_LABEL,
    refine_start_to_sram_minimum=True,
    label_y_fraction=0.02,
    label_vertical_alignment="bottom",
    draw_arrows=True,
):
    """Shade and label a concurrent SRAM--DRAM allocation phase."""
    start_us, end_us = joint_accumulation_interval_us(
        data,
        scenario,
        start_time_us,
        end_time_us=end_time_us,
        refine_start_to_sram_minimum=refine_start_to_sram_minimum,
    )
    plot.ax.axvspan(
        start_us,
        end_us,
        facecolor=JOINT_ACCUMULATION_FACE_COLOR,
        edgecolor="none",
        alpha=JOINT_ACCUMULATION_ALPHA,
        linewidth=0,
        zorder=0,
    )

    center_us = (start_us + end_us) / 2
    y_max_mb = plot.ax.get_ylim()[1]
    if draw_arrows:
        series_colors = {
            line.get_label(): line.get_color() for line in plot.ax.get_lines()
        }
        arrow_gap_us = min(
            (end_us - start_us) * 0.12,
            scenario.max_time_us * 0.0125,
        )
        for x_us, color in (
            (center_us - arrow_gap_us, series_colors.get("SRAM", palette.SRAM_ARROW)),
            (center_us + arrow_gap_us, series_colors.get("DRAM", palette.GREEN)),
        ):
            plot.ax.annotate(
                "",
                xy=(x_us, y_max_mb * 0.20),
                xytext=(x_us, y_max_mb * 0.08),
                arrowprops={
                    "arrowstyle": "-|>",
                    "color": color,
                    "linewidth": 1.8,
                },
                annotation_clip=True,
                zorder=201,
            )
    _draw_joint_phase_label(plot, center_us, label, label_y_fraction,
                            label_vertical_alignment)
    return start_us, end_us


def _draw_joint_phase_label(plot, center_us, label, label_y_fraction, label_vertical_alignment):
    plot.ax.text(
        center_us,
        plot.ax.get_ylim()[1] * label_y_fraction,
        label,
        ha="center",
        va=label_vertical_alignment,
        color=JOINT_ACCUMULATION_LABEL_TEXT_COLOR,
        bbox={
            "boxstyle": "round,pad=0.2",
            "facecolor": JOINT_ACCUMULATION_LABEL_FACE_COLOR,
            "edgecolor": JOINT_ACCUMULATION_LABEL_EDGE_COLOR,
            "linewidth": 0.9,
            "alpha": 0.85,
        },
        zorder=201,
    )
