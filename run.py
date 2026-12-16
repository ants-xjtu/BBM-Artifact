#!/usr/bin/env python3
"""Run ns-3 scenarios and invoke the ns-3 tools to write their summaries."""

import argparse
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
NS3 = ROOT / "ns3"
TOOLS = NS3 / "examples/hybrid-buffer/tools"
RAW = NS3 / "results"
RESULTS = ROOT / "results"
BACKBONE = RAW / "star-sim-backbone"
SNDLIB = BACKBONE / "sndlib-traffic-matrix"
MAWI = BACKBONE / "mawi-trace"
AI = RAW / "leaf-spine-ai-workload"
TOPOLOGY = "8x16x8-400g"
MOTIVATION = RAW / "star-sim-motivation/star-sim-motivation-02"
EXAMPLE = NS3 / "examples/hybrid-buffer"
STAR = EXAMPLE / "star-sim-backbone-tests"
MATRIX = (EXAMPLE / "sndlib/directed-brain-1hour-over-375day"
          / "demandMatrix_1min_20120901-0000_brain.xml")
BACKBONE_CASES = {
    "sndlib": SNDLIB / "brain/20120901-0000-group_weighted-grouped-50G-ports-128-epoch-sum-720-epoch-400us",
    "mawi-trace": MAWI / "50G-400us-400us-timeslice-400us/prefix-ecmp-8way",
}
NS3_SCENES = (*BACKBONE_CASES, "leaf-spine-ai")
SCENARIOS = (*NS3_SCENES, "crosscheck")
GROUPS = {"ns3": NS3_SCENES, "all": SCENARIOS}
THEMIS = ["themis", *(f"themis-sbm-o{o}-i{i}" for o in (2, 4, 8, 16)
                      for i in ("0p125", "0p25", "0p5", "1"))]
METHODS = ["bbm", "dt", "occamy", "pushout", *THEMIS]
LOADS = range(20, 100, 10)
SIZES = (32, 64, 128, 256)


def simulation(scene, jobs):
    if scene == "crosscheck":
        return ["./run-motivation.sh", "--programs", MOTIVATION.name, "--bms", "bbm dt",
                "--max-parallel", jobs, "--results-root", MOTIVATION.parent]
    if scene == "leaf-spine-ai":
        return [f"./run-leaf-spine-ai-workload-{TOPOLOGY}.sh", "--workloads", "alltoallv",
                "--group-mode", "leaf-balanced64", "--message-size-mb", " ".join(map(str, SIZES)),
                "--alltoallv-skew", "0.8", "--bms", " ".join(METHODS),
                "--enable-tracing", "0", "--max-parallel", jobs]

    # Both runners can otherwise repeat the data stage and generate their own plots.
    common = ["--enable-baseline", "--enable-ablation", "--enable-themis-varients",
              "--no-summary-data", "--parallel", jobs, "--port-count", "128",
              "--topology-yaml", STAR / "scenarios/topologyBackBoneStar128x50GGem5.yaml",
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
    output = RESULTS / "crosscheck/ns3" if scene == "crosscheck" else RESULTS / "ns3" / scene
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
        tool = "plot_motivation_summary.py"
        args = ["--scenario-dir", MOTIVATION, "--test-prefix", "star-sim-test-05",
                "--bms", "bbm dt", "--bin-us", "5"]
    return [sys.executable, TOOLS / tool, *args, "--paper-summary", "--output-dir", output]


def execute(command, dry_run):
    args = list(map(str, command))
    print("+", shlex.join(args), flush=True)
    if not dry_run:
        subprocess.run(args, cwd=NS3, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", nargs="+", choices=(*SCENARIOS, *GROUPS),
                        help="ns3 runs the three simulation workloads. all also runs crosscheck.")
    parser.add_argument("--process-only", action="store_true",
                        help="Use existing ns3/results runs without launching the simulator.")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without running them.")
    parser.add_argument("-j", "--jobs", type=int, default=4, help="Concurrent jobs per stage (default: 4).")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if not args.dry_run and not TOOLS.is_dir():
        parser.error("Initialize the simulator with git submodule update --init --recursive -- ns3")
    try:
        scenes = (scene for name in args.scenarios for scene in GROUPS.get(name, (name,)))
        for scene in dict.fromkeys(scenes):
            if not args.process_only:
                execute(simulation(scene, args.jobs), args.dry_run)
            execute(processing(scene, args.jobs), args.dry_run)
    except (OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"run.py: {exc}\n")


if __name__ == "__main__":
    main()
