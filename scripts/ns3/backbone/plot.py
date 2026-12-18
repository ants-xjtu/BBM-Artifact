"""Draw loss and hit-rate comparisons for the selected backbone workloads."""

import csv
import math

import matplotlib.pyplot as plt

from scripts.common import plotting as myplot
from scripts.ns3 import themis


LOADS = tuple(range(20, 100, 10))
SELECTED_THEMIS = themis.key(themis.BASELINE)
HIT_METHODS = (themis.ORIGINAL, SELECTED_THEMIS)
METHODS = {
    "bbm": "BBM",
    "dt": "DT-Hybrid",
    SELECTED_THEMIS: "Themis",
    "occamy": "Occamy-Hybrid",
    "pushout": "LQD-Hybrid",
}


def _read(path, methods):
    """Select one successful run per method and load from the across-load table."""
    selected = {}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        fields = {"load_label", "drop_rate", "hit_rate_status", "sram_hit_rate"}
        missing = {"bm", "load_percent", "status", *fields} - set(header)
        if missing or len(header) != len(set(header)):
            raise ValueError(f"{path}: duplicate columns or missing fields {sorted(missing)}")
        for row in reader:
            bm = row["bm"]
            if bm not in methods:
                continue
            location = f"{path}:{reader.line_num}"
            try:
                load = float(row["load_percent"])
            except (TypeError, ValueError) as error:
                raise ValueError(f"{location}: invalid load_percent") from error
            if load not in LOADS:
                continue
            key = (bm, load)
            if key in selected:
                raise ValueError(f"{location}: duplicate {bm} at {load:g}%")
            if row["status"] != "OK" or None in row or None in row.values():
                raise ValueError(f"{location}: incomplete or failed run {bm} at {load:g}%")
            if "tx_packets" in row and _number(row, "tx_packets", location) <= 0:
                raise ValueError(f"{location}: no transmitted packets")
            if bm in HIT_METHODS and row["hit_rate_status"] != "ok":
                raise ValueError(f"{location}: incomplete hit rates")
            selected[key] = row
    for bm in methods:
        for load in LOADS:
            if (bm, load) not in selected:
                raise ValueError(f"{path}: missing {bm} at {load:g}%")
    return selected


def _worst_port_hit_rates(path, *, sram_over_total=False):
    """Sum Themis dequeue counters across priorities and epochs before taking the minimum."""
    required = {"bm", "port", "sram_unique_dequeue_pkts", "dram_unique_dequeue_pkts"}
    by_method = {bm: {} for bm in HIT_METHODS}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not required <= set(fields):
            missing = sorted(required - set(fields))
            raise ValueError(f"{path}: missing or duplicate required columns: {missing}")
        for row in reader:
            bm = row["bm"]
            if bm not in by_method:
                continue
            try:
                if None in row or None in row.values():
                    raise ValueError("incorrect column count")
                port = int(row["port"])
                sram = int(row["sram_unique_dequeue_pkts"])
                dram = int(row["dram_unique_dequeue_pkts"])
                if port < 0 or not 0 <= dram <= sram:
                    raise ValueError(f"invalid Themis port or dequeue counts for {bm}")
                counters = by_method[bm].setdefault(port, [0, 0])
                counters[0] += sram
                counters[1] += dram
            except (TypeError, ValueError) as error:
                raise ValueError(f"{path}:{reader.line_num}: {error}") from error
    rates = {}
    for bm, by_port in by_method.items():
        # The paper counted SRAM and DRAM dequeues separately. Local ns-3
        # summaries count DRAM dequeues as a subset of all SRAM dequeues.
        active = [sram / (sram + dram) if sram_over_total else 1 - dram / sram
                  for sram, dram in by_port.values() if sram > 0]
        if not active:
            raise ValueError(f"{path}: no port has a positive dequeue count for {bm}")
        rates[bm] = min(active)
    return rates


def _worst_port_curves(rows, by_load):
    """Read one VOQ summary per load for both Themis curves."""
    curves = {bm: [] for bm in HIT_METHODS}
    for load in LOADS:
        label = rows[themis.ORIGINAL, load]["load_label"]
        if not label or label != rows[SELECTED_THEMIS, load]["load_label"]:
            raise ValueError(f"{by_load}: inconsistent Themis load labels at {load}%")
        definitions = {rows[bm, load].get("hit_rate_definition", "") for bm in HIT_METHODS}
        if definitions not in ({""}, {"sram_over_total"}):
            raise ValueError(f"{by_load}: inconsistent or unknown hit-rate definition at {load}%")
        rates = _worst_port_hit_rates(by_load / label / "voq-hit-rate-summary.csv",
                                      sram_over_total="sram_over_total" in definitions)
        for bm in HIT_METHODS:
            curves[bm].append(100 * rates[bm])
    return curves


def _number(row, field, location):
    try:
        value = float(row[field])
    except ValueError as exc:
        raise ValueError(f"{location}: invalid {field} for {row['bm']}") from exc
    if not math.isfinite(value):
        raise ValueError(f"{location}: nonfinite {field} for {row['bm']}")
    return value


