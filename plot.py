#!/usr/bin/env python3
"""Write quick-start- or reproduce-prefixed PDFs alongside each experiment's reference PDFs."""

import argparse
from collections import Counter
import csv
from importlib import import_module
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE, FPGA, NS3_CASES, add_case_argument, selected_cases
from scripts.layout import (
    ABLATION, CROSSCHECK, FPGA_SECTIONS, NS3_EVALUATION, THEMIS_SWEEP,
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
                missing = "no FPGA inputs for the scenario 2 comparison"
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
        with paper_panel_context():
            if scene in FPGA:
                sources = {section: fpga_directory(data, scene, section) for section in FPGA_SECTIONS}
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
                print(f"Plotting {scene} from {data}", flush=True)
                module = plotter(NS3_EVALUATION / scene)
                if scene in BACKBONE:
                    module.render(losses[scene], output, upper)
                    plotter(ABLATION).render(ns3_directory(data, scene, ABLATION), output, scene)
                else:
                    module.render(ns3_directory(data, scene), output)
                plotter(THEMIS_SWEEP).render(ns3_directory(data, scene, THEMIS_SWEEP), output, scene)


def panel_outputs(scenes, output, mode):
    """Map staged panels to the experiment directories listed in the paper index."""
    if mode not in ("quick-start", "reproduce"):
        raise ValueError(f"Invalid output mode: {mode}")
    files = {}
    with (ROOT / "paper/panels.tsv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row["scenario"] not in scenes:
                continue
            reference = Path(row["pdf"]).relative_to("figures")
            filename = f"fig{int(row['figure']):02d}{row['panel']}.pdf"
            if (len(reference.parts) < 3 or ".." in reference.parts
                    or reference.parts[0] not in ("motivation", "evaluation", "appendix")
                    or reference.name != f"reference-{filename}"):
                raise ValueError(f"Invalid reference path in panels.tsv: {row['pdf']}")
            source = Path(row["rendered_pdf"]).name
            target = output / reference.parent / f"{mode}-{filename}"
            if source in files or target in files.values():
                raise ValueError(f"Duplicate panel in panels.tsv: {source} -> {target}")
            files[source] = target
    return files


def publish(scenes, data, output, mode):
    os.environ.setdefault("MPLBACKEND", "Agg")
    files = panel_outputs(scenes, output, mode)
    directories = Counter(target.parent for target in files.values())
    for directory in directories:
        # A symlink in the experiment path could redirect writes outside figures/.
        if directory.resolve() != directory:
            raise ValueError(f"Refusing to write PDFs through a symlink: {directory}")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".plots-", dir=output) as tmp:
        stage = Path(tmp)
        plot_scenarios(scenes, data, stage)
        actual = {pdf.name for pdf in stage.glob("*.pdf") if pdf.stat().st_size}
        if files.keys() != actual:
            raise ValueError(f"PDFs inconsistent with panels.tsv: {sorted(files.keys() ^ actual)}")
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
        for source, target in files.items():
            (stage / source).replace(target)
    for directory, count in directories.items():
        print(f"Wrote {count} {mode} PDF{'s' if count != 1 else ''} to {directory}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser, PLOT_CASES)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--quick-start", action="store_true",
                        help="Read archived data from paper/data/.")
    source.add_argument("--reproduce", dest="quick_start", action="store_false",
                        help="Read local data from fpga/results/ and results/ (default).")
    parser.set_defaults(quick_start=False)
    args = parser.parse_args()
    cases = selected_cases(parser, args, PLOT_CASES)
    mode = "quick-start" if args.quick_start else "reproduce"
    data = ROOT / ("paper/data" if args.quick_start else "results")
    output = (ROOT / "figures").resolve()
    protected = (data.resolve(), ROOT / "scripts", ROOT / "paper", ROOT / "ns3",
                 ROOT / "results", ROOT / "fpga")
    if output == ROOT or any(output.is_relative_to(path) for path in protected):
        parser.error(f"Refusing to write PDFs to protected directory {output}")
    try:
        publish(tuple(available_cases(cases, data)), data, output, mode)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"plot.py: {exc}\n")


if __name__ == "__main__":
    main()
