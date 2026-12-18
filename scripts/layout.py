"""Paths shared by the runners, local results and paper plotters."""

from pathlib import Path

from .cases import FPGA

MOTIVATION = Path("motivation")
FPGA_EVALUATION = Path("evaluation/fpga")
NS3_EVALUATION = Path("evaluation/ns3")
CROSSCHECK = Path("appendix/crosscheck")
THEMIS_SWEEP = Path("appendix/themis-sweep")
FPGA_SUPPLEMENT = Path("appendix/fpga-supplement")
FPGA_SECTIONS = (MOTIVATION, FPGA_EVALUATION, FPGA_SUPPLEMENT)


def fpga_path(section, case):
    return section / f"case-{case.removeprefix('motivation-')}"


def has_capture(directory):
    return (directory / "port-utilization.tsv").is_file() or any(directory.glob("*/*.csv"))


def fpga_directory(data, case, section=MOTIVATION):
    """Prefer a section's own captures, then a complete, combined case directory."""
    native = case.replace("-", "_")
    candidates = (
        data / fpga_path(section, case),
        data / fpga_path(MOTIVATION, case),
        data / "fpga" / case,  # Combined captures from older checkouts.
        data / "fpga" / FPGA[case],
        data / "fpga" / native,
        data / "fpga-results" / native,
    )
    return next((path for path in candidates if has_capture(path)), candidates[0])


def crosscheck_directory(data):
    local = data / CROSSCHECK
    legacy = data / "crosscheck"
    # Empty tracked placeholders should not hide measurements from an earlier checkout.
    if legacy.is_dir() and not any((local / "ns3").glob("*.csv")) and not has_capture(local / "fpga"):
        return legacy
    return local


def crosscheck_captures(data):
    """Use a dedicated comparison pair or the two FPGA runs from case 2."""
    dedicated = crosscheck_directory(data) / "fpga"
    if has_capture(dedicated):
        return {method: dedicated / method for method in ("bbm", "dt")}
    return {
        "bbm": fpga_directory(data, "motivation-2", FPGA_EVALUATION) / "bbm",
        "dt": fpga_directory(data, "motivation-2") / "dt",
    }


def ns3_directory(data, workload, section=NS3_EVALUATION):
    """Prefer section-specific tables and support older combined workload summaries."""
    candidates = (data / section / workload, data / NS3_EVALUATION / workload, data / "ns3" / workload)
    summary = "ai-workload-summary.csv" if workload == "leaf-spine-ai" else "across-load/bm-summary.csv"
    return next((path for path in candidates if (path / summary).is_file()), candidates[0])
