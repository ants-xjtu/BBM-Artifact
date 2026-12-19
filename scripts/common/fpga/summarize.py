"""Create compact, section-specific paper inputs from an extracted archive.

The converter keeps every occupancy, drop, queue, state-transition, and
throughput sample needed by the FPGA plotters. It omits ILA captures and raw
per-port captures. Pass the archive extraction root and ``paper/data``, or
select one scenario with --case and pass the directory containing its raw method folders.
"""

from __future__ import annotations

import argparse
from importlib import import_module
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from scripts.cases import FPGA
from scripts.common.fpga.data import read_dropped, read_fpga_csv, read_usage
from scripts.common.fpga.port_utilization_data import load_port_cycle_data
from scripts.layout import FPGA_EVALUATION, FPGA_SUPPLEMENT, MOTIVATION, fpga_capture_name, fpga_path


PORT_TABLES = {
    "scenario-1": "31a-ports.tsv",
    "scenario-2": "31b-ports.tsv",
    "scenario-3": "31c-ports.tsv",
    "scenario-4": "31d-ports.tsv",
}


def _aligned(left: pd.DataFrame, right: pd.DataFrame, path: Path) -> None:
    if not np.array_equal(left.clk.to_numpy(), right.clk.to_numpy()):
        raise ValueError(f"unaligned counter samples in {path}")


def _write_buffer_summary(source: Path, target: Path, *, case: str | None = None) -> None:
    # Figure 11 uses per-queue occupancy. Preserve aggregate BBM occupancy
    # when converting older archives that also include it.
    if case == "scenario-2" and source.name == "bbm":
        usage_files = ("buffer-summary.csv", "sram_buffer_usage.csv", "dram_buffer_usage.csv",
                       "sram_usage.csv", "dram_usage.csv")
        if not any((source / name).is_file() for name in usage_files):
            return
    # Preserve sample zero when the archive supplies a complete raw counter set.
    raw_drop = source / "total_dropped_pkt.csv"
    raw = (source.name != "bbm" and raw_drop.is_file()
           and all((source / f"{m}_usage.csv").is_file() for m in ("sram", "dram")))

    def usage(memory):
        return read_fpga_csv(source / f"{memory}_usage.csv") if raw else read_usage(source, memory)

    sram = usage("sram")
    dram = usage("dram")
    _aligned(sram, dram, source)
    result = pd.DataFrame({
        "sample": sram.clk.to_numpy(dtype=np.int64),
        "sram_cells": sram.out.to_numpy(dtype=np.int64),
        "dram_cells": dram.out.to_numpy(dtype=np.int64),
    })
    if source.name != "bbm" and (case != "scenario-1" or raw or (source / "tm_dropped_pkts.csv").is_file()):
        if raw:
            dropped = read_fpga_csv(raw_drop).rename(columns={"out": "n_dropped"})
        else:
            dropped = read_dropped(source)
        _aligned(sram, dropped, source)
        result["dropped_packets"] = dropped.n_dropped.to_numpy(dtype=np.int64)
    result.to_csv(target / "buffer-summary.csv", index=False)


def _write_bbm_queues(source: Path, target: Path, ports: tuple[int, ...]) -> None:
    for memory in ("sram", "dram"):
        path = source / f"{memory}_voq_len.csv"
        if not path.is_file():
            continue
        frame = pd.read_csv(path, low_memory=False)
        columns = ["Sample in Buffer", *(f"{memory}_voq_len_{port}" for port in ports)]
        missing = [column for column in columns if column not in frame]
        if missing:
            raise ValueError(f"{path} lacks columns: {', '.join(missing)}")
        samples = pd.to_numeric(frame["Sample in Buffer"], errors="raise").to_numpy()
        if not len(samples) or not np.all(np.diff(samples) == 1):
            raise ValueError(f"{path} samples are not consecutive")
        target.mkdir(parents=True, exist_ok=True)
        frame.loc[:, columns].to_csv(target / path.name, index=False)


def _write_state_events(source: Path, target: Path) -> None:
    path = source / "voq_state.csv"
    if not path.is_file():
        return
    frame = pd.read_csv(path, low_memory=False)
    states = [column for column in frame if column.startswith("voq_state_")]
    if not states:
        raise ValueError(f"{path} has no VOQ state columns")
    changed = frame[states].ne(frame[states].shift()).any(axis=1)
    frame.loc[changed].to_csv(target / path.name, index=False)


def _capture_ports(source: Path, case: str) -> pd.DataFrame:
    """Recompute Figure 31 from the same port and queue traces as the raw plotter."""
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


def _write_scenario(source: Path, output: Path, case: str, ports: pd.DataFrame) -> None:
    motivation_target = output / fpga_path(MOTIVATION, case)
    evaluation_target = output / fpga_path(FPGA_EVALUATION, case) / "bbm"
    supplement_target = output / fpga_path(FPGA_SUPPLEMENT, case)
    methods = {path.name: path for path in source.iterdir() if path.is_dir() and path.name != ".decoder"}
    if set(ports.method) != set(methods):
        raise ValueError(f"Figure 31 methods do not match {source}")
    supplement_target.mkdir(parents=True, exist_ok=True)
    ports.to_csv(supplement_target / "port-utilization.tsv", sep="\t", index=False)
    for name, rows in ports.groupby("method"):
        method = methods[name]
        target = evaluation_target if name == "bbm" else motivation_target / name
        target.mkdir(parents=True, exist_ok=True)
        _write_buffer_summary(method, target, case=case)
        for throughput in method.glob("dram_*_throughput.csv"):
            if name == "bbm" and throughput.name == "dram_total_throughput.csv":
                continue
            shutil.copyfile(throughput, target / throughput.name)
        if name != "bbm":
            _write_state_events(method, target)
        else:
            queue_target = supplement_target / "bbm"
            _write_bbm_queues(method, queue_target, tuple(rows.output_port.astype(int)))
            # Figures 11 and 12 also use the DRAM queue trace.
            queue = queue_target / "dram_voq_len.csv"
            if case in ("scenario-2", "scenario-3") and (method / queue.name).is_file():
                shutil.copyfile(queue, evaluation_target / queue.name)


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
