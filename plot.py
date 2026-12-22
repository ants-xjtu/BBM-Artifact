#!/usr/bin/env python3
"""Write quick-start- or reproduce-prefixed PDFs alongside each experiment's reference PDFs."""

import argparse
from pathlib import Path

from scripts.cases import CASES, add_case_argument, selected_cases
from scripts.plot.pipeline import (
    check_inputs, panel_outputs, plot_inputs, plot_scenarios, plotter, publish, rendered_figures,
)

ROOT = Path(__file__).resolve().parent
PLOT_CASES = CASES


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
