"""Build the plot tables belonging to one completed ns-3 task."""

from __future__ import annotations

from pathlib import Path
import shutil
import sys

from scripts.execution.common import execute
from scripts.execution.tasks import NS3Task
from scripts.layout import check_table_path, ns3_tables
from . import config


def raw_root(ns3: Path, workload: str) -> Path:
    """Return the native raw-results directory for a complete workload."""
    raw = ns3 / "results"
    if workload in config.BACKBONE:
        return raw / "star-sim-backbone" / config.BACKBONE_PATHS[workload] / "data/runs"
    if workload == config.MOTIVATION:
        return raw / "star-sim-motivation" / workload
    if workload == "leaf-spine-ai":
        return raw / "leaf-spine-ai-workload"
    raise ValueError(f"unsupported ns-3 workload: {workload}")


def summary_command(ns3: Path, task: NS3Task, jobs: int, output: Path) -> list[str | Path | int]:
    tools = ns3 / "examples/hybrid-buffer/tools"
    source = raw_root(ns3, task.workload)
    if task.workload == config.MOTIVATION:
        tool = "summarize_motivation.py"
        arguments = [source]
    elif task.workload == "leaf-spine-ai":
        tool = "summarize_leaf_spine_ai_workload.py"
        sizes = "|".join(map(str, config.AI_MESSAGE_SIZES))
        scenario = config.ai_scenario_name(f"({sizes})")
        arguments = [source, "--workers", jobs,
                     "--topology-regex", f"^{config.AI_TOPOLOGY}$",
                     "--scenario-regex", f"^{scenario}$", "--bm", *task.methods]
    elif task.workload in config.BACKBONE:
        tool = "process_backbone_summary_data.py"
        arguments = ["--results-root", source, "--parallel", jobs, "--summary-only"]
        if task.workload == "mawi-trace":
            arguments.extend(["--segment-us", "400", "--link-gbps", "50"])
        arguments.extend(["--bm", *task.methods])
    else:
        raise ValueError(f"unsupported ns-3 workload: {task.workload}")
    return [sys.executable, tools / tool, *arguments, "--output-dir", output]


def summarize_task(root: Path, task: NS3Task, args) -> None:
    """Write summaries into the same table directories consumed by plot.py."""
    ns3 = root / "ns3"
    tables = [root / "results" / path for path in ns3_tables(task.group, task.workload)]
    if not args.dry_run:
        for path in tables:
            check_table_path(path)

    execute(summary_command(ns3, task, args.jobs, tables[0].parent),
            cwd=ns3, dry_run=args.dry_run)

    # The backbone exporter writes the main table. Ablation owns an independent copy.
    if task.group == "ns3-main" and len(tables) == 2:
        source, target = tables
        print(f"  Copy {source} -> {target}", flush=True)
        if not args.dry_run:
            check_table_path(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