def _percent(row, field, location):
    value = _number(row, field, location)
    if not 0 <= value <= 1:
        raise ValueError(f"{location}: invalid {field} for {row['bm']}")
    return 100 * value


def _main(curves, path, upper):
    styles = myplot.comparison_line_styles(METHODS, skip_first_color=False)
    fig, ax = plt.subplots()
    try:
        ax.minorticks_on()
        ax.grid(visible=True, axis="both", which="major", ls=(0, (0.2, 2)), linewidth=2, alpha=0.8)
        ax.set_xlim(LOADS[0] - 5, LOADS[-1] + 5)
        ax.set_xticks(LOADS)
        ax.set_ylim(0, upper)
        myplot.comparison_y_ticks(ax, nbins=5)
        ax.set_ylabel(r"Packet Loss Rate (\%)")
        # Figure 14 uses a gap of 326.8 thousandths of the label font size.
        gap_pt = 0.3268 * ax.xaxis.label.get_fontsize()
        ax.set_xlabel(rf"Load\hspace{{{gap_pt:g}pt}}(\%)")
        for index, (method, label) in enumerate(METHODS.items()):
            ax.plot(LOADS, curves[method], label=label, zorder=100, clip_on=False,
                    **styles[method], **myplot.markerstyles[index])
        ax.legend()
        fig.subplots_adjust(left=0.21, right=0.97, bottom=0.19, top=0.96)
        # Match the paper's six-decimal PDF page dimensions for both panels.
        myplot.savefig(fig, path, facecolor=fig.get_facecolor(), pdf_size_decimals=6)
    finally:
        plt.close(fig)


ABLATION = {
    "bbm": "DT+Parallel+Proactive+Efficiency (BBM)",
    "bbm-bandwidth-agnostic": "DT+Parallel+Proactive",
    "dt-spill": "DT+Parallel",
    "dt": "DT",
}


def _ablation(curves, path):
    styles = myplot.comparison_line_styles(ABLATION, skip_first_color=False)
    plot = myplot.LinePointPlot()
    try:
        for method, label in ABLATION.items():
            plot.plot(LOADS, curves[method], label=label, **styles[method])
        plot.ax.set_xticks(LOADS, [str(value) for value in LOADS])
        plot.ax.legend()
        plot.ax.set_xlabel(r"Load (\%)")
        plot.ax.set_ylabel(r"Packet Loss Rate (\%)")
        peak = max(max(curves[method]) for method in ABLATION)
        plot.ax.set_ylim(0, max(peak * 1.25, 1.0))
        myplot.comparison_y_ticks(plot.ax)
        myplot.compact_line_legend(plot.ax)
        myplot.savefig(plot.fig, path, fixed_canvas=True)
    finally:
        plt.close(plot.fig)


def _hit(series, path):
    styles = myplot.comparison_line_styles(series, skip_first_color=False)
    chart = myplot.LinePointPlot()
    try:
        for label, values in series.items():
            chart.plot(LOADS, values, label=label, **styles[label])
        chart.ax.set_xlim(LOADS[0] - 5, LOADS[-1] + 5)
        chart.ax.set_xticks(LOADS)
        chart.ax.set_ylim(0, 105)
        chart.ax.set_yticks(range(0, 101, 20))
        chart.ax.set_xlabel(r"Load (\%)")
        chart.ax.set_ylabel(r"On-Chip Hit Rate (\%)")
        chart.ax.legend()
        myplot.savefig(chart.fig, path, fixed_canvas=True)
    finally:
        plt.close(chart.fig)


def _load_workload(data):
    across = data / "across-load" / "bm-summary.csv"
    methods = set(METHODS) | set(ABLATION) | set(themis.METHODS)
    rows = _read(across, methods)
    worst = _worst_port_curves(rows, data / "by-load")

    def curve(bm, field):
        return [_percent(rows[bm, load], field, across) for load in LOADS]

    loss = {bm: curve(bm, "drop_rate") for bm in methods}
    return loss, curve(themis.ORIGINAL, "sram_hit_rate"), worst


def render(data, output, workloads):
    """Share the main loss axis across the workloads in this invocation."""
    slugs = {"sndlib": "sndlib", "mawi-trace": "mawi"}
    datasets = {slugs[name]: _load_workload(data / name) for name in workloads}
    peak = max(max(loss[bm]) for loss, _, _ in datasets.values() for bm in METHODS)
    upper = peak * 1.08 if peak > 0 else 1.0
    for slug, (loss, average, worst) in datasets.items():
        _main(loss, output / f"backbone-{slug}-packet-loss.pdf", upper)
        _ablation(loss, output / f"ablation-{slug}-packet-loss.pdf")
        _hit({"Average": average, "Worst port": worst[themis.ORIGINAL]},
             output / f"backbone-original-themis-{slug}-sram-hit-rate.pdf")
        _hit({"Original Themis": worst[themis.ORIGINAL], "Themis-sbm (8/0.25)": worst[SELECTED_THEMIS]},
             output / f"backbone-selected-themis-{slug}-sram-hit-rate.pdf")
        themis.render_sweep(loss, LOADS, f"{slug}-loss", output)
