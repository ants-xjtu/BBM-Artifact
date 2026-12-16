"""Scenario 3 Evaluation panels from original FPGA counters.

Queue occupancy is net stored backlog, not a read/write bandwidth counter.
All time axes retain capture time; no smoothing or resampling is performed.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import scripts.common.plotting as myplot
from scripts.fpga.common import data as fpga
from scripts.fpga.granularity.config import (
    MEMORIES,
    SCENARIO,
    TIME_TICKS_US,
    WINDOW_US,
)
from scripts.fpga.common.accumulation_phase import (
    draw_joint_accumulation_phase,
    joint_accumulation_interval_us,
)


JOINT_ACCUMULATION_END_US = 120.0


def _source(data_dir, method, filename):
    path = Path(data_dir) / method / filename
    if not path.is_file():
        raise ValueError(f"missing Scenario 3 source: {path}")
    return path


def _visible(time_us, values):
    data = pd.DataFrame({"time_us": np.asarray(time_us, dtype=float),
                         "value": np.asarray(values, dtype=float)})
    if not np.isfinite(data.to_numpy()).all():
        raise ValueError("source contains non-finite samples")
    if (data.value < 0).any() or (data.time_us.diff().dropna() <= 0).any():
        raise ValueError("source requires nonnegative values and increasing time")
    if data.time_us.iloc[0] > 0.01 or data.time_us.iloc[-1] < WINDOW_US:
        raise ValueError("source does not cover the 0--240 us capture window")
    return data.loc[data.time_us.between(0, WINDOW_US)].reset_index(drop=True)


def load_occupancy(data_dir, memory):
    if memory not in MEMORIES:
        raise ValueError(f"unknown memory: {memory}")
    path = _source(data_dir, "bbm", f"{memory}_usage.csv")
    reader = {"sram": fpga.read_sram_usage, "dram": fpga.read_dram_usage}[memory]
    df = reader(path.parent)
    return _visible(df.time * 1e6, df.usage / 1_000_000)


def _axes(plot, ylabel, maximum):
    plot.ax.set_xlim(0, WINDOW_US)
    plot.ax.set_xticks(TIME_TICKS_US)
    plot.ax.set_ylim(0, maximum)
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel(ylabel)


def _limit(peak, step, headroom=1.10):
    return max(step, float(np.ceil(peak * headroom / step) * step))


def _first_growth_time_us(data):
    """Return the first sample where an occupancy trace increases."""

    time_us = np.asarray(data["time_us"], dtype=float)
    values = np.asarray(data["value"], dtype=float)
    growth = np.diff(values) > 0
    indices = np.flatnonzero(growth)
    if indices.size == 0:
        raise ValueError("occupancy trace does not grow")
    return float(time_us[indices[0] + 1])


def _joint_accumulation_data(aggregate):
    """Adapt aggregate occupancy traces to the shared phase annotator."""

    return {
        "sram_time_us": aggregate["sram"]["time_us"],
        "sram_usage_mb": aggregate["sram"]["value"],
        "dram_time_us": aggregate["dram"]["time_us"],
        "dram_usage_mb": aggregate["dram"]["value"],
    }


def _joint_growth_start_us(aggregate, start_us, end_us):
    """Find the first measured sample where both tiers grow after SRAM's minimum."""
    aligned = aggregate["sram"].rename(columns={"value": "sram"}).merge(
        aggregate["dram"].rename(columns={"value": "dram"}),
        on="time_us", validate="one_to_one",
    )
    rising = (aligned.time_us.between(start_us, end_us)
              & aligned.sram.diff().gt(0) & aligned.dram.diff().gt(0))
    if not rising.any():
        raise ValueError("no simultaneous SRAM and DRAM growth in the interval")
    return float(aligned.loc[rising, "time_us"].iloc[0])


def _save(plot, output_dir, filename):
    # Text and Annotation artists exclude legends, axis labels, and ticks.
    for annotation in plot.ax.texts:
        annotation.set_fontsize(myplot.TESTBED_ANNOTATION_FONT_SIZE)
    output = output_dir / filename
    myplot.savefig(plot.fig, output, fixed_canvas=True)
    plt.close(plot.fig)
    return output


def render_paper_figures(data_dir, output_dir):
    """Render the aggregate BBM occupancy panel used in Figure 12(a)."""
    data_dir, output_dir = Path(data_dir).expanduser(), Path(output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    aggregate = {memory: load_occupancy(data_dir, memory) for memory in MEMORIES}
    memory_styles = myplot.comparison_line_styles(MEMORIES)
    plot = myplot.LinePlot()
    for memory in MEMORIES:
        df = aggregate[memory]
        plot.plot(df.time_us, df.value, label=memory.upper(), **memory_styles[memory])
    maximum = _limit(max(d.value.max() for d in aggregate.values()), 0.5, headroom=1.5)
    _axes(plot, "Occupancy (MB)", maximum)
    joint_data = _joint_accumulation_data(aggregate)
    joint_interval = joint_accumulation_interval_us(
        joint_data,
        SCENARIO,
        _first_growth_time_us(aggregate["dram"]),
        end_time_us=JOINT_ACCUMULATION_END_US,
        refine_start_to_sram_minimum=True,
    )
    joint_interval = (
        _joint_growth_start_us(aggregate, *joint_interval),
        joint_interval[1],
    )
    plot.ax.set_xlim(0, WINDOW_US + 60)
    plot.ax.set_xticks((*TIME_TICKS_US, WINDOW_US + 60))
    draw_joint_accumulation_phase(
        plot, joint_data, SCENARIO,
        joint_interval[0], end_time_us=joint_interval[1],
        label="Queues\nSRAM-DRAM\nInterleave",
        refine_start_to_sram_minimum=False,
        label_y_fraction=0.94, label_vertical_alignment="top",
        draw_arrows=False,
    )
    return [_save(plot, output_dir, "granularity-bbm-occupancy.pdf")]
