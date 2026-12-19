"""Paths shared by the runners, local results and paper plotters."""

from pathlib import Path

from .cases import BACKBONE

MOTIVATION = Path("motivation")
FPGA_EVALUATION = Path("evaluation/fpga")
NS3_EVALUATION = Path("evaluation/ns3")
ABLATION = Path("evaluation/ablation")
CROSSCHECK = Path("appendix/crosscheck")
THEMIS_SWEEP = Path("appendix/themis-sweep")
FPGA_SUPPLEMENT = Path("appendix/fpga-supplement")
FPGA_SECTIONS = (MOTIVATION, FPGA_EVALUATION, FPGA_SUPPLEMENT)


def fpga_path(section, case):
    return section / case


def fpga_capture_name(case):
    """Directory name in the original FPGA capture archive."""
    return f"motivation_{case.removeprefix('scenario-')}"


def has_capture(directory):
    return (directory / "port-utilization.tsv").is_file() or any(directory.glob("*/*.csv"))


def fpga_directory(data, case, section=MOTIVATION):
    """Use the same section and scenario for archived and live measurements."""
    return data / fpga_path(section, case)


def crosscheck_directory(data):
    local = data / CROSSCHECK
    legacy = data / "crosscheck"
    # Empty tracked placeholders should not hide measurements from an earlier checkout.
    if legacy.is_dir() and not any((local / "ns3").glob("*.csv")) and not has_capture(local / "fpga"):
        return legacy
    return local


def crosscheck_captures(data):
    """Read both methods from the comparison's own directory."""
    dedicated = crosscheck_directory(data) / "fpga"
    if data.name == "results":
        # Only the CSVs being read matter. An unused legacy pointer can remain after an upgrade.
        shared = data.parent / "fpga/results/.runs/scenario-2"
        if any(p.is_symlink() and p.resolve().is_relative_to(shared) for p in dedicated.glob("*/*.csv")):
            raise FileNotFoundError("Move the old Scenario 2 CSV links aside, then run "
                                    "python run.py --case crosscheck --platform fpga.")
    return {method: dedicated / method for method in ("bbm", "dt")}


def ns3_directory(data, workload, section=NS3_EVALUATION):
    """Only older local runs may need a table from another section."""
    selected = data / section / workload
    if data.name != "results":
        return selected
    main = data / NS3_EVALUATION / workload
    if workload in BACKBONE:
        if (selected / "bm-summary.csv").is_file():
            return selected
        if section == ABLATION and (main / "bm-summary.csv").is_file():
            return main
    candidates = (selected, main, data / "ns3" / workload)
    summary = "ai-workload-summary.csv" if workload == "leaf-spine-ai" else "across-load/bm-summary.csv"
    return next((path for path in candidates if (path / summary).is_file()), candidates[0])
