"""Figure 13. BBM occupancy and DRAM bandwidth during the first burst."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scripts.common import styles as palette
import scripts.common.plotting as myplot


CLOCK_MHZ = 400.0
CELL_BYTES = 512.0
BYTES_PER_MB = 1_000_000.0
OCCUPANCY_WINDOW_US = 160.0
THROUGHPUT_AVERAGE_US = 5
PEAK_DRAM_GBPS = 800.0

_MEMORY_STYLES = myplot.comparison_line_styles(("sram", "dram"))
SRAM_COLOR = _MEMORY_STYLES["sram"]["color"]
DRAM_COLOR = _MEMORY_STYLES["dram"]["color"]
DRAM_ABSORPTION_EDGE_COLOR = palette.GOLD
DRAM_ABSORPTION_FACE_COLOR = palette.CALLOUT_FACE
DRAM_ABSORPTION_LABEL_COLOR = palette.CALLOUT_TEXT
_OPERATION_STYLES = myplot.comparison_line_styles(("read", "write"))
READ_COLOR = _OPERATION_STYLES["read"]["color"]
WRITE_COLOR = _OPERATION_STYLES["write"]["color"]


def _csv(data_dir: Path, bm: str, filename: str) -> pd.DataFrame:
    path = data_dir / bm / filename
    if not path.is_file():
        raise ValueError("missing Scenario 4 source CSV: {}".format(path))
    return pd.read_csv(path)


def _save(plot, output_dir: Path, filename: str) -> Path:
    # Text and Annotation artists exclude legends, axis labels, and ticks.
    for annotation in plot.ax.texts:
        annotation.set_fontsize(myplot.TESTBED_ANNOTATION_FONT_SIZE)
    output = output_dir / filename
    myplot.savefig(plot.fig, output, fixed_canvas=True)
    plt.close(plot.fig)
    return output


def _occupancy_data(data_dir: Path, memory: str) -> pd.DataFrame:
    if memory not in ("sram", "dram"):
        raise ValueError("unknown memory tier: {}".format(memory))
    df = _csv(data_dir, "bbm", "{}_buffer_usage.csv".format(memory))
    required = {"Sample in Buffer", "{}_usage".format(memory)}
    if not required.issubset(df.columns):
        raise ValueError(
            "Scenario 4 {} trace lacks columns {}".format(
                memory.upper(),
                sorted(required - set(df.columns)),
            )
        )
    result = pd.DataFrame(
        {
            "time_us": df["Sample in Buffer"] / CLOCK_MHZ,
            "usage_mb": (
                df["{}_usage".format(memory)] * CELL_BYTES / BYTES_PER_MB
            ),
        }
    )
    if not np.isfinite(result.to_numpy(dtype=float)).all():
        raise ValueError(
            "Scenario 4 {} trace contains non-finite data".format(memory.upper())
        )
    return result


def _visible_occupancy(data_dir: Path, memory: str) -> pd.DataFrame:
    data = _occupancy_data(data_dir, memory)
    visible = data[
        (data["time_us"] >= 0) & (data["time_us"] <= OCCUPANCY_WINDOW_US)
    ]
    if len(visible) < 2:
        raise ValueError(
            "Scenario 4 {} trace does not cover the occupancy window".format(
                memory.upper()
            )
        )
    return visible


def _throughput_data(
    data_dir: Path,
    operation: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load raw DRAM throughput and the five-microsecond paper trace."""

    if operation not in ("read", "write"):
        raise ValueError("unknown DRAM operation: {}".format(operation))
    df = _csv(data_dir, "bbm", "dram_{}_throughput.csv".format(operation))
    required = {"time", "throughput_gbps"}
    if not required.issubset(df.columns):
        raise ValueError(
            "Scenario 4 DRAM {} trace lacks columns {}".format(
                operation,
                sorted(required - set(df.columns)),
            )
        )
    raw = df.loc[:, ["time", "throughput_gbps"]].copy()
    if not np.isfinite(raw.to_numpy(dtype=float)).all():
        raise ValueError(
            "Scenario 4 DRAM {} trace contains non-finite data".format(
                operation
            )
        )
    if (raw["throughput_gbps"] < 0).any():
        raise ValueError(
            "Scenario 4 DRAM {} trace contains negative throughput".format(
                operation
            )
        )
    averaged = raw.groupby(raw.index // THROUGHPUT_AVERAGE_US).mean()
    return raw, averaged


def _interval_mean_gbps(
    throughput: pd.DataFrame,
    start_us: float,
    end_us: float,
) -> float:
    """Return the mean counter value over a half-open microsecond interval."""

    visible = throughput[
        (throughput["time"] >= start_us) & (throughput["time"] < end_us)
    ]
    if visible.empty:
        raise ValueError(
            "DRAM throughput trace has no samples in [{}, {}) us".format(
                start_us,
                end_us,
            )
        )
    return float(visible["throughput_gbps"].mean())


def _first_growth_time_us(data: pd.DataFrame) -> float:
    growth = np.diff(data["usage_mb"].to_numpy(dtype=float)) > 0
    growth_indices = np.flatnonzero(growth)
    if growth_indices.size == 0:
        raise ValueError("DRAM occupancy does not grow in the displayed window")
    return float(data["time_us"].iloc[int(growth_indices[0]) + 1])


def _first_peak_time_us(data: pd.DataFrame) -> float:
    values = data["usage_mb"].to_numpy(dtype=float)
    peak_indices = np.flatnonzero(values == np.max(values))
    if peak_indices.size == 0:
        raise ValueError("DRAM occupancy has no peak in the displayed window")
    return float(data["time_us"].iloc[int(peak_indices[0])])


def summarize_bbm_occupancy(data_dir: Path) -> dict[str, float]:
    """Return the measured BBM timing and peaks used by the occupancy panel."""

    sram = _visible_occupancy(data_dir, "sram")
    dram = _visible_occupancy(data_dir, "dram")
    dram_start_us = _first_growth_time_us(dram)
    dram_end_us = _first_peak_time_us(dram)
    if not dram_start_us < dram_end_us <= OCCUPANCY_WINDOW_US:
        raise ValueError("invalid DRAM absorption interval")
    return {
        "dram_start_us": dram_start_us,
        "dram_end_us": dram_end_us,
        "sram_peak_mb": float(sram["usage_mb"].max()),
        "dram_peak_mb": float(dram["usage_mb"].max()),
    }


def _rounded_y_limit(maximum: float, step: float, headroom: float = 1.10) -> float:
    if not np.isfinite(maximum) or maximum < 0:
        raise ValueError("plot maximum must be a finite non-negative value")
    return max(step, float(np.ceil(maximum * headroom / step) * step))


@myplot.paper_panel
def render_bbm_occupancy(data_dir: Path, output_dir: Path) -> Path:
    sram = _visible_occupancy(data_dir, "sram")
    dram = _visible_occupancy(data_dir, "dram")
    summary = summarize_bbm_occupancy(data_dir)
    dram_start_us = summary["dram_start_us"]
    dram_end_us = summary["dram_end_us"]

    plot = myplot.LinePlot()
    plot.set_colors((SRAM_COLOR, DRAM_COLOR))
    plot.plot(sram["time_us"], sram["usage_mb"], label="SRAM")
    plot.plot(dram["time_us"], dram["usage_mb"], label="DRAM")

    visible_peak = max(summary["sram_peak_mb"], summary["dram_peak_mb"])
    y_max = _rounded_y_limit(visible_peak, 0.5)
    plot.ax.set_xlim(0, OCCUPANCY_WINDOW_US)
    plot.ax.set_ylim(0, y_max)
    plot.ax.set_xticks((0, 40, 80, 120, 160))
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Occupancy (MB)")

    plot.ax.axvline(
        dram_start_us,
        color=DRAM_ABSORPTION_EDGE_COLOR,
        linestyle="--",
        linewidth=2.0,
        zorder=150,
    )
    plot.ax.annotate(
        r"$t={:g}\,\mu$s:" "\n" "Migrate".format(round(dram_start_us)),
        xy=(dram_start_us, y_max * 0.25),
        xycoords="data",
        xytext=(0.40, 0.25),
        textcoords="axes fraction",
        ha="center",
        va="center",
        **myplot.testbed_yellow_callout_style(),
        annotation_clip=True,
        zorder=200,
    )
    plot.ax.legend()
    return _save(plot, output_dir, "reactive-bbm-occupancy.pdf")


@myplot.paper_panel
def render_bbm_bandwidth(data_dir: Path, output_dir: Path) -> Path:
    """Render BBM's DRAM read/write bandwidth over one traffic cycle."""

    read_raw, read_avg = _throughput_data(data_dir, "read")
    write_raw, write_avg = _throughput_data(data_dir, "write")
    if not np.array_equal(read_avg["time"].to_numpy(), write_avg["time"].to_numpy()):
        raise ValueError("Scenario 4 DRAM read/write traces are not aligned")

    time_us = read_avg["time"].to_numpy(dtype=float)
    read_gbps = read_avg["throughput_gbps"].to_numpy(dtype=float)
    write_gbps = write_avg["throughput_gbps"].to_numpy(dtype=float)
    visible = (time_us >= 0) & (time_us <= OCCUPANCY_WINDOW_US)
    if visible.sum() < 2:
        raise ValueError("Scenario 4 DRAM bandwidth trace does not cover 0--160 us")

    plot = myplot.StackPlot()
    plot.plot(
        time_us[visible],
        read_gbps[visible],
        write_gbps[visible],
        labels=("Read", "Write"),
        colors=(READ_COLOR, WRITE_COLOR),
        alpha=1,
    )
    stack_peak = float(np.max(read_gbps[visible] + write_gbps[visible]))
    y_max = _rounded_y_limit(max(stack_peak, PEAK_DRAM_GBPS), 100.0)
    plot.ax.set_xlim(0, OCCUPANCY_WINDOW_US)
    plot.ax.set_ylim(0, y_max)
    plot.ax.set_xticks((0, 40, 80, 120, 160))
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Throughput (Gbps)")

    write_mean = _interval_mean_gbps(write_raw, 10.0, 40.0)
    read_mean = _interval_mean_gbps(read_raw, 40.0, OCCUPANCY_WINDOW_US)
    plot.ax.text(
        25,
        y_max * 0.42,
        "Write:\n" + r"$\sim${:.0f}".format(write_mean) + "\nGbps",
        ha="center",
        va="center",
        color="white",
        zorder=200,
    )
    plot.ax.text(
        100,
        95,
        "Read: " + r"$\sim${:.0f} Gbps".format(read_mean),
        ha="center",
        va="center",
        color="white",
        zorder=200,
    )
    plot.ax.legend()
    return _save(plot, output_dir, "reactive-bbm-bandwidth.pdf")
