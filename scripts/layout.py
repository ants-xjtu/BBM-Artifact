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


def shared_comparison_link(data):
    """Recognize the old publisher's pointer so it can be replaced after capture."""
    link = data / CROSSCHECK / "fpga/.current"
    if not link.is_symlink():
        return False
    target = link.resolve()
    return target.parent == data.parent / "fpga/results/.runs/scenario-2" and target.name.startswith("run-")


def crosscheck_captures(data):
    """Local runs require independent captures. The paper archive predates that split."""
    dedicated = crosscheck_directory(data) / "fpga"
    if data.name == "results" and shared_comparison_link(data):
        raise FileNotFoundError("Legacy crosscheck links point to Scenario 2. "
                                "Run python run.py --case crosscheck --platform fpga first.")
    if data.name == "results" or has_capture(dedicated):
        return {method: dedicated / method for method in ("bbm", "dt")}
    return {
        "bbm": fpga_directory(data, "scenario-2", FPGA_EVALUATION) / "bbm",
        "dt": fpga_directory(data, "scenario-2") / "dt",
    }


def ns3_directory(data, workload, section=NS3_EVALUATION):
    """Figures 14 and 17 share the current main table, even if older exports remain."""
    main = data / NS3_EVALUATION / workload
    if workload in BACKBONE and section in (NS3_EVALUATION, ABLATION) and (main / "bm-summary.csv").is_file():
        return main
    # The paper archive and earlier runs used separate ablation and across-load tables.
    candidates = (data / section / workload, main, data / "ns3" / workload)
    if section == ABLATION and (candidates[0] / "bm-summary.csv").is_file():
        return candidates[0]
    summary = "ai-workload-summary.csv" if workload == "leaf-spine-ai" else "across-load/bm-summary.csv"
    return next((path for path in candidates if (path / summary).is_file()), candidates[0])
