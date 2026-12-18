"""Queue migration annotations shared by the pathological and reactive scenarios."""

from pathlib import Path
import warnings

import numpy as np
from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
from matplotlib.texmanager import TexManager

from scripts.common import styles as palette
from scripts.common.fpga.queue_events import migration_time_us


PAPER_CAPTURES = Path(__file__).resolve().parents[2] / "paper/data/motivation"


def migration_point(data, paper_time_us):
    """Use the paper's annotation time for archived plots and VOQ events for new runs."""
    capture = data["bm_logdir"].resolve()
    if capture.is_relative_to(PAPER_CAPTURES):
        time_us = paper_time_us
    elif (capture / "voq_state.csv").is_file():
        time_us = migration_time_us(capture)
    else:
        warnings.warn(
            f"No voq_state.csv in {capture}. Using the paper's {paper_time_us} µs "
            "migration annotation.",
            stacklevel=2,
        )
        time_us = paper_time_us
    return time_us, np.interp(time_us, data["sram_time_us"], data["sram_usage_mb"])


def annotate_migration(plot, time_us, target_mb, label, position, *, ha="left", linespacing=1.0):
    """Align the two callout lines and size the arrow's frame to their combined height."""
    plot.ax.axvline(time_us, color=palette.GOLD, linestyle="dashed", linewidth=1.6, zorder=200)
    # Matplotlib ignores Text.linespacing with usetex. The paper scales the
    # second line's ascent, leaving the first line and final descent unchanged.
    fontsize = 22
    gap = 0
    if linespacing != 1:
        _, height, descent = TexManager.get_text_width_height_descent(label, fontsize)
        gap = (linespacing - 1) * (height - descent)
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
