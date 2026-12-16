#!/usr/bin/env python3
"""Run the paper's ns-3 scenarios and publish plot-ready summaries."""

import argparse
import csv
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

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
BACKBONE_METHODS = [*METHODS, "dt-spill", "dt-bandwidth-aware", "dt-proactive",
                    "bbm-reactive", "bbm-pushout", "bbm-bandwidth-agnostic"]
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


def processing(scene, jobs, output):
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
    return [sys.executable, TOOLS / tool, *args, "--output-dir", output]


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or any(row.get("status") != "OK" or None in row or None in row.values() for row in rows):
        raise ValueError(f"{path}: empty summary or unsuccessful runs")
    return rows


def check_cases(cases, expected):
    # A tool can exit successfully even when a whole load or policy is absent.
    missing = expected.difference(cases)
    if missing:
        raise ValueError(f"Missing {len(missing)} experiment cases, including {min(missing)}")
    if len(set(cases)) != len(cases):
        raise ValueError("Duplicate experiment cases in summary")


def write_table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def publish_backbone(source, stage):
    from voq_hit_rate_summary import read_port_hit_summary

    rows = read_table(source / "across-load/bm-summary.csv")
    check_cases([(float(r["load_percent"]), r["bm"]) for r in rows],
                {(load, bm) for load in LOADS for bm in BACKBONE_METHODS})
    for row in rows:
        row["worst_port_hit_rate"] = ""
        if row["bm"] not in ("themis", "themis-sbm-o8-i0p25"):
            continue
        label = row["load_label"]
        if not label or Path(label).name != label or label in {".", ".."}:
            raise ValueError(f"Invalid load label {label!r}")
        path = source / "by-load" / label / "voq-hit-rate-summary.csv"
        if row["hit_rate_status"] != "ok":
            raise ValueError(f"{path}: incomplete hit rates for {row['bm']}")
        ports = read_port_hit_summary(path, row["bm"])
        for field in ("sram_unique_dequeue_pkts", "dram_unique_dequeue_pkts", "observed_voq_count"):
            if int(row[field]) != getattr(ports, field):
                raise ValueError(f"{path}: inconsistent {field} for {row['bm']}")
        row["worst_port_hit_rate"] = ports.worst_port_hit_rate
    write_table(stage / "bm-summary.csv", rows)


def publish_ai(source, stage):
    from summarize_leaf_spine_ai_workload import WORKLOAD_SUMMARY, normalize_cct

    rows = read_table(source / WORKLOAD_SUMMARY)
    cases = [(int(r["group_size"]), int(r["message_size_mb"]), r["bm"]) for r in rows]
    check_cases(cases, {(64, size, bm) for size in SIZES for bm in METHODS})
    for field, baseline, column in (("avg_jct_ns", "bbm", "avg_jct_over_bbm"),
                                    ("max_jct_ns", "bbm", "max_jct_over_bbm"),
                                    ("max_jct_ns", "themis", "max_jct_over_themis")):
        values = normalize_cct(((*key, float(r[field])) for key, r in zip(cases, rows)), baseline)
        for key, row in zip(cases, rows):
            row[column] = values[key]
    write_table(stage / WORKLOAD_SUMMARY, rows)


def publish_crosscheck(source, stage):
    for name, metrics in (("buffer-occupancy.csv", ("sram_allocated_bytes", "dram_allocated_bytes")),
                          ("memory-throughput.csv", ("dram_read_gbps", "dram_write_gbps"))):
        with (source / name).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for bm in ("bbm", "dt"):
            for metric in metrics:
                field = f"{bm}_{metric}"
                if not any(row.get(field) for row in rows):
                    raise ValueError(f"{name}: no samples for {field}")
        write_table(stage / name, rows)


def execute(command, dry_run):
    args = list(map(str, command))
    print("+", shlex.join(args), flush=True)
    if not dry_run:
        subprocess.run(args, cwd=NS3, check=True)


def run(scene, args):
    dest = RESULTS / "crosscheck/ns3" if scene == "crosscheck" else RESULTS / "ns3" / scene
    if not args.process_only:
        execute(simulation(scene, args.jobs), args.dry_run)
    if args.dry_run:
        execute(processing(scene, args.jobs, "<temporary summary directory>"), True)
        print(f"Publish to {dest}")
        return
    # The upstream backbone tables include large time series. Retain only the
    # compact inputs needed by the paper, without changing the original runs.
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".summary-", dir=dest) as temp:
        stage = Path(temp)
        source = stage / "native"
        execute(processing(scene, args.jobs, source), False)
        if scene in BACKBONE_CASES:
            publish_backbone(source, stage)
        elif scene == "leaf-spine-ai":
            publish_ai(source, stage)
        else:
            publish_crosscheck(source, stage)
        for path in stage.glob("*.csv"):
            path.replace(dest / path.name)
            print(f"Published {dest / path.name}", flush=True)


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
    sys.path.insert(0, str(TOOLS))
    try:
        scenes = (scene for name in args.scenarios for scene in GROUPS.get(name, (name,)))
        for scene in dict.fromkeys(scenes):
            run(scene, args)
    except (OSError, ValueError, ImportError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"run.py: {exc}\n")


if __name__ == "__main__":
    main()
