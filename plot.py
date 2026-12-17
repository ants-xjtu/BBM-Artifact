#!/usr/bin/env python3
"""Plot cases from results/ or paper/data/. With --case all, skip FPGA cases without captures."""

import argparse
import csv
from importlib import import_module
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE, NS3_CASES, add_case_argument, selected_cases

ROOT = Path(__file__).resolve().parent
FPGA = {
    "motivation-1": "pathological",
    "motivation-2": "differentiation",
    "motivation-3": "granularity",
    "motivation-4": "reactive",
}
PLOT_CASES = (*NS3_CASES, *FPGA)


def available_cases(cases, data):
    # The archive can contain only ns-3 summaries. A partial capture must still
    # reach its plotter so that missing files are reported.
    for case in cases:
        if case in FPGA:
            directory = data / "fpga" / FPGA[case]
            if not any(directory.glob("*/*.csv")):
                if len(cases) == 1:
                    raise FileNotFoundError(f"No FPGA captures for {case} under {directory}")
                print(f"Skipping {case} because {directory} has no FPGA captures.", file=sys.stderr)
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
                module.render(data / "fpga" / dataset, output)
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
