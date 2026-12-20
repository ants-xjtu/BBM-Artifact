#!/usr/bin/env python3
"""Write quick-start- or reproduce-prefixed PDFs alongside each experiment's reference PDFs."""

import argparse
from collections import Counter
from importlib import import_module
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE, CASES, FPGA, NS3_CASES, add_case_argument, ns3_groups, selected_cases
from scripts.evaluation.ns3 import ai, backbone, themis
from scripts.execution.planner import build_plan
from scripts.fpga.measurements import PORTS, tables_for
from scripts.layout import (
    ABLATION, CROSSCHECK, FPGA_EVALUATION, FPGA_SECTIONS, FPGA_SUPPLEMENT, MOTIVATION,
    NS3_EVALUATION, PORT_SUMMARY, THEMIS_SWEEP, check_table_path,
    crosscheck_captures, crosscheck_directory, fpga_directory, fpga_path, ns3_directory, ns3_tables,
)

ROOT = Path(__file__).resolve().parent
PLOT_CASES = CASES


def plot_inputs(scenes, case):
    """List the plot tables exported by the selected tasks, relative to either data root."""
    paths = set()
    for task in build_plan(case, scenes):
        scene = task.scenario
        if task.platform == "fpga":
            scope = "main" if case == "main" else task.group
            for method in task.methods:
                for directory, tables in tables_for(scene, method, scope).items():
                    # Figure 31 uses a single scenario summary of the per-method traces.
                    paths.update(directory / name for name in tables if name not in PORTS)
                    if "port.csv" in tables:
                        paths.add(directory.parent / PORT_SUMMARY)
        else:
            paths.update(ns3_tables(task.group, scene))
    return sorted(paths)


def check_inputs(data, scenes, case):
    """Check only selected files. Reject redirects through a file or parent directory."""
    for relative in plot_inputs(scenes, case):
        path = data / relative
        check_table_path(path)
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"Missing or empty plot input: {path}")


def plotter(directory):
    """Load the plotter that mirrors a results directory, including hyphenated names."""
    return import_module(".".join(("scripts", *directory.parts, "plot")))


def plot_scenarios(scenes, data, output, *, case="all"):
    from scripts.common.plotting import paper_panel_context

    groups = ns3_groups(case)
    for scene in scenes:
        with paper_panel_context():
            if scene in FPGA:
                sources = {section: fpga_directory(data, scene, section) for section in FPGA_SECTIONS
                           if case != "main" or section != FPGA_SUPPLEMENT}
                print(f"Plotting {scene} from", *dict.fromkeys(sources.values()), flush=True)
                for section, source in sources.items():
                    module = plotter(fpga_path(section, scene))
                    module.render(source, output)
            elif scene == "crosscheck":
                source = crosscheck_directory(data)
                captures = crosscheck_captures(data)
                print(f"Plotting {scene} from {source / 'ns3'} and", *captures.values(), flush=True)
                plotter(CROSSCHECK).render(source, output, captures=captures)
            else:
                if "ns3-main" in groups:
                    source = ns3_directory(data, scene)
                    print(f"Plotting {scene} from {source}", flush=True)
                    plotter(NS3_EVALUATION / scene).render(source, output)
                    if scene in BACKBONE:
                        source = ns3_directory(data, scene, ABLATION)
                        print(f"Plotting ablation from {source}", flush=True)
                        plotter(ABLATION).render(source, output, scene)
                if "themis-sweep" in groups:
                    source = ns3_directory(data, scene, THEMIS_SWEEP)
                    print(f"Plotting Themis sweep from {source}", flush=True)
                    plotter(THEMIS_SWEEP).render(source, output, scene)


