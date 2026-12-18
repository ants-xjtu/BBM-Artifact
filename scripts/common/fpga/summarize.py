"""Create compact, section-specific paper inputs from an extracted archive.

The converter keeps every occupancy, drop, queue, state-transition, and
throughput sample needed by the FPGA plotters. It omits ILA captures and raw
per-port captures. Run it with the archive extraction root and ``paper/data``
as the two positional arguments. The output is split into the motivation,
evaluation, and FPGA-supplement sections used by the paper data tree.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from scripts.cases import FPGA
from scripts.common.fpga.data import read_dropped, read_usage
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


def _write_buffer_summary(source: Path, target: Path) -> None:
    sram = read_usage(source, "sram")[["clk", "out"]]
    dram = read_usage(source, "dram")[["clk", "out"]]
    _aligned(sram, dram, source)
    result = pd.DataFrame({
        "sample": sram.clk.to_numpy(dtype=np.int64),
        "sram_cells": sram.out.to_numpy(dtype=np.int64),
        "dram_cells": dram.out.to_numpy(dtype=np.int64),
    })
    dropped_path = source / "total_dropped_pkt.csv"
    if source.name != "bbm":
        dropped = read_dropped(source)[["clk", "n_dropped"]]
        _aligned(sram, dropped, dropped_path)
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


def summarize(source: Path, output: Path) -> None:
    """Write graph inputs for the methods and ports listed in Figure 31."""

    source = source.expanduser().resolve()
    fpga = source / "fpga-results"
    analysis = source / "analysis"
    if not fpga.is_dir() or not analysis.is_dir():
        raise ValueError("source must contain fpga-results/ and analysis/")
    for case in FPGA:
        scenario_source = fpga / fpga_capture_name(case)
        motivation_target = output / fpga_path(MOTIVATION, case)
        evaluation_target = output / fpga_path(FPGA_EVALUATION, case) / "bbm"
        supplement_target = output / fpga_path(FPGA_SUPPLEMENT, case)
        port_table = analysis / PORT_TABLES[case]
        ports = pd.read_csv(port_table, sep="\t")
        methods = {path.name: path for path in scenario_source.iterdir() if path.is_dir()}
        if set(ports.method) != set(methods):
            raise ValueError(f"Methods in {port_table} do not match {scenario_source}")
        supplement_target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(port_table, supplement_target / "port-utilization.tsv")
        for name, rows in ports.groupby("method"):
            method = methods[name]
            target = evaluation_target if name == "bbm" else motivation_target / name
            target.mkdir(parents=True, exist_ok=True)
            _write_buffer_summary(method, target)
            for throughput in method.glob("dram_*_throughput.csv"):
                shutil.copyfile(throughput, target / throughput.name)
            _write_state_events(method, target)
            if name == "bbm":
                queue_target = supplement_target / "bbm"
                _write_bbm_queues(method, queue_target, tuple(rows.output_port))
                # Figures 11 and 12 also use the DRAM queue trace.
                queue = queue_target / "dram_voq_len.csv"
                if case in ("scenario-2", "scenario-3") and (method / queue.name).is_file():
                    shutil.copyfile(queue, evaluation_target / queue.name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="extracted archive root")
    parser.add_argument("output", type=Path, help="paper/data output root")
    args = parser.parse_args()
    summarize(args.source, args.output)


if __name__ == "__main__":
    main()
