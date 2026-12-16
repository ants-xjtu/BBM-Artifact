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


def _summary(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = set(reader.fieldnames or ())
        required = {
            "topology", "scenario", "bm", "group_size", "message_size_mb",
            "status", "avg_switch_loss_rate", "worst_switch_loss_rate",
            "avg_jct_over_bbm", "max_jct_over_bbm", "max_jct_over_themis",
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
        if None in row or None in row.values() or row["status"] != "OK":
            raise ValueError(f"{path}:{number}: status is not OK")
        try:
            group = int(row["group_size"])
            message_size = int(row["message_size_mb"])
            metrics = [float(row[field]) for field in (
                "avg_switch_loss_rate", "worst_switch_loss_rate",
                "avg_jct_over_bbm", "max_jct_over_bbm", "max_jct_over_themis",
            )]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{number}: invalid numeric summary field") from exc
        if group != GROUP_SIZE or message_size != size or any(
            not math.isfinite(value) or value < 0 for value in metrics
        ):
            raise ValueError(f"{path}:{number}: invalid scenario dimensions or metrics")
        if not metrics[0] <= metrics[1] <= 1:
            raise ValueError(f"{path}:{number}: invalid switch loss rates")
        selected[key] = row
    for size in MESSAGE_SIZES:
        for method in methods:
            if (size, method) not in selected:
                raise ValueError(f"{path}: missing {size} MB/{method}")
    return selected


def _bar(values, ylabel, output):
    styles = myplot.comparison_bar_styles(tuple(key for key, _ in METHODS), skip_first_color=False)
    chart = myplot.BarPlot()
    try:
        for method, label in METHODS:
            chart.insert_yvals(values[method], label=label, **styles[method])
        chart.plot(xlabels=[str(size) for size in MESSAGE_SIZES])
        chart.ax.set_xlabel("Message Size (MB)")
        chart.ax.set_ylabel(ylabel)
        myplot.inside_bar_comparison_legend(chart.ax)
        myplot.savefig(chart.fig, output, fixed_canvas=True)
    finally:
        plt.close(chart.fig)


def render(data: Path, output: Path) -> None:
    methods = tuple(key for key, _ in METHODS)
    rows = _rows(data / "ai-workload-summary.csv", set(methods) | set(themis.METHODS))

    def series(field, bms=methods, scale=1):
        return {bm: [scale * float(rows[size, bm][field]) for size in MESSAGE_SIZES] for bm in bms}

    prefix = f"leaf-spine-ai-group-{GROUP_SIZE}"
    for label, field in (("average", "avg_jct_over_bbm"), ("max", "max_jct_over_bbm")):
        _bar(series(field), "Normalized CCT", output / f"{prefix}-normalized-{label}-cct.pdf")

    fields = {"average": "avg_switch_loss_rate", "worst": "worst_switch_loss_rate"}
    names = [f"{prefix}-{label}-packet-loss.pdf" for label in fields]
    with myplot.aligned_exports((names,)):
        for name, field in zip(names, fields.values()):
            _bar(series(field, scale=100), r"Packet Loss Rate (\%)", output / name)

    themis.render_sweep(series("max_jct_over_themis", themis.METHODS),
                        MESSAGE_SIZES, "ai64-max-cct", output)
