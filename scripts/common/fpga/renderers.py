"""Shared base renderer for each figure type."""

from pathlib import Path

import matplotlib.pyplot as plt

import scripts.common.plotting as myplot
import scripts.common.fpga.data as pfpga

from .config import ScenarioSpec


def load_drop_data(bm_logdir):
    """Load cumulative packet-drop data and convert it to plot units."""
    df = pfpga.read_dropped(str(bm_logdir))
    return {
        "time_us": df["time"] * 1e6,
        "dropped_kb": df["dropped_bytes"] / 1024,
    }


def render_drop_comparison(scenario, data_dir):
    """Compare cumulative packet-drop timelines for every BM in one scenario."""
    if not scenario.bms:
        raise ValueError("scenario {!r} has no configured BMs".format(scenario.name))

    data_dir = Path(data_dir).expanduser()
    data_by_bm = {}
    for bm in scenario.bms:
        bm_logdir = data_dir / bm
        try:
            data_by_bm[bm] = load_drop_data(bm_logdir)
        except (OSError, ValueError) as error:
            raise ValueError(
                "cannot compare packet drops for scenario {!r}, BM {!r}: {}".format(
                    scenario.name,
                    bm,
                    error,
                )
            ) from error

    plot = myplot.LinePlot()
    plot.set_colors(myplot.INITIAL_COLORS[1:])
    for bm, data in data_by_bm.items():
        plot.plot(
            data["time_us"], data["dropped_kb"],
            label=scenario.bm_display_names.get(bm, bm),
        )

    plot.ax.set_xlim(0, scenario.max_time_us)
    plot.ax.set_ylim(0, scenario.max_drops_kb)
    plot.ax.set_xlabel(r"Time ($\mu$s)")
    plot.ax.set_ylabel("Dropped Data (KB)")
    return plot, data_by_bm


def render_buffer(scenario, bm_logdir):
    df_drop = pfpga.read_dropped(str(bm_logdir))
    drop_events = df_drop.loc[df_drop["dropped_bytes"].diff().gt(0), "time"]
    df_sram = pfpga.read_sram_usage(str(bm_logdir))
    df_dram = pfpga.read_dram_usage(str(bm_logdir))
    data = {
        "bm_logdir": Path(bm_logdir),
        "sram_time_us": df_sram["time"] * 1e6,
        "sram_usage_mb": df_sram["usage"] / 1024 / 1024,
        "dram_time_us": df_dram["time"] * 1e6,
        "dram_usage_mb": df_dram["usage"] / 1024 / 1024,
        "drop_events_us": drop_events * 1e6,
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
    df_read = pfpga.read_dram_read_throughput(str(bm_logdir))
    df_write = pfpga.read_dram_write_throughput(str(bm_logdir))
    df_total = pfpga.read_dram_total_throughput(str(bm_logdir))
    data = {
        "read_time_us": df_read["time"] * 1e6,
        "read_gbps": (df_total["throughput"] - df_write["throughput"]) / 1e9,
        "write_time_us": df_write["time"] * 1e6,
        "write_gbps": df_write["throughput"] / 1e9,
        'total_time_us': df_total['time'] * 1e6,
        'total_gbps': df_total['throughput'] / 1e9,
    }

    plot = myplot.StackPlot()
    plot.plot(
        data["read_time_us"],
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
    data_dir: Path,
    output_dir: Path,
) -> Path:
    """Render and save one scenario's all-BM packet-drop comparison."""
    data_dir = data_dir.expanduser()
    output_dir = output_dir.expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    plot = None

    try:
        plot, _ = render_drop_comparison(scenario, data_dir)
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
        customize = scenario.customizations.get((figure_kind, bm))
        if customize is not None:
            customize(plot, data, scenario)
        output = output_dir / output_filename(scenario, figure_kind, bm)
        myplot.savefig(plot.fig, output)
        return output
    finally:
        if plot is not None:
            plt.close(plot.fig)
