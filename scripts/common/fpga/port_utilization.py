"""Render per-port utilization bars for one FPGA scenario.

The cycle reader computes one mean utilization value for every selected output
port and method. This renderer keeps those values separate: each output port
is one x-axis group and every configured algorithm contributes one bar to that
group. The denominator is the method/port's valid (non-empty-queue) window
reported by :func:`load_port_cycle_data`.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

import scripts.common.plotting as myplot
from scripts.common.fpga.port_utilization_data import (
    load_port_cycle_data,
    load_port_summary,
    normalize_config,
)


Y_TICKS = (0, 25, 50, 75, 100)


def _mapping_value(values: Mapping[Any, Any], key: int, field: str) -> Any:
    """Read a port-keyed value while accepting integer or string port keys."""

    if key in values:
        return values[key]
    string_key = str(key)
    if string_key in values:
        return values[string_key]
    raise ValueError("{} is missing port_{}".format(field, key))


def _cycle_values(
    normalized: Mapping[str, Any], data: Mapping[str, Any]
) -> dict[str, np.ndarray]:
    """Validate and collect one mean value per selected port and method."""

    methods = tuple(normalized["methods"])
    loaded_methods = data.get("methods")
    if not isinstance(loaded_methods, Mapping):
        raise ValueError("loaded cycle data must contain a methods mapping")

    values: dict[str, np.ndarray] = {}
    for key, _label in methods:
        if key not in loaded_methods:
            raise ValueError("loaded data lacks configured method {!r}".format(key))
        trace = loaded_methods[key]
        means = trace.get("port_means")
        if not isinstance(means, Mapping):
            raise ValueError("loaded data lacks port_means for {!r}".format(key))
        method_values = np.asarray(
            [
                _mapping_value(means, port, "port_means")
                for port in normalized["active_ports"]
            ],
            dtype=float,
        )
        if method_values.ndim != 1 or not np.isfinite(method_values).all():
            raise ValueError(
                "port means for {!r} must be finite one-dimensional values".format(key)
            )
        # Keep the measured ratio intact.  A valid-window denominator can
        # produce a small value above 100% because the numerator is counted in
        # discrete 512-byte cells.  The renderer expands the upper axis limit
        # when that occurs instead of clipping the source result.
        if (method_values < 0).any():
            raise ValueError("port means for {!r} must be non-negative".format(key))
        values[key] = method_values
    return values


@myplot.paper_panel
def render_port_utilization_plot(
    config: Mapping[str, Any], data: Mapping[str, Any]
):
    """Build a grouped bar chart without saving the figure."""

    normalized = normalize_config(config)
    methods = tuple(normalized["methods"])
    values = _cycle_values(normalized, data)

    # Start algorithm bars with the first paper color (rose).
    styles = myplot.comparison_bar_styles(
        tuple(key for key, _label in methods), skip_first_color=False
    )
    plot = myplot.BarPlot()
    for key, label in methods:
        plot.insert_yvals(values[key], label=label, **styles[key])
    containers = plot.plot(xlabels=[str(port) for port in normalized["active_ports"]])
    legend_handles = list(containers)
    legend_labels = [label for _, label in methods]
    if "window_average" in data:
        overlay = data["window_average"]
        overlay_styles = myplot.window_average_overlay_styles()
        for port_index, port in enumerate(normalized["active_ports"]):
            centers = [bars[port_index].get_x() + bars[port_index].get_width()/2
                       for bars in containers]
            averages = [overlay["methods"][key]["port_means"][port]
                        for key, _ in methods]
            # One neutral-colored segment per port, with no cross-port links.
            plot.ax.plot(centers, averages, **overlay_styles["line"])
            point_style = dict(overlay_styles["point"],
                               color=overlay_styles["line"]["color"])
            plot.ax.plot(centers, averages, **point_style)
        legend_style = dict(overlay_styles["point"], **overlay_styles["line"])
        legend_handles.append(Line2D([], [], **legend_style))
        legend_labels.append("Window avg.")

    plot.ax.set_xlabel("Output Port")
    plot.ax.set_ylabel(r"Port Utilization (\%)")
    maximum = max(float(np.max(values[key])) for key, _label in methods)
    # Keep enough empty data space for the shared legend when a scenario has
    # four or five comparison algorithms.  Tick labels remain in the useful
    # 0--100% range, while measured values slightly above 100% stay visible.
    plot.ax.set_ylim(0, max(100.0, maximum) * 1.8)
    plot.ax.set_yticks(Y_TICKS)
    plot.ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%d"))
    # BarPlot adds a legend while creating its containers. Re-layout it using
    # the shared helper so larger comparisons remain readable without local
    # typography or placement overrides.
    myplot.comparison_legend(plot.ax, handles=legend_handles, labels=legend_labels, fit_inside=True)
    return plot


def _serializable_config(config: Mapping[str, Any]) -> dict[str, Any]:
    normalized = normalize_config(config)
    return {
        "name": normalized["name"],
        "logdir": normalized["logdir"],
        "active_ports": list(normalized["active_ports"]),
        "window_us": normalized["window_us"],
        "ticks_us": list(normalized["ticks_us"]),
        "overlay_window_us": normalized.get("overlay_window_us"),
        "capture_window": normalized.get("capture_window"),
        "utilization_window": normalized.get("utilization_window"),
        "methods": [list(method) for method in normalized["methods"]],
    }


def _source_records(data: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    """Return resolved source paths and hashes for auxiliary provenance."""

    import hashlib

    paths: dict[str, str] = {}
    hashes: dict[str, str] = {}
    for key, source in data.get("source_paths", {}).items():
        path = Path(source).expanduser().resolve()
        paths[str(key)] = str(path)
        hashes[str(key)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return paths, hashes


def _write_auxiliary_outputs(
    plot,
    config: Mapping[str, Any],
    data: Mapping[str, Any],
    output: Path,
    aux_dir: Path,
) -> None:
    """Write a preview, plotted values, and source-data provenance."""

    aux_dir.mkdir(parents=True, exist_ok=True)
    png = aux_dir / (output.stem + ".png")
    myplot.savefig(plot.fig, png, fixed_canvas=True, dpi=150)

    normalized = normalize_config(config)
    rows = []
    for key, label in normalized["methods"]:
        trace = data["methods"][key]
        means = trace["port_means"]
        counts = trace.get("cell_counts", {})
        active_counts = trace.get("active_sample_counts", {})
        active_windows = trace.get("active_window_us", {})
        sample_count = trace.get("sample_count")
        # The archived percentages do not include the full capture duration.
        window_us = trace.get("window_us")
        for port in normalized["active_ports"]:
            rows.append(
                {
                    "method": key,
                    "label": label,
                    "output_port": port,
                    "mean_utilization_percent": _mapping_value(
                        means, port, "port_means"
                    ),
                    "cell_count": counts.get(port),
                    "active_sample_count": active_counts.get(port),
                    "active_window_us": active_windows.get(port),
                    "sample_count": sample_count,
                    "window_us": window_us,
                }
            )
    if "window_average" in data:
        for row in rows:
            trace = data["window_average"]["methods"][row["method"]]
            port = row["output_port"]
            row["window_mean_utilization_percent"] = trace["port_means"][port]
            row["window_cell_count"] = trace.get("cell_counts", {}).get(port)
            row["window_sample_count"] = trace.get("active_sample_counts", {}).get(port)
            windows = normalized["overlay_window_us"]
            row["overlay_window_us"] = windows[port] if isinstance(windows, Mapping) else windows
    pd.DataFrame(rows).to_csv(aux_dir / (output.stem + "-data.csv"), index=False)

    import json

    source_files, source_hashes = _source_records(data)
    provenance = {
        "output": output.name,
        "overlay": {
            "window_us": normalized.get("overlay_window_us"),
            "definition": "All valid egress cells divided by full selected-window line capacity; includes empty-queue time.",
            "connections": "Algorithm points at their bar centers connected only within each port group.",
        },
        "metric": "mean valid-window output-port utilization percentage",
        "aggregation": (
            "For each method and selected output port, valid egress cell count "
            "divided by that port's non-empty-queue duration and line capacity."
        ),
        "valid_window": (
            "Only samples with a non-empty output queue for the corresponding "
            "port are included in each method/port mean."
        ),
        "config": _serializable_config(normalized),
        "source_files": source_files,
        "source_sha256": source_hashes,
        "sample_counts": {
            key: data["methods"][key].get("sample_count")
            for key, _label in normalized["methods"]
        },
        "active_sample_counts": {
            key: {
                str(port): data["methods"][key].get("active_sample_counts", {}).get(port)
                for port in normalized["active_ports"]
            }
            for key, _label in normalized["methods"]
        },
    }
    (aux_dir / (output.stem + "-provenance.json")).write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


@myplot.paper_panel
def render_port_utilization(
    config: Mapping[str, Any],
    data_dir: Path | str,
    output_dir: Path | str,
    aux_dir: Path | str | None = None,
) -> Path:
    """Render one scenario's per-port grouped-bar PDF and return its path."""

    normalized = normalize_config(config)
    output_dir = Path(output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / (normalized["name"] + "-port-utilization.pdf")

    auxiliary = None
    if aux_dir is not None:
        auxiliary = Path(aux_dir).expanduser()
        output_resolved = output_dir.resolve()
        auxiliary_resolved = auxiliary.resolve()
        project_figures = Path(__file__).resolve().parents[3] / "figures"
        forbidden_figures = project_figures.resolve()
        if (
            auxiliary_resolved == output_resolved
            or output_resolved in auxiliary_resolved.parents
            or auxiliary_resolved == forbidden_figures
            or forbidden_figures in auxiliary_resolved.parents
        ):
            raise ValueError("aux_dir must be outside output_dir")

    summary = Path(data_dir) / normalized["logdir"] / "port-utilization.tsv"
    if summary.is_file():
        data = load_port_summary(normalized, summary)
    else:
        data = load_port_cycle_data(normalized, data_dir)
    if "window_average" not in data and normalized.get("overlay_window_us") is not None:
        windows = normalized["overlay_window_us"]
        overlay = {"methods": {key: {"port_means": {}, "cell_counts": {},
                                     "active_sample_counts": {}, "active_window_us": {}}
                               for key, _ in normalized["methods"]}}
        for port in normalized["active_ports"]:
            window = _mapping_value(windows, port, "overlay_window_us") if isinstance(windows, Mapping) else windows
            overlay_config = dict(normalized, active_ports=(port,), window_us=window,
                                  ticks_us=(0, window), capture_window="configured",
                                  utilization_window="all")
            port_data = load_port_cycle_data(overlay_config, data_dir)
            for key, _ in normalized["methods"]:
                for field in overlay["methods"][key]:
                    overlay["methods"][key][field][port] = port_data["methods"][key][field][port]
        data["window_average"] = overlay
    plot = render_port_utilization_plot(normalized, data)
    try:
        myplot.savefig(plot.fig, output, fixed_canvas=True)
        if auxiliary is not None:
            _write_auxiliary_outputs(plot, normalized, data, output, auxiliary)
    finally:
        plt.close(plot.fig)
    return output
