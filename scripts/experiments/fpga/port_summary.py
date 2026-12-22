"""Build Figure 31 port-utilization summaries from current FPGA tables."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from scripts.plot.common.fpga.port_utilization_data import load_port_cycle_data
from .measurements import port_config


def _capture_ports(source: Path, case: str) -> pd.DataFrame:
    """Compute Figure 31 from decoded port and queue traces for one scenario."""
    config = port_config(case)
    data = load_port_cycle_data(config, source)
    backlogged = data["methods"]
    burst = data["window_average"]["methods"]
    windows = config["overlay_window_us"]
    rows = []
    for port in config["active_ports"]:
        window = windows[port] if isinstance(windows, dict) else windows
        for method, _ in config["methods"]:
            rows.append((method, port, backlogged[method]["port_means"][port],
                         burst[method]["port_means"][port], window))
    return pd.DataFrame(rows, columns=["method", "output_port", "backlogged_percent",
                                       "burst_window_percent", "burst_window_us"])


def write_port_summary(target: Path, case: str) -> None:
    """Publish a complete Figure 31 table alongside the method directories."""
    ports = _capture_ports(target.parent, case)
    with TemporaryDirectory(dir=target.parent, prefix=".ports-") as tmp:
        staged = Path(tmp) / target.name
        ports.to_csv(staged, sep="\t", index=False)
        staged.replace(target)
