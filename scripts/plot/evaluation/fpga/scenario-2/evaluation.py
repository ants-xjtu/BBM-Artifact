"""Figure 11. Per-flow DRAM occupancy and estimated write bandwidth.

Aggregate DRAM read/write throughput is measured by hardware counters.  The
per-flow write split is inferred from per-flow DRAM-occupancy slopes over the
two contention stages.  During the first stage no DRAM reads occur.  During
the second stage Flow 2 is still draining its earlier SRAM-resident packets, so
the measured DRAM reads belong to Flow 1.  Stage shares are applied to the
measured aggregate write-throughput trace, preserving the measured total.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import scripts.plot.common.plotting as myplot
from scripts.plot.common import styles as palette
from scripts.plot.common.fpga.queue_events import draw_migration_marker, draw_migration_boundary


CLOCK_MHZ = 400.0
CELL_BYTES = 512.0
CELL_BITS = CELL_BYTES * 8.0
BYTES_PER_MB = 1_000_000.0
BANDWIDTH_WINDOW_US = 100.0
PEAK_DRAM_GBPS = 800.0
THROUGHPUT_AVERAGE_US = 5

_SERIES_STYLES = myplot.comparison_line_styles(("flow1", "flow2", "read"))
FLOW0_COLOR = _SERIES_STYLES["flow1"]["color"]
FLOW1_COLOR = _SERIES_STYLES["flow2"]["color"]

PRIORITY_FLOW_DRAM_START_US = 8.1
SECOND_FLOW_DRAM_START_US = 25.9
READ_START_US = 39.0
PRIORITY_FLOW_BURST_END_US = 51.2
STAGES = (
    ("write_only", 26.0, READ_START_US),
    ("read_write", READ_START_US, PRIORITY_FLOW_BURST_END_US),
)


def _csv(data_dir: Path, bm: str, filename: str) -> pd.DataFrame:
    path = data_dir / bm / filename
    if not path.is_file():
        raise ValueError("missing Scenario 2 source CSV: {}".format(path))
    return pd.read_csv(path)


def _save(plot, output_dir: Path, filename: str) -> Path:
    # Text and Annotation artists exclude legends, axis labels, and ticks.
    for annotation in plot.ax.texts:
        annotation.set_fontsize(myplot.TESTBED_ANNOTATION_FONT_SIZE)
    output = output_dir / filename
    myplot.savefig(plot.fig, output, fixed_canvas=True)
    plt.close(plot.fig)
    return output


def _per_flow_occupancy(data_dir: Path, memory: str) -> pd.DataFrame:
    df = _csv(data_dir, "bbm", "{}_voq_len.csv".format(memory))
    result = pd.DataFrame({"time_us": df["Sample in Buffer"] / CLOCK_MHZ})
    for flow in (0, 1):
        result["flow{}".format(flow)] = (
            df["{}_voq_len_{}".format(memory, flow)]
            * CELL_BYTES
            / BYTES_PER_MB
        )
    return result


def _throughput(data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    return (
        _csv(data_dir, "bbm", "dram_read_throughput.csv"),
        _csv(data_dir, "bbm", "dram_write_throughput.csv"),
    )


def _dram_cells(data_dir: Path) -> pd.DataFrame:
    df = _csv(data_dir, "bbm", "dram_voq_len.csv")
    return pd.DataFrame(
        {
            "time_us": df["Sample in Buffer"] / CLOCK_MHZ,
            "flow0": df["dram_voq_len_0"],
            "flow1": df["dram_voq_len_1"],
        }
    )


def _occupancy_rate_gbps(
    dram_cells: pd.DataFrame,
    flow: int,
    start_us: float,
    end_us: float,
) -> float:
    if start_us < float(dram_cells["time_us"].min()) or end_us > float(
        dram_cells["time_us"].max()
    ):
        raise ValueError(
            "DRAM occupancy interval for Flow {} is outside [{}, {}) us".format(
                flow,
                start_us,
                end_us,
            )
        )
    start_cells, end_cells = np.interp(
        (start_us, end_us),
        dram_cells["time_us"],
        dram_cells["flow{}".format(flow)],
    )
    cells_per_us = (end_cells - start_cells) / (end_us - start_us)
    return float(cells_per_us * CELL_BITS / 1000.0)


def _interval_mean_gbps(
    throughput: pd.DataFrame,
    start_us: float,
    end_us: float,
) -> float:
    """Return a duration-weighted mean for one-microsecond counters.

    Row ``t`` records the rate over ``[t, t + 1)``.  Weighting the overlap is
    important for the second stage, whose measured endpoint is 51.2 us.
    """

    time_us = throughput["time"].to_numpy(dtype=float)
    overlap_us = np.maximum(
        0.0,
        np.minimum(time_us + 1.0, end_us) - np.maximum(time_us, start_us),
    )
    covered_us = float(overlap_us.sum())
    expected_us = end_us - start_us
    if not np.isclose(covered_us, expected_us):
        raise ValueError(
            "throughput trace covers {:.3f} of {:.3f} us in [{}, {})".format(
                covered_us,
                expected_us,
                start_us,
                end_us,
            )
        )
    return float(
        np.average(throughput["throughput_gbps"].to_numpy(), weights=overlap_us)
    )


def infer_contention_stages(data_dir: Path) -> dict[str, dict[str, float]]:
    """Infer per-flow write shares for the two common-DRAM stages.

    The returned shares are derived from occupancy slopes.  The measured
    aggregate write rate is reported separately so the plotted components can
    be scaled to, and exactly preserve, the hardware counter total.
    """

    return _contention_stages(_dram_cells(data_dir), *_throughput(data_dir))


def _contention_stages(dram_cells, read_raw, write_raw):
    stages: dict[str, dict[str, float]] = {}

    for name, start_us, end_us in STAGES:
        net0 = _occupancy_rate_gbps(dram_cells, 0, start_us, end_us)
        net1 = _occupancy_rate_gbps(dram_cells, 1, start_us, end_us)
        read_mean = _interval_mean_gbps(read_raw, start_us, end_us)
        write_mean = _interval_mean_gbps(write_raw, start_us, end_us)

        if name == "write_only":
            inferred0 = net0
            inferred1 = net1
        else:
            # The CSV's queue 1 (displayed as Flow 2) still drains its
            # pre-DRAM SRAM head; aggregate DRAM reads therefore restore the
            # write rate of queue 0 (displayed as Flow 1).
            inferred0 = net0 + read_mean
            inferred1 = net1

        inferred_total = inferred0 + inferred1
        if inferred_total <= 0:
            raise ValueError("non-positive inferred write rate in stage {}".format(name))

        share0 = inferred0 / inferred_total
        stages[name] = {
            "start_us": start_us,
            "end_us": end_us,
            "net_flow0_gbps": net0,
            "net_flow1_gbps": net1,
            "read_gbps": read_mean,
            "measured_write_gbps": write_mean,
            "flow0_share": share0,
            "flow1_share": 1.0 - share0,
            "scaled_flow0_write_gbps": write_mean * share0,
            "scaled_flow1_write_gbps": write_mean * (1.0 - share0),
        }
    return stages


def summarize_placement_phases(
    data_dir: Path,
    contention_stages: dict[str, dict[str, float]] | None = None,
) -> dict[str, dict[str, float]]:
    """Summarize the two reader-facing placement phases.

    The second phase spans both internal contention intervals.  Its per-flow
    averages retain the interval-specific inferred shares, but the paper plot
    presents the whole interval as one ``Flow 1 + Flow 2`` phase.
    """

    read_raw, write_raw = _throughput(data_dir)
    stages = contention_stages or _contention_stages(_dram_cells(data_dir), read_raw, write_raw)
    return _placement_phases(stages, read_raw, write_raw)


def _placement_phases(stages, read_raw, write_raw):
    phase1_start = PRIORITY_FLOW_DRAM_START_US
    phase1_end = SECOND_FLOW_DRAM_START_US
    phase1_write = _interval_mean_gbps(write_raw, phase1_start, phase1_end)

    first_start = SECOND_FLOW_DRAM_START_US
    first_end = READ_START_US
    second_start = READ_START_US
    second_end = PRIORITY_FLOW_BURST_END_US
    first_duration = first_end - first_start
    second_duration = second_end - second_start
    total_duration = first_duration + second_duration
    first_write = _interval_mean_gbps(write_raw, first_start, first_end)
    second_write = _interval_mean_gbps(write_raw, second_start, second_end)

    phase2_flow0 = (
        first_write * stages["write_only"]["flow0_share"] * first_duration
        + second_write * stages["read_write"]["flow0_share"] * second_duration
    ) / total_duration
    phase2_flow1 = (
        first_write * stages["write_only"]["flow1_share"] * first_duration
        + second_write * stages["read_write"]["flow1_share"] * second_duration
    ) / total_duration

    return {
        "flow1_only": {
            "start_us": phase1_start,
            "end_us": phase1_end,
            "read_gbps": _interval_mean_gbps(read_raw, phase1_start, phase1_end),
            "flow0_write_gbps": phase1_write,
            "flow1_write_gbps": 0.0,
        },
        "both_flows": {
            "start_us": first_start,
            "end_us": second_end,
            "read_gbps": _interval_mean_gbps(read_raw, first_start, second_end),
            "flow0_write_gbps": phase2_flow0,
            "flow1_write_gbps": phase2_flow1,
        },
    }


def _draw_placement_phases(plot, y_max: float) -> None:
    draw_migration_marker(plot.ax, PRIORITY_FLOW_DRAM_START_US, "Flow 1\nmigrates\n" + r"$t=8\,\mu$s", text_position=(0.13, 0.84), target_y_fraction=0.56)
    phases = (
        (
            SECOND_FLOW_DRAM_START_US,
            PRIORITY_FLOW_BURST_END_US,
            "Flow 2\nmigrates\n" + r"$t=26\,\mu$s",
            palette.DROP_FACE,
            palette.ROSE,
            (0.85, 0.19),
            0.24,
        ),
    )
    for (
        start_us,
        end_us,
        label,
        face_color,
        edge_color,
        text_position,
        target_y_fraction,
    ) in phases:
        draw_migration_boundary(plot.ax, start_us, palette.ROSE)
        plot.ax.annotate(
            label,
            xy=(start_us, y_max * target_y_fraction),
            xytext=text_position,
            textcoords="axes fraction",
            ha="center",
            va="center",
            color=edge_color,
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": face_color,
                "edgecolor": edge_color,
                "linewidth": 1.2,
                "alpha": 0.65,
            },
            arrowprops=(
                {"arrowstyle": "->", "color": edge_color}
            ),
            annotation_clip=True,
            zorder=201,
        )


@myplot.paper_panel
def render_per_queue_occupancy(
    data_dir: Path,
    output_dir: Path,
    memory: str,
) -> Path:
    if memory not in ("sram", "dram"):
        raise ValueError("unknown memory tier: {}".format(memory))

    data = _per_flow_occupancy(data_dir, memory)
    plot = myplot.LinePlot()
    plot.set_colors((FLOW0_COLOR, FLOW1_COLOR))
    series = (
        ("flow0", "Flow 1", "-"),
        ("flow1", "Flow 2", "-"),
    )
    max_usage = 0.0
    for column, label, linestyle in series:
        max_usage = max(max_usage, float(data[column].max()))
        plot.plot(
            data["time_us"],
            data[column],
            label=label,
            linestyle=linestyle,
        )
    # Keep only the headroom required by the phase callouts and legend.  A
    # 0.1-MB rounding step avoids the large empty band introduced by the old
    # 0.5-MB rounding (especially for SRAM).
    y_max = np.ceil(max_usage * 1.4 * 10.0) / 10.0
    plot.ax.set_xlim(-25, BANDWIDTH_WINDOW_US)
    plot.ax.set_ylim(0, y_max)
    plot.ax.set_xticks((0, 25, 50, 75, 100))
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Occupancy (MB)")
    _draw_placement_phases(plot, y_max)
    plot.ax.legend(loc="upper right")
    return _save(
        plot,
        output_dir,
        "differentiation-{}-per-queue-occupancy.pdf".format(memory),
    )


@myplot.paper_panel
def render_bandwidth_allocation(data_dir: Path, output_dir: Path) -> Path:
    read_raw, write_raw = _throughput(data_dir)
    stages = _contention_stages(_dram_cells(data_dir), read_raw, write_raw)
    phases = _placement_phases(stages, read_raw, write_raw)
    write_avg = write_raw.groupby(write_raw.index // THROUGHPUT_AVERAGE_US).mean()

    time_us = write_avg["time"].to_numpy()
    write_gbps = write_avg["throughput_gbps"].to_numpy()
    flow0_write = np.zeros_like(write_gbps)
    flow1_write = np.zeros_like(write_gbps)

    stage1 = stages["write_only"]
    stage2 = stages["read_write"]
    for index, time in enumerate(time_us):
        if time < SECOND_FLOW_DRAM_START_US:
            flow0_write[index] = write_gbps[index]
        elif time < READ_START_US:
            flow0_write[index] = write_gbps[index] * stage1["flow0_share"]
            flow1_write[index] = write_gbps[index] * stage1["flow1_share"]
        elif time < PRIORITY_FLOW_BURST_END_US:
            flow0_write[index] = write_gbps[index] * stage2["flow0_share"]
            flow1_write[index] = write_gbps[index] * stage2["flow1_share"]
        else:
            flow1_write[index] = write_gbps[index]

    plot = myplot.StackPlot()
    plot.plot(
        time_us,
        flow0_write,
        flow1_write,
        labels=("Flow 1", "Flow 2"),
        colors=(FLOW0_COLOR, FLOW1_COLOR),
        alpha=1,
    )
    plot.ax.set_xlim(-25, BANDWIDTH_WINDOW_US)
    plot.ax.set_ylim(0, 1000)
    plot.ax.set_xticks((0, 25, 50, 75, 100))
    plot.ax.set_yticks((0, 400, 800))
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Throughput (Gbps)")
    draw_migration_marker(plot.ax, PRIORITY_FLOW_DRAM_START_US, "Flow 1\nmigrates\n" + r"$t=8\,\mu$s", text_position=(0.13, 0.84), target_y_fraction=0.56)
    draw_migration_boundary(plot.ax, SECOND_FLOW_DRAM_START_US, palette.ROSE)

    phase1 = phases["flow1_only"]
    phase2 = phases["both_flows"]
    plot.ax.annotate(
        "Flow 2\nmigrates\n" + r"$t=26\,\mu$s",
        xy=(SECOND_FLOW_DRAM_START_US, 790),
        xytext=(0.85, 0.52),
        textcoords="axes fraction",
        arrowprops={"arrowstyle": "->", "color": palette.ROSE},
        ha="center",
        va="center",
        color=palette.ROSE,
        zorder=200,
        bbox={
            "boxstyle": "round,pad=0.25",
            "facecolor": palette.DROP_FACE,
            "edgecolor": palette.ROSE,
            "linewidth": 1.2,
            "alpha": 0.65,
        },
    )

    # Match S1's white, shared-size labels inside each write-bandwidth area.
    for x, y, value in (
        (19.0, 270.0, phase1["flow0_write_gbps"]),
        (39.0, 215.0, phase2["flow0_write_gbps"]),
        (33.0, 530.0, phase2["flow1_write_gbps"]),
    ):
        plot.ax.text(
            x, y,
            r"$\sim${:.0f}".format(value) + "\nGbps",
            ha="center",
            va="center",
            color="white",
            zorder=250,
        )
    plot.ax.legend(loc="upper right")
    return _save(plot, output_dir, "differentiation-bandwidth.pdf")
