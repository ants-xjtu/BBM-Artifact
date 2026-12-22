"""Execute one complete ns-3 workload task through its native shell runner."""

from __future__ import annotations

import os
from pathlib import Path

from scripts.execution.common import execute
from scripts.execution.tasks import NS3Task
from . import config, summary


_CLEAR_ENV = (
    "LEAF_BMS", "SPINE_BMS", "GROUP_MODE", "GROUP_MODE_LIST", "TOPOLOGY_YAML",
    "WORKLOADS", "MESSAGE_SIZE_MB", "ALLTOALLV_SKEW", "NUM_ROUNDS",
    "BM_PROFILE_LABELS", "ENABLE_TRACING",
)


def simulation_command(ns3: Path, task: NS3Task, jobs: int) -> list[str | Path | int]:
    """Build the single native runner invocation for this task's full grid."""
    workload = task.workload
    methods = " ".join(task.methods)
    if workload == config.MOTIVATION:
        return ["./run-motivation.sh", "--programs", workload, "--bms", methods,
                "--max-parallel", jobs]

    if task.group == "themis-sweep":
        method_args = ["--enable-themis-varients", "--themis-varients-bm", methods]
    elif task.group == "ns3-main":
        method_args = ["--baseline-bm", methods]
    else:
        raise ValueError(f"unsupported ns-3 task group: {task.group}")

    if workload == "leaf-spine-ai":
        return [f"./run-leaf-spine-ai-workload-{config.AI_TOPOLOGY}.sh",
                "--bms", methods, "--max-parallel", jobs]

    base = ns3 / "results/star-sim-backbone" / config.BACKBONE_PATHS[workload].parts[0]
    common = ["--run-root", base, "--parallel", jobs, *method_args]
    if workload == "sndlib":
        archive = ns3 / "examples/hybrid-buffer/star-sim-backbone-tests/workload-archive/sndlib"
        return ["./run-star-sim-backbone-traffic-matrix.sh", *common,
                "--precomputed-matrix-dir", archive, "--force-rerun"]
    if workload == "mawi-trace":
        archive = ns3 / "examples/hybrid-buffer/star-sim-backbone-tests/workload-archive/mawi-trace"
        return ["./run-star-sim-backbone-pcap-trace.sh", *common,
                "--trace-root", archive, "--skip-generate", "1", "--force-rerun"]
    raise ValueError(f"unsupported ns-3 workload: {workload}")


def simulation_environment() -> dict[str, str]:
    """Keep native workload defaults independent of caller overrides."""
    env = os.environ.copy()
    for key in _CLEAR_ENV:
        env.pop(key, None)
    return env


def execute_ns3_task(root: Path, task: NS3Task, args) -> None:
    """Run one native shell script, then publish this task's plot summary."""
    ns3 = root / "ns3"
    command = simulation_command(ns3, task, args.jobs)
    execute(command, cwd=ns3, dry_run=args.dry_run, env=simulation_environment())
    summary.summarize_task(root, task, args)
