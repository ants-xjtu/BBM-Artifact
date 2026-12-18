"""Readers and renderers shared by the SNDlib and MAWI evaluation plots."""

from __future__ import annotations

import csv
import math
from collections.abc import Iterable
from pathlib import Path

import matplotlib.pyplot as plt

from scripts.common import plotting as myplot
from scripts.evaluation.ns3 import themis


LOADS = tuple(range(20, 100, 10))
SELECTED_THEMIS = themis.key(themis.BASELINE)
METHODS = {
    "bbm": "BBM",
    "dt": "DT-Hybrid",
    SELECTED_THEMIS: "Themis",
    "occamy": "Occamy-Hybrid",
    "pushout": "LQD-Hybrid",
}
ABLATION = {
    "bbm": "DT+Parallel+Proactive+Efficiency (BBM)",
    "bbm-bandwidth-agnostic": "DT+Parallel+Proactive",
    "dt-spill": "DT+Parallel",
    "dt": "DT",
}
LOSS_METHODS = frozenset(METHODS) | frozenset(ABLATION)


def _number(row: dict[str, str], field: str, location: str) -> float:
    try:
        value = float(row[field])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"{location}: invalid {field} for {row.get('bm', '?')}") from exc
    if not math.isfinite(value):
        raise ValueError(f"{location}: nonfinite {field} for {row.get('bm', '?')}")
    return value


def read_rows(path: Path, methods, *, hit_methods=()):
    """Validate loss records and any hit rates required by the appendix."""
    methods = frozenset(methods)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        required = {"bm", "load_percent", "status", "drop_rate"}
        if hit_methods:
            required |= {"load_label", "hit_rate_status", "sram_hit_rate"}
        missing = sorted(required - set(header))
        if missing or len(header) != len(set(header)):
            raise ValueError(f"{path}: duplicate columns or missing fields {missing}")
        selected = {}
        for row in reader:
            bm = row["bm"]
            if bm not in methods:
                continue
            location = f"{path}:{reader.line_num}"
            try:
                load = float(row["load_percent"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{location}: invalid load_percent") from exc
            if load not in LOADS:
                continue
            key = (bm, load)
            if key in selected:
                raise ValueError(f"{location}: duplicate {bm} at {load:g}%")
            if row["status"] != "OK" or None in row or None in row.values():
                raise ValueError(f"{location}: incomplete or failed run {bm} at {load:g}%")
            if "tx_packets" in row and _number(row, "tx_packets", location) <= 0:
                raise ValueError(f"{location}: no transmitted packets")
            value = _number(row, "drop_rate", location)
            if not 0 <= value <= 1:
                raise ValueError(f"{location}: invalid drop_rate for {bm}")
            if bm in hit_methods:
                if row["hit_rate_status"] != "ok":
                    raise ValueError(f"{location}: incomplete hit rates")
                hit_rate = _number(row, "sram_hit_rate", location)
                if not 0 <= hit_rate <= 1:
                    raise ValueError(f"{location}: invalid sram_hit_rate for {bm}")
            selected[key] = row
    for bm in methods:
        for load in LOADS:
            if (bm, load) not in selected:
                raise ValueError(f"{path}: missing {bm} at {load:g}%")
    return selected


def load_loss(data: Path) -> dict[str, list[float]]:
    """Load packet-loss curves from one backbone workload directory."""
    path = Path(data) / "across-load" / "bm-summary.csv"
    rows = read_rows(path, LOSS_METHODS)
    return {
        bm: [100 * float(rows[bm, load]["drop_rate"]) for load in LOADS]
        for bm in LOSS_METHODS
    }


def loss_upper(losses: Iterable[dict[str, list[float]]]) -> float:
    """Return a common Figure 14 y-axis upper bound for loaded curves."""
    peak = max(max(curve[bm]) for curve in losses for bm in METHODS)
    return peak * 1.08 if peak > 0 else 1.0


def _main(loss: dict[str, list[float]], path: Path, upper: float) -> None:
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
            ax.plot(LOADS, loss[method], label=label, zorder=100, clip_on=False,
                    **styles[method], **myplot.markerstyles[index])
        ax.legend()
        fig.subplots_adjust(left=0.21, right=0.97, bottom=0.19, top=0.96)
        myplot.savefig(fig, path, facecolor=fig.get_facecolor(), pdf_size_decimals=6)
    finally:
        plt.close(fig)


def _ablation(loss: dict[str, list[float]], path: Path) -> None:
    styles = myplot.comparison_line_styles(ABLATION, skip_first_color=False)
    plot = myplot.LinePointPlot()
    try:
        for method, label in ABLATION.items():
            plot.plot(LOADS, loss[method], label=label, **styles[method])
        plot.ax.set_xticks(LOADS, [str(value) for value in LOADS])
        plot.ax.legend()
        plot.ax.set_xlabel(r"Load (\%)")
        plot.ax.set_ylabel(r"Packet Loss Rate (\%)")
        peak = max(max(loss[method]) for method in ABLATION)
        plot.ax.set_ylim(0, max(peak * 1.25, 1.0))
        myplot.comparison_y_ticks(plot.ax)
        myplot.compact_line_legend(plot.ax)
        myplot.savefig(plot.fig, path, fixed_canvas=True)
    finally:
        plt.close(plot.fig)


def render(loss: dict[str, list[float]], output: Path, workload: str, upper: float) -> None:
    """Render Figures 14 and 17 for one loaded workload."""
    slug = {"sndlib": "sndlib", "mawi-trace": "mawi"}.get(workload)
    if slug is None:
        raise ValueError(f"unsupported backbone workload: {workload}")
    output = Path(output)
    _main(loss, output / f"backbone-{slug}-packet-loss.pdf", upper)
    _ablation(loss, output / f"ablation-{slug}-packet-loss.pdf")
