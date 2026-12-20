"""Paths shared by the runners, local results and paper plotters."""

from pathlib import Path

from .appendix.crosscheck.config import CROSSCHECK_METHODS
from .cases import BACKBONE

MOTIVATION = Path("motivation")
FPGA_EVALUATION = Path("evaluation/fpga")
NS3_EVALUATION = Path("evaluation/ns3")
ABLATION = Path("evaluation/ablation")
CROSSCHECK = Path("appendix/crosscheck")
THEMIS_SWEEP = Path("appendix/themis-sweep")
FPGA_SUPPLEMENT = Path("appendix/fpga-supplement")
FPGA_SECTIONS = (MOTIVATION, FPGA_EVALUATION, FPGA_SUPPLEMENT)
PORT_SUMMARY = "port-utilization.tsv"


def check_table_path(path):
    """An experiment must own its tables, including duplicated measurements."""
    if path.resolve() != path.absolute():
        raise ValueError(f"Linked experiment path: {path}")
    if path.exists() and (not path.is_file() or path.stat().st_nlink > 1):
        raise ValueError(f"Expected an independent regular file: {path}")


def fpga_path(section, case):
    return section / case


def fpga_capture_name(case):
    """Directory name in the original FPGA capture archive."""
    return f"motivation_{case.removeprefix('scenario-')}"


def fpga_directory(data, case, section=MOTIVATION):
    return data / fpga_path(section, case)


def crosscheck_directory(data):
    return data / CROSSCHECK


def crosscheck_captures(data):
    dedicated = crosscheck_directory(data) / "fpga"
    return {method: dedicated / method for method in CROSSCHECK_METHODS}


def ns3_directory(data, workload, section=NS3_EVALUATION):
    return data / section / workload


def ns3_tables(group, workload):
    """Return the simulator's output paths and any section-specific copy."""
    if group == "crosscheck":
        directory = CROSSCHECK / "ns3"
        return directory / "buffer-occupancy.csv", directory / "memory-throughput.csv"
    section = THEMIS_SWEEP if group == "themis-sweep" else NS3_EVALUATION
    name = "bm-summary.csv" if workload in BACKBONE else "ai-workload-summary.csv"
    table = section / workload / name
    if group == "ns3-main" and workload in BACKBONE:
        return table, ABLATION / workload / name
    return (table,)
