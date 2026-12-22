"""Read per-port cell counts and backlogged intervals from FPGA captures."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


LINE_RATE_GBPS = 102.4
PORT_COUNT = 8
REQUIRED_CONFIG_KEYS = (
    "name",
    "logdir",
    "active_ports",
    "window_us",
    "ticks_us",
    "methods",
)


def normalize_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize a port-utilization configuration dictionary."""

    if not isinstance(config, Mapping):
        raise TypeError("port-utilization config must be a mapping")

    missing = [key for key in REQUIRED_CONFIG_KEYS if key not in config]
    if missing:
        raise ValueError("port-utilization config is missing: " + ", ".join(missing))

    name = config["name"]
    logdir = config["logdir"]
    if not isinstance(name, str) or not name:
        raise ValueError("config name must be a non-empty string")
    if not isinstance(logdir, (str, Path)) or not str(logdir):
        raise ValueError("config logdir must be a non-empty path")

    try:
        window_us = float(config["window_us"])
    except (TypeError, ValueError) as error:
        raise ValueError("config window_us must be finite and positive") from error
    if not np.isfinite(window_us) or window_us <= 0:
        raise ValueError("config window_us must be finite and positive")

    try:
        active_ports = tuple(config["active_ports"])
    except TypeError as error:
        raise ValueError("config active_ports must contain integer port ids") from error
    if not active_ports:
        raise ValueError("config active_ports must not be empty")
    normalized_ports = []
    for port in active_ports:
        original_port = port
        if isinstance(port, str) and port.startswith("port_"):
            port = port.removeprefix("port_")
        try:
            port_id = int(port)
        except (TypeError, ValueError) as error:
            raise ValueError("active_ports must contain integer port ids") from error
        if str(port_id) != str(port) and not (
            isinstance(original_port, str) and original_port.startswith("port_")
        ):
            raise ValueError("active_ports must contain integer port ids")
        if not 0 <= port_id < PORT_COUNT:
            raise ValueError("active port {} is outside port_0..port_7".format(port_id))
        normalized_ports.append(port_id)
    if len(set(normalized_ports)) != len(normalized_ports):
        raise ValueError("config active_ports must be unique")

    try:
        ticks_us = tuple(float(tick) for tick in config["ticks_us"])
    except (TypeError, ValueError) as error:
        raise ValueError("config ticks_us must contain numeric values") from error
    if not ticks_us or not np.isfinite(ticks_us).all():
        raise ValueError("config ticks_us must contain finite values")
    if any(left >= right for left, right in zip(ticks_us, ticks_us[1:])):
        raise ValueError("config ticks_us must be strictly increasing")
    if ticks_us[0] < 0 or ticks_us[-1] > window_us:
        raise ValueError("config ticks_us must lie within the configured window")

    try:
        methods = tuple(config["methods"])
    except TypeError as error:
        raise ValueError("config methods must contain (key, label) pairs") from error
    if not methods:
        raise ValueError("config methods must not be empty")
    normalized_methods = []
    seen_methods = set()
    for method in methods:
        if not isinstance(method, Sequence) or isinstance(method, str) or len(method) != 2:
            raise ValueError("each method must be a (key, label) pair")
        key, label = method
        if not isinstance(key, str) or not key:
            raise ValueError("method keys must be non-empty strings")
        if not isinstance(label, str) or not label:
            raise ValueError("method labels must be non-empty strings")
        if key in seen_methods:
            raise ValueError("config methods must be unique")
        seen_methods.add(key)
        normalized_methods.append((key, label))

    return {
        "name": name,
        "logdir": str(logdir),
        "active_ports": tuple(normalized_ports),
        "window_us": window_us,
        "ticks_us": ticks_us,
        "methods": tuple(normalized_methods),
        "overlay_window_us": config.get("overlay_window_us"),
        "capture_window": config.get("capture_window", "configured"),
        "utilization_window": config.get("utilization_window", "all"),
    }


def load_port_summary(config, path):
    """Read Figure 31 percentages without requiring the per-cycle port traces."""
    columns = ["backlogged_percent", "burst_window_percent", "burst_window_us"]
    table = pd.read_csv(path, sep="\t", usecols=["method", "output_port", *columns])
    table = table.set_index(["method", "output_port"], verify_integrity=True)
    methods = [key for key, _ in config["methods"]]
    ports = config["active_ports"]
    expected = pd.MultiIndex.from_product([methods, ports])
    if set(table.index) != set(expected):
        raise ValueError(f"{path}: expected one row per configured method and output port")
    values = table[columns].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError(f"{path}: invalid port measurements")
    windows = config["overlay_window_us"]
    for port in ports:
        window = windows[port] if isinstance(windows, Mapping) else windows
        if not table.xs(port, level="output_port").burst_window_us.eq(window).all():
            raise ValueError(f"{path}: unexpected burst duration for port {port}")

    def means(column):
        return {key: {"port_means": table.loc[key, column].to_dict()} for key in methods}

    return {"methods": means("backlogged_percent"),
            "window_average": {"methods": means("burst_window_percent")},
            "source_paths": {"summary": path}}


def _sample_count(window_us):
    samples = float(window_us) * 400
    if (not np.isfinite(samples) or samples <= 0
            or not np.isclose(samples, round(samples), rtol=0, atol=1e-8)):
        raise ValueError("window must be positive and align with the 400-MHz sample clock")
    return round(samples)


