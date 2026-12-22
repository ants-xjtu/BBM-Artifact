"""Queue migration annotations shared by the pathological and reactive scenarios."""

import numpy as np
from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker

from scripts.plot.common import styles as palette
from scripts.plot.common.fpga.queue_events import migration_time_us
from scripts.plot.common.plotting import tex_line_metrics


def migration_point(data):
    """Infer migration time from the queue states in this capture."""
    time_us = migration_time_us(data["bm_logdir"])
    return time_us, np.interp(time_us, data["sram_time_us"], data["sram_usage_mb"])


def annotate_migration(plot, time_us, target_mb, label, position, *, ha="left"):
    """Align the two callout lines and size the arrow's frame to their combined height."""
    plot.ax.axvline(time_us, color=palette.GOLD, linestyle="dashed", linewidth=1.6, zorder=200)
    fontsize = 22
    _, gap = tex_line_metrics(label, fontsize)
    style = dict(color=palette.PHASE_TEXT, fontsize=fontsize, fontweight="bold")
    lines = [TextArea(text, textprops=style) for text in (rf"$t={time_us}\mu$s:", label)]
    callout = AnnotationBbox(
        VPacker(children=lines, align=ha, pad=0, sep=gap),
        xy=(time_us, target_mb),
        xybox=position,
        box_alignment=(1 if ha == "right" else 0, 0.5),
        fontsize=fontsize,
        bboxprops={
            "boxstyle": "round,pad=0.3",
            "facecolor": palette.PHASE_FACE,
            "edgecolor": palette.GOLD,
            "linewidth": 1.2,
            "alpha": 0.5,
        },
        arrowprops={"arrowstyle": "->", "color": palette.GOLD, "linewidth": 1.6},
        zorder=201,
    )
    plot.ax.add_artist(callout)
