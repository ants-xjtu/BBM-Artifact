#!/usr/bin/env python3
"""Plot ns-3, FPGA motivation, and crosscheck panels from results/ or paper/data/."""

import argparse
import csv
from importlib import import_module
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE, FPGA, NS3_CASES, add_case_argument, selected_cases

ROOT = Path(__file__).resolve().parent
PLOT_CASES = (*NS3_CASES, *FPGA, "crosscheck")


def fpga_directory(data, case):
    """Select one complete directory layout, never mixing individual captures."""
    if case == "crosscheck":
        dedicated = data / "crosscheck" / "fpga"
        if any(dedicated.glob("*/*.csv")):
            return dedicated
        case = "motivation-2"
    native = case.replace("-", "_")
    candidates = (
        data / "fpga" / case,
        data / "fpga" / FPGA[case],  # Legacy scenario directory.
        data / "fpga" / native,
        data / "fpga-results" / native,
    )
    return next((path for path in candidates if any(path.glob("*/*.csv"))), candidates[0])


def available_cases(cases, data):
    # A partial capture must still reach its plotter to report missing files.
    for case in cases:
        if case in FPGA or case == "crosscheck":
            directory = fpga_directory(data, case)
            if case == "crosscheck" and not any((data / "crosscheck/ns3").glob("*.csv")):
                missing = f"no ns-3 summaries under {data / 'crosscheck/ns3'}"
            elif not any(directory.glob("*/*.csv")):
                missing = f"no FPGA inputs under {directory}"
            else:
                missing = None
            if missing:
                if len(cases) == 1:
                    raise FileNotFoundError(f"{case}: {missing}")
                print(f"Skipping {case} because there are {missing}.", file=sys.stderr)
                continue
        yield case


def plot_scenarios(scenes, data, output):
    from scripts.common.plotting import paper_panel_context

    backbone = tuple(scene for scene in scenes if scene in BACKBONE)
    if backbone:
        from scripts.ns3.backbone.plot import render

        print(f"Plotting {', '.join(backbone)} from {data}", flush=True)
        with paper_panel_context():
            render(data / "ns3", output, backbone)

    for scene in scenes:
        if scene in BACKBONE:
            continue
        with paper_panel_context():
            print(f"Plotting {scene} from {data}", flush=True)
            if scene in FPGA:
                dataset = FPGA[scene]
                module = import_module(f"scripts.fpga.{dataset}.plot")
                module.render(fpga_directory(data, scene), output)
            elif scene == "crosscheck":
                from scripts.crosscheck.plot import render

                render(data / scene, output, fpga_dir=fpga_directory(data, scene))
            else:
                from scripts.ns3.leaf_spine_ai.plot import render

                render(data / "ns3" / scene, output)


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
                        help="Read paper/data/ and write PDFs to figures/paper/.")
    source.add_argument("--reproduce", dest="quick_start", action="store_false",
                        help="Read results/ and write PDFs to figures/ (default).")
    parser.set_defaults(quick_start=False)
    args = parser.parse_args()
    cases = selected_cases(parser, args, PLOT_CASES)
    data = (ROOT / ("paper/data" if args.quick_start else "results")).resolve()
    output = (ROOT / ("figures/paper" if args.quick_start else "figures")).resolve()
    protected = (data, ROOT / "scripts", ROOT / "paper", ROOT / "ns3", ROOT / "results")
    if output == ROOT or any(output.is_relative_to(path) for path in protected):
        parser.error(f"Refusing to write PDFs to protected directory {output}")
    try:
        publish(tuple(available_cases(cases, data)), data, output)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"plot.py: {exc}\n")


if __name__ == "__main__":
    main()