def rendered_figures(scene):
    """Pair each renderer's descriptive filenames with the paper's panel IDs."""
    if scene == "scenario-1":
        yield MOTIVATION, {
            "03a": "buffer-occupancy-pathological-dt", "03b": "dram-throughput-pathological-dt",
            "04a": "buffer-occupancy-pathological-dt-2d2s", "04b": "dram-throughput-pathological-dt-2d2s",
        }
        yield FPGA_EVALUATION, {
            "10a": "buffer-occupancy-pathological-bbm", "10b": "dram-throughput-pathological-bbm",
        }
        yield FPGA_SUPPLEMENT, {
            "31a": "pathological-port-utilization",
            "32a": "pathological-bbm-per-queue-sram", "32b": "pathological-bbm-per-queue-dram",
        }
    elif scene == "scenario-2":
        yield MOTIVATION, {
            "05a": "buffer-occupancy-differentiation-dt",
            "05b": "buffer-occupancy-differentiation-small_dram",
            "05c": "buffer-occupancy-differentiation-large_dram",
            "05d": "packet-drop-comparison-differentiation",
        }
        yield FPGA_EVALUATION, {
            "11a": "differentiation-dram-per-queue-occupancy", "11b": "differentiation-bandwidth",
        }
        yield FPGA_SUPPLEMENT, {
            "31b": "differentiation-port-utilization",
            "33a": "differentiation-bbm-queue-1-memory-occupancy",
            "33b": "differentiation-bbm-queue-2-memory-occupancy",
        }
    elif scene == "scenario-3":
        yield MOTIVATION, {
            "06a": "buffer-occupancy-granularity-dt-1d2s", "06b": "buffer-occupancy-granularity-dt-2d1s",
            "06c": "buffer-occupancy-granularity-dt", "06d": "buffer-occupancy-granularity-route-admin",
        }
        yield FPGA_EVALUATION, {
            "12a": "granularity-bbm-occupancy", "12b": "granularity-bbm-flow-write-bandwidth",
        }
        yield FPGA_SUPPLEMENT, {
            "31c": "granularity-port-utilization",
            "34a": "granularity-bbm-per-queue-sram", "34b": "granularity-bbm-per-queue-dram",
        }
    elif scene == "scenario-4":
        yield MOTIVATION, {"07a": "buffer-occupancy-reactive-dt", "07b": "buffer-occupancy-reactive-dt-2d"}
        yield FPGA_EVALUATION, {"13a": "reactive-bbm-occupancy", "13b": "reactive-bbm-bandwidth"}
        yield FPGA_SUPPLEMENT, {"31d": "reactive-port-utilization"}
    elif scene == "crosscheck":
        for figure, method in (("24", "bbm"), ("25", "dt")):
            prefix = f"differentiation-crosscheck-{method}"
            yield CROSSCHECK, {
                figure + "a": f"{prefix}-sram-occupancy", figure + "b": f"{prefix}-dram-occupancy",
                figure + "c": f"{prefix}-dram-read-bandwidth", figure + "d": f"{prefix}-dram-write-bandwidth",
            }
    elif scene in NS3_CASES:
        if scene in BACKBONE:
            slug = backbone.workload_slug(scene)
            # The paper reverses MAWI and SNDlib in the appendix.
            main, appendix, sweep = ("a", "b", 28) if scene == "mawi-trace" else ("b", "a", 27)
            yield NS3_EVALUATION, {"14" + main: f"backbone-{slug}-packet-loss"}
            yield ABLATION, {"17" + main: f"ablation-{slug}-packet-loss"}
            yield THEMIS_SWEEP, {
                "26" + appendix: f"backbone-original-themis-{slug}-sram-hit-rate",
                "30" + appendix: f"backbone-selected-themis-{slug}-sram-hit-rate",
            }
            metric = f"{slug}-loss"
        else:
            prefix = f"leaf-spine-ai-group-{ai.GROUP_SIZE}"
            yield NS3_EVALUATION, {
                "15a": f"{prefix}-normalized-average-cct", "15b": f"{prefix}-normalized-max-cct",
                "16a": f"{prefix}-average-packet-loss", "16b": f"{prefix}-worst-packet-loss",
            }
            sweep, metric = 29, "ai64-max-cct"
        yield THEMIS_SWEEP, {
            f"{sweep}{letter}": f"themis-selection-{group}-{metric}"
            for letter, group in zip("abcd", themis.GROUPS, strict=True)
        }
    else:
        raise ValueError(f"Unknown scenario: {scene}")


def panel_outputs(scenes, output, mode, *, case="all"):
    """Map staged PDFs to their experiment directories without reading documentation."""
    if mode not in ("quick-start", "reproduce"):
        raise ValueError(f"Invalid output mode: {mode}")
    files = {}
    for scene in scenes:
        for section, panels in rendered_figures(scene):
            if case == "main" and section.parts[0] == "appendix":
                continue
            if scene in NS3_CASES:
                group = "themis-sweep" if section == THEMIS_SWEEP else "ns3-main"
                if group not in ns3_groups(case):
                    continue
            directory = section if section in (ABLATION, CROSSCHECK) else section / scene
            for panel, stem in panels.items():
                source = f"{stem}.pdf"
                target = output / directory / f"{mode}-fig{panel}.pdf"
                if source in files or target in files.values():
                    raise ValueError(f"Duplicate panel: {source} -> {target}")
                files[source] = target
    return files


def publish(scenes, data, output, mode, *, case="all"):
    check_inputs(data, scenes, case)
    os.environ.setdefault("MPLBACKEND", "Agg")
    files = panel_outputs(scenes, output, mode, case=case)
    directories = Counter(target.parent for target in files.values())
    for directory in directories:
        # A symlink in the experiment path could redirect writes outside figures/.
        if directory.resolve() != directory:
            raise ValueError(f"Refusing to write PDFs through a symlink: {directory}")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".plots-", dir=output) as tmp:
        stage = Path(tmp)
        plot_scenarios(scenes, data, stage, case=case)
        actual = {pdf.name for pdf in stage.glob("*.pdf") if pdf.stat().st_size}
        if files.keys() != actual:
            raise ValueError(f"Unexpected set of rendered PDFs: {sorted(files.keys() ^ actual)}")
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
        for source, target in files.items():
            (stage / source).replace(target)
    for directory, count in directories.items():
        print(f"Wrote {count} {mode} PDF{'s' if count != 1 else ''} to {directory}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--quick-start", action="store_true",
                        help="Read archived data from paper/data/.")
    source.add_argument("--reproduce", dest="quick_start", action="store_false",
                        help="Read processed experiment data from results/ (default).")
    parser.set_defaults(quick_start=False)
    args = parser.parse_args()
    cases = selected_cases(parser, args)
    mode = "quick-start" if args.quick_start else "reproduce"
    data = ROOT / ("paper/data" if args.quick_start else "results")
    output = (ROOT / "figures").resolve()
    protected = (data.resolve(), ROOT / "scripts", ROOT / "paper", ROOT / "ns3",
                 ROOT / "results", ROOT / "fpga")
    if output == ROOT or any(output.is_relative_to(path) for path in protected):
        parser.error(f"Refusing to write PDFs to protected directory {output}")
    try:
        publish(cases, data, output, mode, case=args.case)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"plot.py: {exc}\n")


if __name__ == "__main__":
    main()