def _burst_averages(path, sizes, sent, source_paths, key):
    """Use exported 1-us rates for whole bins and exact cell counts otherwise."""
    whole = {port: size // 400 for port, size in sizes.items() if size % 400 == 0}
    throughput = path.with_name("port_throughput.csv")
    rates = {}
    if whole and throughput.is_file():
        columns = [f"port_{port}" for port in whole]
        frame = pd.read_csv(throughput, usecols=["time", *columns], dtype=float)
        if len(frame) < max(whole.values()) or not np.array_equal(frame.time, np.arange(len(frame))):
            raise ValueError(f"{throughput}: expected contiguous 1-us bins from zero covering the burst")
        values = frame[columns].to_numpy()
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError(f"{throughput}: invalid port throughput")
        rates = {p: float(frame[f"port_{p}"].iloc[:n].mean()) for p, n in whole.items()}
        source_paths[key + "_throughput"] = throughput

    counts, means = {}, {}
    windows = {p: size / 400 for p, size in sizes.items()}
    for port, duration in windows.items():
        if port in rates:
            # Recover the auxiliary cell count from the exporter's 4096-bit transfers.
            counts[port] = round(rates[port] * duration * 1000 / 4096)
        else:
            counts[port] = int(sent[port][:sizes[port]].sum())
            rates[port] = counts[port] * 4096 / (duration * 1000)
        means[port] = rates[port] / LINE_RATE_GBPS * 100
    return {"port_means": means, "cell_counts": counts,
            "active_sample_counts": sizes, "active_window_us": windows}


def load_port_cycle_data(config, data_dir):
    """Read each method once for backlogged and optional burst-window utilization."""
    normalized = normalize_config(config)
    samples = _sample_count(normalized["window_us"])
    windows = normalized["overlay_window_us"]
    sizes, overlays = {}, {}
    if windows is not None:
        for port in normalized["active_ports"]:
            window = windows
            if isinstance(windows, Mapping):
                window = windows.get(port, windows.get(str(port)))
                if window is None:
                    raise ValueError(f"overlay_window_us is missing port_{port}")
            sizes[port] = _sample_count(window)
    methods, source_paths = {}, {}
    reference_samples = None
    for key, label in normalized["methods"]:
        path = Path(data_dir) / normalized["logdir"] / key / "port.csv"
        frame = pd.read_csv(path)
        required = {"Sample in Buffer", "cell_tx", "port_tx"}
        if not required.issubset(frame.columns):
            raise ValueError(f"missing raw cell-counter fields in {path}")
        if normalized["capture_window"] == "all":
            samples = len(frame)
            if reference_samples is None:
                reference_samples = samples
            elif samples != reference_samples:
                raise ValueError("full captures must have equal sample counts for comparison")
        elif normalized["capture_window"] != "configured":
            raise ValueError("capture_window must be all or configured")
        duration_us = samples / 400
        required_samples = max(samples, max(sizes.values(), default=0))
        if len(frame) < required_samples:
            raise ValueError(f"capture does not cover full cycle: {path}")
        frame = frame.iloc[:required_samples]
        index = pd.to_numeric(frame["Sample in Buffer"], errors="raise").to_numpy()
        cells = pd.to_numeric(frame.cell_tx, errors="raise").to_numpy()
        ports = pd.to_numeric(frame.port_tx, errors="raise").to_numpy()
        if not np.isfinite(index).all() or not (np.diff(index) == 1).all():
            raise ValueError(f"nonconsecutive raw samples in {path}")
        if not np.isin(cells, [0, 1]).all() or not np.isin(ports, range(PORT_COUNT)).all():
            raise ValueError(f"invalid raw cell/port values in {path}")
        sent = {port: (cells == 1) & (ports == port) for port in normalized["active_ports"]}
        if sizes:
            overlays[key] = _burst_averages(path, sizes, sent, source_paths, key)
        active_masks = {port: np.ones(samples, dtype=bool)
                        for port in normalized["active_ports"]}
        if normalized["utilization_window"] == "backlogged":
            queue_path = path.with_name("voq_len.csv")
            queues = pd.read_csv(queue_path).iloc[:samples]
            if len(queues) != samples or not np.array_equal(
                pd.to_numeric(queues["Sample in Buffer"], errors="raise"), index[:samples]
            ):
                raise ValueError(f"queue and egress raw samples are not aligned: {queue_path}")
            for port in normalized["active_ports"]:
                q = pd.to_numeric(queues[f"voq_len_{port}"], errors="raise").to_numpy()
                if not np.isfinite(q).all() or (q < 0).any():
                    raise ValueError(f"invalid queue occupancy: {queue_path}")
                active_masks[port] = q > 0
            source_paths[key + "_queue"] = queue_path
        elif normalized["utilization_window"] != "all":
            raise ValueError("utilization_window must be all or backlogged")
        active_samples = {port: int(mask.sum()) for port, mask in active_masks.items()}
        if any(value == 0 for value in active_samples.values()):
            raise ValueError(f"no backlogged samples for a selected port in {path}")
        counts = {port: int((sent[port][:samples] & active_masks[port]).sum())
                  for port in normalized["active_ports"]}
        active_us = {port: count / 400 for port, count in active_samples.items()}
        means = {port: count * 4096 / (active_us[port] * 1000)
                 / LINE_RATE_GBPS * 100 for port, count in counts.items()}
        methods[key] = {"path": path, "label": label, "cell_counts": counts,
                        "port_means": means, "sample_count": samples,
                        "active_sample_counts": active_samples, "active_window_us": active_us,
                        "window_us": duration_us, "first_sample": int(index[0]),
                        "last_sample": int(index[samples - 1])}
        source_paths[key] = path
    result = {"config": normalized, "methods": methods, "source_paths": source_paths}
    if overlays:
        result["window_average"] = {"methods": overlays}
    return result
