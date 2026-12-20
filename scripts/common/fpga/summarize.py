"""Export archived FPGA captures to the experiment directories used by run.py.

Keep the paper's per-scenario port utilization and sparse queue-state events.
Pass the archive extraction root and the paper/data output root. For a standalone
capture, pass --case and the directory containing that scenario's method folders.
"""

from __future__ import annotations

import argparse
from importlib import import_module
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from scripts.appendix.crosscheck.config import CROSSCHECK_METHODS
from scripts.cases import FPGA
from scripts.common.fpga.data import read_decimal_counter, read_fpga_csv
from scripts.common.fpga.port_utilization_data import load_port_cycle_data
from scripts.fpga.measurements import PORTS, QUEUES, USAGE, signals_for, tables_for
from scripts.layout import FPGA_SUPPLEMENT, PORT_SUMMARY, fpga_capture_name


PORT_TABLES = {
    "scenario-1": "31a-ports.tsv",
    "scenario-2": "31b-ports.tsv",
    "scenario-3": "31c-ports.tsv",
    "scenario-4": "31d-ports.tsv",
}


def _read_counters(source: Path) -> dict[str, pd.DataFrame]:
    # Some decoded captures start at sample one. Prefer the complete raw
    # counter set for baselines so occupancy and drops both include sample zero.
    drops = source.name != "bbm"
    raw_drop = source / "total_dropped_pkt.csv"
    raw = drops and raw_drop.is_file() and all(
        (source / f"{memory}_usage.csv").is_file() for memory in ("sram", "dram")
    )
    fields = {f"{memory}_buffer_usage.csv": (f"{memory}_usage", f"{memory}_cells")
              for memory in ("sram", "dram")}
    if drops:
        fields["tm_dropped_pkts.csv"] = ("total_dropped_pkt", "dropped_packets")
    counters = {}
    summary = source / "buffer-summary.csv"
    for name, (counter, legacy) in fields.items():
        if not raw and (source / name).is_file():
            frame = read_decimal_counter(source / name, counter)
        elif not raw and summary.is_file():
            frame = read_decimal_counter(summary, legacy, sample="sample")
        else:
            frame = read_fpga_csv(source / f"{counter}.csv")
        counters[name] = frame[["clk", "out"]].rename(
            columns={"clk": "Sample in Buffer", "out": counter})
    samples = counters[USAGE[0]]["Sample in Buffer"]
    if not all(table["Sample in Buffer"].equals(samples) for table in counters.values()):
        raise ValueError(f"unaligned counter samples in {source}")
    return counters


def _read_samples(path: Path, signals: tuple[str, ...]) -> pd.DataFrame:
    columns = ["Sample in Buffer", *signals]
    frame = pd.read_csv(path, usecols=columns, dtype="int64")
    if frame.empty or not np.all(np.diff(frame["Sample in Buffer"]) == 1):
        raise ValueError(f"{path} samples are not consecutive")
    return frame[columns]


def _write_state_events(source: Path, target: Path) -> None:
    path = source / "voq_state.csv"
    frame = pd.read_csv(path, low_memory=False)
    states = [column for column in frame if column.startswith("voq_state_")]
    if not states:
        raise ValueError(f"{path} has no VOQ state columns")
    changed = frame[states].ne(frame[states].shift()).any(axis=1)
    frame.loc[changed].to_csv(target / path.name, index=False)


def _capture_ports(source: Path, case: str) -> pd.DataFrame:
    """Compute Figure 31 from decoded port and queue traces for one scenario."""
    config = import_module(f"scripts.appendix.fpga-supplement.{case}.config").PORT_UTILIZATION_CONFIG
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


def _write_scenario(source: Path, output: Path, case: str, ports: pd.DataFrame) -> None:
    methods = {path.name for path in source.iterdir() if path.is_dir() and path.name != ".decoder"}
    if set(ports.method) != methods:
        raise ValueError(f"Figure 31 methods do not match {source}")
    supplement = output / FPGA_SUPPLEMENT / case
    supplement.mkdir(parents=True, exist_ok=True)
    ports.to_csv(supplement / PORT_SUMMARY, sep="\t", index=False)
    for method in sorted(methods):
        capture = source / method
        tables = tables_for(case, method, "fpga")
        # The archived comparison uses the same BBM and DT captures as
        # Scenario 2. Give those plots their own copy in the current layout.
        if case == "scenario-2" and method in CROSSCHECK_METHODS:
            tables.update(tables_for(case, method, "crosscheck"))
        counters = _read_counters(capture)
        for directory, names in tables.items():
            names = tuple(name for name in names if name not in PORTS)
            if not names:
                continue
            target = output / directory
            target.mkdir(parents=True, exist_ok=True)
            # Preserve the additional Scenario 1 baseline measurements,
            # including the cumulative drop counts reported in the paper.
            if case == "scenario-1" and method != "bbm" and USAGE[0] in names:
                names = (*names, "tm_dropped_pkts.csv", "dram_read_throughput.csv")
            for name in names:
                if name in counters:
                    counters[name].to_csv(target / name, index=False)
                elif name == "voq_state.csv":
                    _write_state_events(capture, target)
                elif name in QUEUES:
                    signals = signals_for(case, method, {directory: (name,)})
                    _read_samples(capture / name, signals).to_csv(target / name, index=False)
                else:
                    shutil.copyfile(capture / name, target / name)


def summarize(source: Path, output: Path, *, case: str | None = None) -> None:
    """Use archived port tables for the full ZIP or raw counters for one scenario."""
    source = source.expanduser().resolve()
    if case is not None:
        _write_scenario(source, output, case, _capture_ports(source, case))
        return

    fpga = source / "fpga-results"
    analysis = source / "analysis"
    if not fpga.is_dir() or not analysis.is_dir():
        raise ValueError("source must contain fpga-results/ and analysis/")
    for scenario in FPGA:
        # Preserve the archived percentages exactly when re-exporting the table.
        ports = pd.read_csv(analysis / PORT_TABLES[scenario], sep="\t", dtype=str)
        _write_scenario(fpga / fpga_capture_name(scenario), output, scenario, ports)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="archive root or directory containing the methods")
    parser.add_argument("output", type=Path, help="paper/data output root")
    parser.add_argument("--case", choices=tuple(FPGA), help="Summarize one raw FPGA capture.")
    args = parser.parse_args()
    summarize(args.source, args.output, case=args.case)


if __name__ == "__main__":
    main()
