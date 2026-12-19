"""Render Themis sweep and hit-rate panels for the appendix."""

from __future__ import annotations

import copy
import csv
from pathlib import Path

import matplotlib.pyplot as plt

from scripts.common import plotting as myplot
from scripts.evaluation.ns3 import ai, backbone, themis


HIT_METHODS = (themis.ORIGINAL, backbone.SELECTED_THEMIS)


def _read_backbone(data: Path):
    """Read Themis loss and hit-rate rows from one appendix workload."""
    path = data / "bm-summary.csv"
    legacy = not path.is_file() and (data / "across-load/bm-summary.csv").is_file()
    if legacy:
        path = data / "across-load/bm-summary.csv"
    selected = backbone.read_rows(path, themis.METHODS, hit_methods=HIT_METHODS, legacy_hits=legacy)

    def curve(bm, field):
        return [100 * float(selected[bm, load][field])
                for load in backbone.LOADS]

    if legacy:
        # The paper archive and older runs have separate per-load VOQ tables.
        worst = _worst_port_curves(selected, data / "by-load")
    else:
        worst = {bm: curve(bm, "worst_port_sram_hit_rate") for bm in HIT_METHODS}
    loss = {bm: curve(bm, "drop_rate") for bm in themis.METHODS}
    return loss, curve(themis.ORIGINAL, "sram_hit_rate"), worst


def _worst_port_hit_rates(path: Path, *, sram_over_total=False):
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
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
    rates = {}
    for bm, by_port in by_method.items():
        # The paper counts SRAM and DRAM dequeues separately. Local runs
        # count DRAM dequeues as a subset of the SRAM dequeue counter.
        active = [sram / (sram + dram) if sram_over_total else 1 - dram / sram
                  for sram, dram in by_port.values() if sram > 0]
        if not active:
            raise ValueError(f"{path}: no port has a positive dequeue count for {bm}")
        rates[bm] = min(active)
    return rates


def _worst_port_curves(rows, by_load: Path):
    curves = {bm: [] for bm in HIT_METHODS}
    for load in backbone.LOADS:
        label = rows[themis.ORIGINAL, load]["load_label"]
        if not label or label != rows[backbone.SELECTED_THEMIS, load]["load_label"]:
            raise ValueError(f"{by_load}: inconsistent Themis load labels at {load}%")
        definitions = {rows[bm, load].get("hit_rate_definition", "") for bm in HIT_METHODS}
        if definitions not in ({""}, {"sram_over_total"}):
            raise ValueError(f"{by_load}: inconsistent or unknown hit-rate definition at {load}%")
        rates = _worst_port_hit_rates(
            by_load / label / "voq-hit-rate-summary.csv",
            sram_over_total="sram_over_total" in definitions,
        )
        for bm in HIT_METHODS:
            curves[bm].append(100 * rates[bm])
    return curves


def _hit(series, path: Path) -> None:
    styles = myplot.comparison_line_styles(series, skip_first_color=False)
    chart = myplot.LinePointPlot()
    try:
        for label, values in series.items():
            chart.plot(backbone.LOADS, values, label=label, **styles[label])
        chart.ax.set_xlim(backbone.LOADS[0] - 5, backbone.LOADS[-1] + 5)
        chart.ax.set_xticks(backbone.LOADS)
        chart.ax.set_ylim(0, 105)
        chart.ax.set_yticks(range(0, 101, 20))
        chart.ax.set_xlabel(r"Load (\%)")
        chart.ax.set_ylabel(r"On-Chip Hit Rate (\%)")
        chart.ax.legend()
        myplot.savefig(chart.fig, path, fixed_canvas=True)
    finally:
        plt.close(chart.fig)


def _comparison_styles(pairs, metric):
    pairs = tuple(pairs)
    factory = myplot.comparison_bar_styles if metric == "ai64-max-cct" else myplot.comparison_line_styles
    if themis.BASELINE in pairs:
        order = (themis.ORIGINAL, themis.BASELINE,
                 *(pair for pair in pairs if pair not in (themis.ORIGINAL, themis.BASELINE)))
    else:
        order = pairs
    styles = factory(order, skip_first_color=False)
    if metric != "ai64-max-cct":
        for index, pair in enumerate(order):
            styles[pair].update(copy.deepcopy(myplot.markerstyles[index]))
    else:
        for style in styles.values():
            style.setdefault("hatch", "")
            style.setdefault("fill", True)
    return {pair: styles[pair] for pair in pairs}


