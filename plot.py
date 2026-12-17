#!/usr/bin/env python3
"""Plot complete experiment scenarios from results/ or paper/data/."""

import argparse
import csv
from importlib import import_module
import os
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
BACKBONE = ("sndlib", "mawi-trace")
NS3 = (*BACKBONE, "leaf-spine-ai")
FPGA = ("pathological", "differentiation", "granularity", "reactive")
SCENARIOS = (*NS3, *FPGA, "crosscheck")
GROUPS = {"ns3": NS3, "fpga": FPGA, "all": SCENARIOS}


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
                module = import_module(f"scripts.fpga.{scene}.plot")
                module.render(data / "fpga" / scene, output)
            elif scene == "crosscheck":
                from scripts.crosscheck.plot import render

                render(data / scene, output)
            else:
                from scripts.ns3.leaf_spine_ai.plot import render

                render(data / "ns3" / scene, output)


def publish(scenes, data, output):
    os.environ.setdefault("MPLBACKEND", "Agg")

    # Paper numbers are output names only. A scenario can supply panels for
    # several figures, and one figure can combine several scenarios.
    with (ROOT / "paper/panels.tsv").open(encoding="utf-8", newline="") as stream:
        panels = [row for row in csv.DictReader(stream, delimiter="\t") if row["scenario"] in scenes]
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", nargs="*", metavar="SCENARIO",
                        help="One or more scenario names or groups (default: ns3).")
    parser.add_argument("--list", action="store_true", help="List scenarios and groups.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--quick-start", action="store_true",
                        help="Plot archived data from paper/data/.")
    source.add_argument("--reproduce", dest="quick_start", action="store_false",
                        help="Plot existing experiment results from results/ (default).")
    source.add_argument("--data-dir", type=Path, help="Plot data from a custom root directory.")
    parser.set_defaults(quick_start=False)
    parser.add_argument("--output-dir", type=Path,
                        help="PDF directory (default: figures/paper/ for --quick-start, figures/ otherwise).")
    args = parser.parse_args()
    if args.list:
        print("ns3       ", *NS3)
        print("fpga      ", *FPGA)
        print("crosscheck  requires crosscheck/ns3 and crosscheck/fpga/{bbm,dt}")
        print("all         ns3, fpga and crosscheck")
        return
    scenes = []
    for name in args.scenarios or ["ns3"]:
        if name not in GROUPS and name not in SCENARIOS:
            parser.error(f"unknown scenario {name!r}. Use --list for the available scenarios.")
        scenes.extend(GROUPS.get(name, (name,)))
    if args.quick_start:
        data = ROOT / "paper/data"
        default_output = ROOT / "figures/paper"
    else:
        data = args.data_dir or ROOT / "results"
        default_output = ROOT / "figures"
    data = data.expanduser().resolve()
    output = (args.output_dir or default_output).expanduser().resolve()
    protected = (data, ROOT / "scripts", ROOT / "paper", ROOT / "ns3", ROOT / "results")
    if output == ROOT or any(output.is_relative_to(path) for path in protected):
        parser.error("Choose an output directory outside the source, data and reference folders.")
    try:
        publish(tuple(dict.fromkeys(scenes)), data, output)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"plot.py: {exc}\n")


if __name__ == "__main__":
    main()
