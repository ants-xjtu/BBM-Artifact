"""Shared queue-state event extraction for experiment figures."""

from pathlib import Path

import numpy as np
import pandas as pd

from scripts.plot.common import styles as palette
import scripts.plot.common.plotting as myplot


FPGA_CLOCK_MHZ = 400.0


def migration_time_us(bm_logdir):
    """Return the rounded time when all queues entering DRAM have migrated."""
    state_path = Path(bm_logdir) / "voq_state.csv"
    states = pd.read_csv(state_path)
    state_columns = [
        column for column in states.columns if column.startswith("voq_state_")
    ]
    if not state_columns:
        raise ValueError("{} has no VOQ-state columns".format(state_path))

    first_transitions_us = []
    for column in state_columns:
        entered_dram = states[column].eq(1) & states[column].shift(
            fill_value=0
        ).eq(0)
        if entered_dram.any():
            sample = states.loc[entered_dram, "Sample in Buffer"].iloc[0]
            first_transitions_us.append(sample / FPGA_CLOCK_MHZ)

    if not first_transitions_us:
        raise ValueError("{} contains no SRAM-to-DRAM transition".format(state_path))

    return int(np.rint(max(first_transitions_us)))


MIGRATION_MARKER_COLOR = palette.GOLD


def draw_migration_boundary(ax, time_us, color=MIGRATION_MARKER_COLOR, *, ymax=1.0):
    """Draw a migration onset using shared line settings, outside the legend."""
    return ax.axvline(time_us, ymax=ymax, color=color, linestyle="--", zorder=190)


def draw_migration_marker(ax, time_us, label, *, text_position=(0.28, 0.89), target_y_fraction=0.72):
    """Mark a queue's migration onset with a shared yellow dashed line."""
    line = draw_migration_boundary(ax, time_us)
    ax.annotate(
        label,
        xy=(time_us, target_y_fraction), xycoords=("data", "axes fraction"),
        xytext=text_position, textcoords="axes fraction",
        ha="center", va="center",
        **myplot.testbed_yellow_callout_style(),
        zorder=201,
    )
    return line