def _build_sweep_figure(values, group, x, metric):
    pairs = (themis.ORIGINAL, *themis.GROUPS[group])
    ai_metric = metric == "ai64-max-cct"
    styles = _comparison_styles(pairs, metric)
    if ai_metric:
        plot = myplot.BarPlot()
        for pair in pairs:
            plot.insert_yvals(values[themis.key(pair)],
                              label=themis.legend_label(pair), **styles[pair])
        plot.plot(xlabels=[str(value) for value in x])
    else:
        plot = myplot.LinePointPlot()
        for pair in pairs:
            plot.plot(x, values[themis.key(pair)],
                      label=themis.legend_label(pair), **styles[pair])
        plot.ax.set_xlim(min(x) - 3, max(x) + 3)
        plot.ax.set_xticks(x, [str(value) for value in x])
    plot.ax.set_xlabel("Message Size (MB)" if ai_metric else r"Load (\%)")
    plot.ax.set_ylabel("Normalized CCT" if ai_metric else r"Packet Loss Rate (\%)")
    myplot.comparison_y_ticks(plot.ax, nbins=5)
    all_y = [value for pair in pairs for value in values[themis.key(pair)]]
    lower, upper = min(0, min(all_y)), max(all_y)
    span = upper - lower or 1
    plot.ax.set_ylim(lower - (0.08 * span if lower < 0 else 0), upper + span)
    plot.fig.subplots_adjust(**myplot.fixed_canvas_margins)
    legend = myplot.comparison_legend(plot.ax)
    plot.fig.canvas.draw()
    legend_bottom = legend.get_window_extent(plot.fig.canvas.get_renderer()).y0
    safe_fraction = (legend_bottom - plot.ax.bbox.y0) / plot.ax.bbox.height - 0.03
    if safe_fraction > 0 and upper > plot.ax.get_ylim()[0]:
        bottom = plot.ax.get_ylim()[0]
        plot.ax.set_ylim(bottom, bottom + (upper - bottom) / safe_fraction)
    return plot.fig


def _render_sweep(values, x, metric, output: Path) -> None:
    names = {group: f"themis-selection-{group}-{metric}.pdf" for group in themis.GROUPS}
    with myplot.aligned_exports((tuple(names.values()),)):
        for group, name in names.items():
            figure = _build_sweep_figure(values, group, x, metric)
            try:
                myplot.savefig(figure, output / name, fixed_canvas=True)
            finally:
                plt.close(figure)


def _render_backbone(data: Path, output: Path, workload: str) -> None:
    loss, average, worst = _read_backbone(data)
    slug = {"sndlib": "sndlib", "mawi-trace": "mawi"}[workload]
    _hit({"Average": average, "Worst port": worst[themis.ORIGINAL]},
         output / f"backbone-original-themis-{slug}-sram-hit-rate.pdf")
    _hit({"Original Themis": worst[themis.ORIGINAL],
          "Themis-sbm (8/0.25)": worst[backbone.SELECTED_THEMIS]},
         output / f"backbone-selected-themis-{slug}-sram-hit-rate.pdf")
    _render_sweep(loss, backbone.LOADS, f"{slug}-loss", output)


def _render_ai(data: Path, output: Path) -> None:
    rows = ai.rows(data / "ai-workload-summary.csv", set(themis.METHODS))
    values = ai.normalized(rows, "max_jct_ns", themis.ORIGINAL, themis.METHODS)
    _render_sweep(values, ai.MESSAGE_SIZES, "ai64-max-cct", output)


def render(data: Path, output: Path, workload: str) -> None:
    """Render Figures 26–30 for one Themis-sweep workload directory."""
    data, output = Path(data), Path(output)
    if workload in ("sndlib", "mawi-trace"):
        _render_backbone(data, output, workload)
    elif workload == "leaf-spine-ai":
        _render_ai(data, output)
    else:
        raise ValueError(f"unsupported Themis-sweep workload: {workload}")
