#!/usr/bin/env python3
"""Write plots to figures/, replacing PDFs with the same names."""

import argparse
import csv
from importlib import import_module
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE, FPGA, NS3_CASES, add_case_argument, selected_cases
from scripts.layout import (
    CROSSCHECK, FPGA_SECTIONS, NS3_EVALUATION, THEMIS_SWEEP,
    crosscheck_captures, crosscheck_directory, fpga_directory, fpga_path, has_capture, ns3_directory,
)

ROOT = Path(__file__).resolve().parent
PLOT_CASES = (*NS3_CASES, *FPGA, "crosscheck")


def available_cases(cases, data):
    # A partial capture must still reach its plotter to report missing files.
    for case in cases:
        missing = None
        if case in FPGA:
            if not any(has_capture(fpga_directory(data, case, section)) for section in FPGA_SECTIONS):
                missing = f"no FPGA inputs under {fpga_directory(data, case)}"
        elif case == "crosscheck":
            ns3 = crosscheck_directory(data) / "ns3"
            if not any(ns3.glob("*.csv")):
                missing = f"no ns-3 summaries under {ns3}"
            elif not any(any(path.glob("*.csv")) for path in crosscheck_captures(data).values()):
                missing = "no FPGA inputs for the case 2 comparison"
        if missing:
            if len(cases) == 1:
                raise FileNotFoundError(f"{case}: {missing}")
            print(f"Skipping {case} because there are {missing}.", file=sys.stderr)
            continue
        yield case


def plotter(directory):
    """Load the plotter that mirrors a results directory, including hyphenated names."""
    return import_module(".".join(("scripts", *directory.parts, "plot")))


def plot_scenarios(scenes, data, output):
    from scripts.common.plotting import paper_panel_context

    # Figure 14 uses a common axis when both backbone workloads are selected.
    workloads = [scene for scene in scenes if scene in BACKBONE]
    if workloads:
        from scripts.evaluation.ns3 import backbone

        losses = {name: backbone.load_loss(ns3_directory(data, name)) for name in workloads}
        upper = backbone.loss_upper(losses.values())

    for scene in scenes:
        print(f"Plotting {scene} from {data}", flush=True)
        with paper_panel_context():
            if scene in FPGA:
                for section in FPGA_SECTIONS:
                    module = plotter(fpga_path(section, scene))
                    module.render(fpga_directory(data, scene, section), output)
            elif scene == "crosscheck":
                plotter(CROSSCHECK).render(crosscheck_directory(data), output,
                                            captures=crosscheck_captures(data))
            else:
                module = plotter(NS3_EVALUATION / scene)
                if scene in BACKBONE:
                    module.render(losses[scene], output, upper)
                else:
                    module.render(ns3_directory(data, scene), output)
                plotter(THEMIS_SWEEP).render(ns3_directory(data, scene, THEMIS_SWEEP), output, scene)


def publish(scenes, data, output):
    os.environ.setdefault("MPLBACKEND", "Agg")

    # Paper numbers are output names only. A scenario can supply panels for
    # several figures, and one figure can combine several scenarios.
    datasets = {FPGA.get(scene, scene) for scene in scenes}
    with (ROOT / "paper/panels.tsv").open(encoding="utf-8", newline="") as stream:
        panels = [row for row in csv.DictReader(stream, delimiter="\t") if row["scenario"] in datasets]
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".plots-", dir=output) as tmp:
        stage = Path(tmp)
        plot_scenarios(scenes, data, stage)
        files = [(stage / Path(row["rendered_pdf"]).name, output / Path(row["pdf"]).name)
                 for row in panels]
        expected = {source for source, _ in files}
        actual = {pdf for pdf in stage.glob("*.pdf") if pdf.stat().st_size}
        if expected != actual:
            raise ValueError(f"PDFs inconsistent with panels.tsv: {sorted(p.name for p in expected ^ actual)}")
        for source, target in files:
            source.replace(target)
    print(f"Wrote {len(files)} PDFs to {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser, PLOT_CASES)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--quick-start", action="store_true",
                        help="Read archived data from paper/data/.")
    source.add_argument("--reproduce", dest="quick_start", action="store_false",
                        help="Read local data from results/ (default).")
    parser.set_defaults(quick_start=False)
    args = parser.parse_args()
    cases = selected_cases(parser, args, PLOT_CASES)
    data = (ROOT / ("paper/data" if args.quick_start else "results")).resolve()
    output = (ROOT / "figures").resolve()
    protected = (data, ROOT / "scripts", ROOT / "paper", ROOT / "ns3", ROOT / "results")
    if output == ROOT or any(output.is_relative_to(path) for path in protected):
        parser.error(f"Refusing to write PDFs to protected directory {output}")
    try:
        publish(tuple(available_cases(cases, data)), data, output)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"plot.py: {exc}\n")


if __name__ == "__main__":
    main()
