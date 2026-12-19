#!/usr/bin/env python3
"""Run or reprocess experiments. --case all runs ns-3 first, then all FPGA
scenarios. Live FPGA experiments reprogram the board."""

import argparse
from pathlib import Path
import shlex
import subprocess
import sys

from scripts.cases import FPGA, NS3_CASES, add_case_argument, selected_cases
from scripts.layout import ABLATION, NS3_EVALUATION, THEMIS_SWEEP

ROOT = Path(__file__).resolve().parent
RUN_CASES = (*NS3_CASES, *FPGA)
NS3 = ROOT / "ns3"
TOOLS = NS3 / "examples/hybrid-buffer/tools"
RAW = NS3 / "results"
RESULTS = ROOT / "results"
BACKBONE = RAW / "star-sim-backbone"
SNDLIB = BACKBONE / "sndlib-traffic-matrix"
MAWI = BACKBONE / "mawi-trace"
AI = RAW / "leaf-spine-ai-workload"
TOPOLOGY = "8x16x8-400g"
EXAMPLE = NS3 / "examples/hybrid-buffer"
STAR = EXAMPLE / "star-sim-backbone-tests"
MATRIX = (EXAMPLE / "sndlib/directed-brain-1hour-over-375day"
          / "demandMatrix_1min_20120901-0000_brain.xml")
BACKBONE_CASES = {
    "sndlib": SNDLIB / "brain/20120901-0000-group_weighted-grouped-50G-ports-128-epoch-sum-720-epoch-400us",
    "mawi-trace": MAWI / "50G-400us-400us-timeslice-400us/prefix-ecmp-8way",
}
THEMIS = ["themis", *(f"themis-sbm-o{o}-i{i}" for o in (2, 4, 8, 16)
                      for i in ("0p125", "0p25", "0p5", "1"))]
METHODS = ["bbm", "dt", "occamy", "pushout", *THEMIS]
LOADS = range(20, 100, 10)
SIZES = (32, 64, 128, 256)


def simulation(scene, jobs):
    if scene == "leaf-spine-ai":
        return [f"./run-leaf-spine-ai-workload-{TOPOLOGY}.sh", "--workloads", "alltoallv",
                "--group-mode", "leaf-balanced64", "--message-size-mb", " ".join(map(str, SIZES)),
                "--alltoallv-skew", "0.8", "--bms", " ".join(METHODS),
                "--enable-tracing", "0", "--max-parallel", jobs]

    # Both runners can otherwise repeat the data stage and generate their own plots.
    common = ["--enable-baseline", "--enable-ablation", "--enable-themis-varients",
              "--no-summary-data", "--parallel", jobs, "--port-count", "128",
              "--flow-start-mode", "random", "--flow-start-mean-us", "20",
              "--enable-tracing", "1", "--pkt-size", "996"]
    if scene == "sndlib":
        return ["./run-star-sim-backbone-traffic-matrix.sh", "--run-root", SNDLIB,
                "--kind", "brain", "--epoch-xml", MATRIX, "--aggregate-epochs",
                "--aggregate-epoch-count", "720", "--epoch-sample-count", "1",
                "--epoch-duration-us", "400",
                "--matrix-mode", "group_weighted", "--group-hash-mode", "direct",
                "--port-rate-gbps", "50", "--loads", " ".join(map(str, LOADS)), *common]
    return ["./run-star-sim-backbone-pcap-trace.sh", "--run-root", MAWI,
            "--trace-root", STAR / "traces", "--skip-generate", "1",
            "--destination-key", "prefix-ecmp", "--ecmp-width", "8",
            "--hash-time-slice-us", "400", "--segment-us", "400",
            "--input-bin-us", "400", "--link-gbps", "50", "--num-segments", "128",
            "--start-load-percent", "20", "--end-load-percent", "90",
            "--step-load-percent", "10", *common]


def processing(scene, jobs):
    output = RESULTS / NS3_EVALUATION / scene
    if scene in BACKBONE_CASES:
        flags = (["--segment-us", "400", "--input-bin-us", "400", "--link-gbps", "50",
                  "--port-count", "128", "--test-name", "star-sim-backbone-trace"]
                 if scene == "mawi-trace" else [])
        tool = "process_backbone_summary_data.py"
        args = ["--results-root", BACKBONE_CASES[scene] / "data/runs", "--parallel", jobs, *flags]
    elif scene == "leaf-spine-ai":
        tool = "summarize_leaf_spine_ai_workload.py"
        args = [AI, "--topology-regex", f"^{TOPOLOGY}$", "--workers", jobs,
                "--scenario-regex", "^alltoallv-leaf-balanced64-skew08-msg(32|64|128|256)mb$"]
    else:
        raise ValueError(f"unsupported ns-3 case: {scene}")
    return [sys.executable, TOOLS / tool, *args, "--output-dir", output]


def ablation_summary(scene):
    return [sys.executable, ROOT / "scripts" / ABLATION / "summarize.py",
            RESULTS / NS3_EVALUATION / scene, "--output-dir", RESULTS / ABLATION / scene]


def themis_summary(scene):
    return [sys.executable, ROOT / "scripts" / THEMIS_SWEEP / "summarize.py",
            RESULTS / NS3_EVALUATION / scene, "--output-dir", RESULTS / THEMIS_SWEEP / scene]


def execute(command, dry_run):
    args = list(map(str, command))
    print("+", shlex.join(args), flush=True)
    if not dry_run:
        subprocess.run(args, cwd=NS3, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser, RUN_CASES)
    parser.add_argument("--bitstream", choices=("prebuilt", "build"),
                        help="Use prebuilt FPGA images (default) or build temporary images "
                             "that are discarded after each capture.")
    parser.add_argument("--process-only", action="store_true",
                        help="Process saved ns-3 records and FPGA captures without simulation, "
                             "compilation or board access. Ignores --bitstream.")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without running them.")
    parser.add_argument("-j", "--jobs", type=int, help="Concurrent ns-3 jobs per stage (default: 4).")
    args = parser.parse_args()
    scenes = selected_cases(parser, args, RUN_CASES)
    workloads = tuple(scene for scene in scenes if scene in NS3_CASES)
    scenarios = tuple(scene for scene in scenes if scene in FPGA)
    if args.jobs is not None and not workloads:
        parser.error("--jobs applies only to ns-3")
    if args.bitstream and not scenarios:
        parser.error("--bitstream requires an FPGA scenario or --case all")
    jobs = 4 if args.jobs is None else args.jobs
    if jobs < 1:
        parser.error("--jobs must be positive")
    if workloads and not args.dry_run and not TOOLS.is_dir():
        parser.error("Initialize the simulator with git submodule update --init --recursive -- ns3")
    try:
        for scene in workloads:
            if not args.process_only:
                execute(simulation(scene, jobs), args.dry_run)
            execute(processing(scene, jobs), args.dry_run)
            if scene in BACKBONE_CASES:
                execute(ablation_summary(scene), args.dry_run)
            execute(themis_summary(scene), args.dry_run)
        if scenarios:
            from scripts.fpga.runner import run_fpga

            run_fpga(ROOT, scenarios, args.bitstream or "prebuilt", args.dry_run,
                     process_only=args.process_only)
    except (ImportError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"run.py: {exc}\n")


if __name__ == "__main__":
    main()
