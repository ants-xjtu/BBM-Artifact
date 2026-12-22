#!/usr/bin/env python3
"""Run ns-3 and FPGA in parallel with one serial queue per platform. Live FPGA tasks reprogram the board."""

import argparse
from contextlib import contextmanager, nullcontext
import fcntl
import os
from pathlib import Path
import subprocess
import sys

from scripts.cases import add_case_argument, selected_cases
from scripts.execution.planner import build_plan
from scripts.execution.scheduler import run_plan
from scripts.experiments.fpga import runner

ROOT = Path(__file__).resolve().parent
DEFAULT_JOBS = 24


def arguments():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser)
    parser.add_argument("--method", help="Run one method in a single FPGA scenario.")
    runner.add_image_argument(parser, "Read the bitstream and probes for live FPGA runs from this directory")
    parser.add_argument("--platform", choices=("ns3", "fpga"),
                        help="Run one side of crosscheck. FPGA captures are independent of scenario-2.")
    parser.add_argument("--dry-run", action="store_true", help="Preview the plan without running it.")
    parser.add_argument("-j", "--jobs", type=int,
                        help=f"Concurrency limit passed to each ns-3 script (default: {DEFAULT_JOBS}).")
    args = parser.parse_args()
    scenes = selected_cases(parser, args)
    if args.platform and args.case != "crosscheck":
        parser.error("--platform applies only to crosscheck")
    if args.method is not None and args.method not in runner.VARIANTS.get(args.case, {}):
        parser.error("--method requires a valid method for a single FPGA scenario")
    tasks = build_plan(args.case, scenes, args.method, args.platform)
    platforms = {task.platform for task in tasks}
    if args.jobs is None:
        args.jobs = DEFAULT_JOBS
    elif "ns3" not in platforms:
        parser.error("--jobs applies only to ns-3")
    elif args.jobs < 1:
        parser.error("--jobs must be positive")
    if "ns3" in platforms and not args.dry_run:
        tools = ROOT / "ns3/examples/hybrid-buffer/tools"
        if not tools.is_dir():
            parser.error("Initialize the simulator with git submodule update --init --recursive -- ns3")
    return args, tasks


@contextmanager
def exclusive_run():
    # Native runners share build products, matrix manifests and logs.
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another experiment is running in this checkout") from None
        yield
    finally:
        os.close(fd)


def main():
    args, tasks = arguments()
    try:
        with nullcontext() if args.dry_run else exclusive_run():
            run_plan(ROOT, tasks, args)
    except (ImportError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"run.py: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
