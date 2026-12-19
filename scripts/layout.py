"""Paths shared by the runners, local results and paper plotters."""

from pathlib import Path

from .cases import BACKBONE, FPGA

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
    """Use live FPGA results first and keep the paper archive self-contained."""
    native = fpga_capture_name(case)
    # Git leaves untracked measurements in the old directories after an update.
    legacy = f"case-{case.removeprefix('scenario-')}"
    candidates = (
        data / fpga_path(section, case),
        data / section / legacy,
        data / fpga_path(MOTIVATION, case),
        data / MOTIVATION / legacy,
        data / "fpga" / native.replace("_", "-"),
        data / "fpga" / FPGA[case],
        data / "fpga" / native,
        data / "fpga-results" / native,
    )
    if data.name == "results":
        candidates = (data.parent / "fpga/results" / case, *candidates)
    return next((path for path in candidates if has_capture(path)), candidates[0])


def crosscheck_directory(data):
    local = data / CROSSCHECK
    legacy = data / "crosscheck"
    # Empty tracked placeholders should not hide measurements from an earlier checkout.
    if legacy.is_dir() and not any((local / "ns3").glob("*.csv")) and not has_capture(local / "fpga"):
        return legacy
    return local


def crosscheck_captures(data):
    """Local runs require independent captures. The paper archive predates that split."""
    dedicated = crosscheck_directory(data) / "fpga"
    if data.name == "results":
        # Only the CSVs being read matter. An unused legacy pointer can remain after an upgrade.
        shared = data.parent / "fpga/results/.runs/scenario-2"
        if any(p.is_symlink() and p.resolve().is_relative_to(shared) for p in dedicated.glob("*/*.csv")):
            raise FileNotFoundError("Move the old Scenario 2 CSV links aside, then run "
                                    "python run.py --case crosscheck --platform fpga.")
    if data.name == "results" or has_capture(dedicated):
        return {method: dedicated / method for method in ("bbm", "dt")}
    return {
        "bbm": fpga_directory(data, "scenario-2", FPGA_EVALUATION) / "bbm",
        "dt": fpga_directory(data, "scenario-2") / "dt",
    }


def ns3_directory(data, workload, section=NS3_EVALUATION):
    """Prefer the requested section, with main-table fallbacks for older runs."""
    selected = data / section / workload
    main = data / NS3_EVALUATION / workload
    if workload in BACKBONE:
        if (selected / "bm-summary.csv").is_file():
            return selected
        if section == ABLATION and (main / "bm-summary.csv").is_file():
            return main
    candidates = (selected, main, data / "ns3" / workload)
    summary = "ai-workload-summary.csv" if workload == "leaf-spine-ai" else "across-load/bm-summary.csv"
    return next((path for path in candidates if (path / summary).is_file()), candidates[0])
