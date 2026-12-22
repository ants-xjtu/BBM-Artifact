"""Shared base renderer for each figure type."""

from pathlib import Path

import matplotlib.pyplot as plt

import scripts.plot.common.plotting as myplot
import scripts.plot.common.fpga.data as pfpga

from .config import ScenarioSpec


def render_drop_comparison(scenario, drops_by_bm):
    """Use the same cumulative counters as the individual occupancy panels."""
    plot = myplot.LinePlot()
    plot.set_colors(myplot.INITIAL_COLORS[1:])
    for bm in scenario.bms:
        df = drops_by_bm[bm]
        plot.plot(
            df["time"] * 1e6, df["dropped_bytes"] / 1024,
            label=scenario.bm_display_names.get(bm, bm),
        )

    plot.ax.set_xlim(0, scenario.max_time_us)
    plot.ax.set_ylim(0, scenario.max_drops_kb)
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Dropped Data (KB)")
    return plot


def render_buffer(scenario, bm_logdir):
    df_sram = pfpga.read_sram_usage(str(bm_logdir))
    df_dram = pfpga.read_dram_usage(str(bm_logdir))
    data = {
        "bm_logdir": Path(bm_logdir),
        "sram_time_us": df_sram["time"] * 1e6,
        "sram_usage_mb": df_sram["usage"] / 1024 / 1024,
        "dram_time_us": df_dram["time"] * 1e6,
        "dram_usage_mb": df_dram["usage"] / 1024 / 1024,
    }

    series = {
        "sram": (data["sram_time_us"], data["sram_usage_mb"], "SRAM"),
        "dram": (data["dram_time_us"], data["dram_usage_mb"], "DRAM"),
    }
    plot = myplot.LinePlot()
    plot.set_colors(myplot.INITIAL_COLORS[1:])
    for name in scenario.buffer_series:
        time_us, usage_mb, label = series[name]
        plot.plot(time_us, usage_mb, label=label)
    plot.ax.set_xlim(0, scenario.max_time_us)
    plot.ax.set_ylim(0, scenario.max_buffer_mb)
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Occupancy (MB)")
    return plot, data


def render_bandwidth(scenario, bm_logdir):
    # Figures 3b and 4b use request bandwidth minus writes. The read-return
    # counter measures a different event and is not needed for the time axis.
    directory = Path(bm_logdir)
    write = pfpga.read_dram_throughput(directory / "dram_write_throughput.csv")
    total = pfpga.read_dram_throughput(directory / "dram_total_throughput.csv")
    if not write["time"].equals(total["time"]):
        raise ValueError(f"unaligned DRAM total and write counters in {directory}")
    data = {
        "time_us": write["time"],
        "read_gbps": total["throughput_gbps"] - write["throughput_gbps"],
        "write_gbps": write["throughput_gbps"],
    }

    plot = myplot.StackPlot()
    plot.plot(
        data["time_us"],
        data["read_gbps"],
        data["write_gbps"],
        labels=("Read", "Write"),
        colors=myplot.INITIAL_COLORS[1:3],
        alpha=1,
    )
    plot.ax.set_xlim(0, scenario.max_time_us)
    plot.ax.set_ylim(0, scenario.peak_dram_bandwidth_gbps)
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Throughput (Gbps)")

    return plot, data


RENDERERS = {"buffer": render_buffer, "bandwidth": render_bandwidth}
OUTPUT_STEMS = {
    "buffer": "buffer-occupancy",
    "bandwidth": "dram-throughput",
}


def output_filename(scenario: ScenarioSpec, figure_kind: str, bm: str) -> str:
    return "{}-{}-{}.pdf".format(OUTPUT_STEMS[figure_kind], scenario.name, bm)


def render_drop_comparison_figure(
    scenario: ScenarioSpec,
    drops_by_bm,
    output_dir: Path,
) -> Path:
    """Render and save one scenario's all-BM packet-drop comparison."""
    output_dir = output_dir.expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    plot = None

    try:
        plot = render_drop_comparison(scenario, drops_by_bm)
        if scenario.customize_drop_comparison is not None:
            scenario.customize_drop_comparison(plot, scenario)
        output = output_dir / "packet-drop-comparison-{}.pdf".format(
            scenario.name
        )
        myplot.savefig(plot.fig, output)
        return output
    finally:
        if plot is not None:
            plt.close(plot.fig)


def render_figure(
    scenario: ScenarioSpec,
    figure_kind: str,
    bm: str,
    data_dir: Path,
    output_dir: Path,
    *,
    drops=None,
) -> Path:
    if bm not in scenario.bms:
        raise ValueError("unknown BM {!r} for scenario {!r}".format(bm, scenario.name))

    data_dir = data_dir.expanduser()
    output_dir = output_dir.expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    bm_logdir = data_dir / bm
    plot = None

    try:
        plot, data = RENDERERS[figure_kind](scenario, bm_logdir)
        if drops is not None:
            events = drops.loc[drops["n_dropped"].diff().gt(0), "time"]
            data["drop_events_us"] = events * 1e6
        customize = scenario.customizations.get((figure_kind, bm))
        if customize is not None:
            customize(plot, data, scenario)
        output = output_dir / output_filename(scenario, figure_kind, bm)
        myplot.savefig(plot.fig, output)
        return output
    finally:
        if plot is not None:
            plt.close(plot.fig)
