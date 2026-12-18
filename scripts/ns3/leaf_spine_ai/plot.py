"""Render every leaf-spine AI panel from one processed summary CSV."""

from __future__ import annotations

import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt

from scripts.common import plotting as myplot
from scripts.ns3 import themis


GROUP_SIZE = 64
MESSAGE_SIZES = (32, 64, 128, 256)
TOPOLOGY = "8x16x8-400g"
METHODS = (
    ("bbm", "BBM"),
    ("dt", "DT-Hybrid"),
    (themis.key(themis.BASELINE), "Themis"),
    ("occamy", "Occamy-Hybrid"),
    ("pushout", "LQD-Hybrid"),
)
# The extra Figure 29 runs provide completion records without switch loss data.
CCT_ONLY_METHODS = set(themis.METHODS) - {key for key, _ in METHODS}


def _summary(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = set(reader.fieldnames or ())
        required = {
            "topology", "scenario", "bm", "group_size", "message_size_mb",
            "status", "avg_jct_ns", "max_jct_ns",
            "avg_switch_loss_rate", "worst_switch_loss_rate",
        }
        missing = sorted(required - fields)
        if missing or len(fields) != len(reader.fieldnames or ()):
            raise ValueError(f"{path}: missing or duplicate fields {missing}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path}: summary is empty")
    return rows


def _rows(path: Path, methods) -> dict[tuple[int, str], dict[str, str]]:
    selected = {}
    scenarios = {
        f"alltoallv-leaf-balanced{GROUP_SIZE}-skew08-msg{size}mb": size
        for size in MESSAGE_SIZES
    }
    for number, row in enumerate(_summary(path), 2):
        scenario = row["scenario"]
        method = row["bm"]
        if row["topology"] != TOPOLOGY or scenario not in scenarios or method not in methods:
            continue
        size = scenarios[scenario]
        key = (size, method)
        if key in selected:
            raise ValueError(f"{path}:{number}: duplicate {scenario}/{method}")
        cct_only = row["status"] == "CCT_ONLY" and method in CCT_ONLY_METHODS
        if None in row or None in row.values() or (row["status"] != "OK" and not cct_only):
            raise ValueError(f"{path}:{number}: status is not OK")
        try:
            group = int(row["group_size"])
            message_size = int(row["message_size_mb"])
            avg_jct = float(row["avg_jct_ns"])
            max_jct = float(row["max_jct_ns"])
            if not cct_only:
                avg_loss = float(row["avg_switch_loss_rate"])
                worst_loss = float(row["worst_switch_loss_rate"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{number}: invalid numeric summary field") from exc
        if group != GROUP_SIZE or message_size != size:
            raise ValueError(f"{path}:{number}: invalid scenario dimensions")
        if not 0 < avg_jct <= max_jct < math.inf:
            raise ValueError(f"{path}:{number}: invalid completion times")
        if not cct_only and not 0 <= avg_loss <= worst_loss <= 1:
            raise ValueError(f"{path}:{number}: invalid switch loss rates")
        selected[key] = row
    for size in MESSAGE_SIZES:
        for method in methods:
            if (size, method) not in selected:
                raise ValueError(f"{path}: missing {size} MB/{method}")
    return selected


def _normalized(rows, metric, baseline, methods):
    """Normalize a completion-time metric against a matching baseline row."""
    return {
        bm: [float(rows[size, bm][metric]) / float(rows[size, baseline][metric])
             for size in MESSAGE_SIZES]
        for bm in methods
    }


def _bar(values, ylabel, output):
    styles = myplot.comparison_bar_styles(tuple(key for key, _ in METHODS), skip_first_color=False)
    chart = myplot.BarPlot()
    try:
        for method, label in METHODS:
            chart.insert_yvals(values[method], label=label, **styles[method])
        chart.plot(xlabels=[str(size) for size in MESSAGE_SIZES])
        chart.ax.set_xlabel("Message Size (MB)")
        chart.ax.set_ylabel(ylabel)
        myplot.comparison_y_ticks(chart.ax)
        myplot.inside_bar_comparison_legend(chart.ax)
        myplot.savefig(chart.fig, output, fixed_canvas=True)
    finally:
        plt.close(chart.fig)


def render(data: Path, output: Path) -> None:
    methods = tuple(key for key, _ in METHODS)
    rows = _rows(data / "ai-workload-summary.csv", set(methods) | set(themis.METHODS))

    prefix = f"leaf-spine-ai-group-{GROUP_SIZE}"
    for label, field in (("average", "avg_jct_ns"), ("max", "max_jct_ns")):
        _bar(_normalized(rows, field, "bbm", methods),
             "Normalized CCT", output / f"{prefix}-normalized-{label}-cct.pdf")

    fields = {"average": "avg_switch_loss_rate", "worst": "worst_switch_loss_rate"}
    names = [f"{prefix}-{label}-packet-loss.pdf" for label in fields]
    with myplot.aligned_exports((names,)):
        for name, field in zip(names, fields.values()):
            loss = {bm: [100 * float(rows[size, bm][field]) for size in MESSAGE_SIZES]
                    for bm in methods}
            _bar(loss, r"Packet Loss Rate (\%)", output / name)

    themis.render_sweep(_normalized(rows, "max_jct_ns", themis.ORIGINAL, themis.METHODS),
                        MESSAGE_SIZES, "ai64-max-cct", output)
