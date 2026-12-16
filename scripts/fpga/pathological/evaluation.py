"""Figure 10. BBM occupancy and DRAM throughput from the scenario 1 captures."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import scripts.common.plotting as myplot
from scripts.fpga.common.config import DEFAULT_ATTAIN_DRAM_BANDWIDTH_BPS


CLOCK_MHZ = 400.0
CELL_BYTES = 512.0
BYTES_PER_MIB = 1024.0 * 1024.0
WINDOW_US = 100.0
PEAK_DRAM_GBPS = 800.0
ATTAINABLE_DRAM_GBPS = DEFAULT_ATTAIN_DRAM_BANDWIDTH_BPS / 1e9
SERIES_COLORS = tuple(
    style["color"] for style in myplot.comparison_line_styles(("sram", "dram")).values()
)


def _csv(data_dir: Path, bm: str, filename: str) -> pd.DataFrame:
    path = data_dir / bm / filename
    if not path.is_file():
        raise ValueError("missing Scenario 1 source CSV: {}".format(path))
    return pd.read_csv(path)


def _occupancy_data(data_dir: Path, memory: str) -> dict[str, pd.Series]:
    df = _csv(data_dir, "bbm", "{}_buffer_usage.csv".format(memory))
    return {
        "time_us": df["Sample in Buffer"] / CLOCK_MHZ,
        "usage_mib": df["{}_usage".format(memory)] * CELL_BYTES / BYTES_PER_MIB,
    }


def _throughput_data(data_dir: Path, operation: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = _csv(data_dir, "bbm", "dram_{}_throughput.csv".format(operation))
    averaged = raw.groupby(raw.index // 5).mean()
    return raw, averaged


def _save(plot, output_dir: Path, filename: str) -> Path:
    output = output_dir / filename
    myplot.savefig(plot.fig, output, fixed_canvas=True)
    plt.close(plot.fig)
    return output


@myplot.paper_panel
def render_bbm_occupancy(data_dir: Path, output_dir: Path) -> Path:
    plot = myplot.LinePlot()
    plot.set_colors(SERIES_COLORS)
    for memory, label in (("sram", "SRAM"), ("dram", "DRAM")):
        data = _occupancy_data(data_dir, memory)
        plot.plot(data["time_us"], data["usage_mib"], label=label)
    plot.ax.set_xlim(0, WINDOW_US)
    plot.ax.set_ylim(0, 2.0)
    plot.ax.set_xticks(np.linspace(0, WINDOW_US, 5))
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    # Preserve the publication's legacy MB label and binary conversion.
    plot.ax.set_ylabel("Occupancy (MB)")
    plot.ax.legend()
    return _save(
        plot,
        output_dir,
        "buffer-occupancy-pathological-bbm.pdf",
    )


@myplot.paper_panel
def render_bbm_bandwidth(data_dir: Path, output_dir: Path) -> Path:
    read_raw, read_avg = _throughput_data(data_dir, "read")
    write_raw, write_avg = _throughput_data(data_dir, "write")

    plot = myplot.StackPlot()
    plot.plot(
        read_avg["time"],
        read_avg["throughput_gbps"],
        write_avg["throughput_gbps"],
        labels=("Read", "Write"),
        colors=SERIES_COLORS,
        alpha=1,
    )
    plot.ax.set_xlim(0, WINDOW_US)
    plot.ax.set_ylim(0, PEAK_DRAM_GBPS)
    plot.ax.set_xticks(np.linspace(0, WINDOW_US, 5))
    plot.ax.set_yticks(np.arange(0, PEAK_DRAM_GBPS + 1, 200))
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Throughput (Gbps)")
    plot.ax.axhline(
        ATTAINABLE_DRAM_GBPS,
        **myplot.bandwidth_capacity_reference_style(),
    )
    plot.ax.text(
        WINDOW_US - 1,
        ATTAINABLE_DRAM_GBPS + 5,
        "Attainable Max Bandwidth",
        ha="right",
        va="bottom",
        color="black",
    )

    visible_read = read_raw.loc[read_raw["time"].between(0, WINDOW_US)]
    visible_write = write_raw.loc[write_raw["time"].between(0, WINDOW_US)]
    read_mean = visible_read.loc[
        visible_read["throughput_gbps"] > 0,
        "throughput_gbps",
    ].mean()
    write_mean = visible_write.loc[
        visible_write["throughput_gbps"] > 0,
        "throughput_gbps",
    ].mean()
    plot.ax.text(
        30,
        460,
        "Write:\n" + r"$\sim${:.0f}Gbps".format(write_mean),
        ha="center",
        va="center",
        color="white",
        zorder=200,
    )
    plot.ax.text(
        60,
        110,
        r"Read: $\sim${:.0f}Gbps".format(read_mean),
        ha="center",
        va="center",
        color="white",
        zorder=200,
    )
    # Match the existing publication panel's explicit legend placement.
    plot.ax.legend(loc="center right")
    return _save(
        plot,
        output_dir,
        "dram-throughput-pathological-bbm.pdf",
    )
