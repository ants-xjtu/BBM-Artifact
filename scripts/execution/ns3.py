"""Run exact ns-3 grids in the existing native output trees."""

from contextlib import contextmanager
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE
from scripts.evaluation.ns3 import ai, backbone
from . import state
from .planner import MOTIVATION, Task, batches

BACKBONE_PATHS = {
    "sndlib": Path("sndlib-traffic-matrix") /
              "brain/20120901-0000-group_weighted-grouped-50G-ports-128-epoch-sum-720-epoch-400us",
    "mawi-trace": Path("mawi-trace/50G-400us-400us-timeslice-400us/prefix-ecmp-8way"),
}


def raw_root(ns3, scene):
    raw = ns3 / "results"
    if scene in BACKBONE:
        return raw / "star-sim-backbone" / BACKBONE_PATHS[scene] / "data/runs"
    if scene == MOTIVATION:
        return raw / "star-sim-motivation" / MOTIVATION
    return raw / "leaf-spine-ai-workload"


def raw_directory(ns3, scene, method, point):
    base = raw_root(ns3, scene)
    if scene == MOTIVATION:
        return base / method
    if scene in BACKBONE:
        prefix = "50G-" if scene == "sndlib" else ""
        return base / method / f"{prefix}{point}%"
    return base / ai.TOPOLOGY / ai.scenario_name(point) / method


def simulation(ns3, task, jobs, matrix_id=None):
    """Use the pinned runners' default grids except when resuming a subset."""
    scene = task.scenario
    methods = " ".join(task.methods)
    points = " ".join(map(str, task.points))
    if scene == MOTIVATION:
        return ["./run-motivation.sh", "--programs", MOTIVATION, "--bms", methods,
                "--max-parallel", jobs]
    if scene == "leaf-spine-ai":
        cmd = [f"./run-leaf-spine-ai-workload-{ai.TOPOLOGY}.sh", "--bms", methods,
               "--max-parallel", jobs]
        if task.points != ai.MESSAGE_SIZES:
            cmd.extend(["--message-size-mb", points])
        return cmd

    # Both scripts enable the baseline by default and skip summaries unless plotting.
    # The native sweep option uses the spelling "varients".
    base = ns3 / "results/star-sim-backbone" / BACKBONE_PATHS[scene].parts[0]
    common = ["--run-root", base, "--parallel", jobs]
    if task.group == "themis-sweep":
        common.extend(["--enable-themis-varients", "--themis-varients-bm", methods])
    else:
        common.extend(["--baseline-bm", methods])
    if scene == "sndlib":
        # Omitting the start XML would select a random 720-hour BRAIN window.
        example = ns3 / "examples/hybrid-buffer"
        matrix = example / "sndlib/directed-brain-1hour-over-375day/demandMatrix_1min_20120901-0000_brain.xml"
        cmd = ["./run-star-sim-backbone-traffic-matrix.sh", *common, "--epoch-xml", matrix,
               "--matrix-prepare-parallel", jobs]
        if matrix_id:
            cmd.extend(["--matrix-base", example / "star-sim-backbone-tests/traffic-matrix" / matrix_id])
        if task.points != backbone.LOADS:
            cmd.extend(["--loads", points])
        return cmd
    cmd = ["./run-star-sim-backbone-pcap-trace.sh", *common]
    if task.points[0] != backbone.LOADS[0]:
        cmd.extend(["--start-load-percent", task.points[0]])
    if task.points[-1] != backbone.LOADS[-1]:
        cmd.extend(["--end-load-percent", task.points[-1]])
    return cmd


def summary_command(ns3, task, jobs, output):
    """Select the native summarizer and the runs belonging to this paper section."""
    scene = task.scenario
    tools = ns3 / "examples/hybrid-buffer/tools"
    source = raw_root(ns3, scene)
    if scene == MOTIVATION:
        tool = "summarize_motivation.py"
        args = [source]
    elif scene == "leaf-spine-ai":
        tool = "summarize_leaf_spine_ai_workload.py"
        sizes = "|".join(map(str, task.points))
        scenario = ai.scenario_name(f"({sizes})")
        args = [source, "--workers", jobs, "--topology-regex", f"^{ai.TOPOLOGY}$",
                "--scenario-regex", f"^{scenario}$", "--bm", *task.methods]
    else:
        tool = "process_backbone_summary_data.py"
        args = ["--results-root", source, "--parallel", jobs, "--summary-only"]
        if scene == "mawi-trace":
            args.extend(["--segment-us", "400", "--link-gbps", "50"])
        args.extend(["--bm", *task.methods])
    return [sys.executable, tools / tool, *args, "--output-dir", output]


def execute(ns3, command, dry_run):
    args = list(map(str, command))
    print("+", shlex.join(args), flush=True)
    if not dry_run:
        # Keep the native AI defaults independent of caller overrides. Layer-specific
        # lists would also turn --bms into a cross product.
        env = os.environ.copy()
        for key in ("LEAF_BMS", "SPINE_BMS", "GROUP_MODE", "GROUP_MODE_LIST", "TOPOLOGY_YAML",
                    "WORKLOADS", "MESSAGE_SIZE_MB", "ALLTOALLV_SKEW", "NUM_ROUNDS",
                    "BM_PROFILE_LABELS", "ENABLE_TRACING"):
            env.pop(key, None)
        subprocess.run(args, cwd=ns3, check=True, env=env)


def point_signature(ns3, scene, method, point, *, input_cache=None):
    # Normalize the two paper views and the worker count to the same single run.
    one = Task("ns3-main", scene, (method,), (point,))
    settings = tuple(map(str, simulation(ns3, one, 1)))
    return state.signature(ns3, scene, method, point, settings, input_cache=input_cache)


@contextmanager
def fresh_outputs(ns3, batch):
    """Prevent native cache hits on stale points. Restore prior data for failed points."""
    raw = ns3 / "results"
    raw.mkdir(parents=True, exist_ok=True)
    resolved = raw.resolve()
    with TemporaryDirectory(prefix=".rerun-", dir=raw) as tmp:
        previous = {}
        completed = set()
        try:
            for method, point in batch.grid():
                directory = raw_directory(ns3, batch.scenario, method, point)
                if directory.resolve() != resolved / directory.relative_to(raw):
                    raise ValueError(f"Refusing to replace a linked run: {directory}")
                if directory.exists():
                    if not directory.is_dir():
                        raise ValueError(f"Expected a run directory: {directory}")
                    backup = Path(tmp) / str(len(previous))
                    directory.rename(backup)
                    previous[directory] = backup
            yield completed
        finally:
            for directory, backup in previous.items():
                if directory not in completed:
                    if directory.exists():
                        directory.rename(backup.with_suffix(".failed"))
                    backup.rename(directory)


def run_batch(ns3, batch, command):
    """Save independently completed points even when a sibling exits with an error."""
    with fresh_outputs(ns3, batch) as completed:
        failures = []
        try:
            execute(ns3, command, False)
        finally:
            # The native runner may have rebuilt binaries since planning.
            input_cache = {}
            for method, point in batch.grid():
                directory = raw_directory(ns3, batch.scenario, method, point)
                try:
                    digest = point_signature(ns3, batch.scenario, method, point, input_cache=input_cache)
                    state.record(directory, digest, batch.scenario)
                    completed.add(directory)
                except (OSError, ValueError) as error:
                    failures.append(f"{method}/{point}: {error}")
        if failures:
            raise ValueError("Incomplete ns-3 runs: " + ", ".join(failures))


def simulate(ns3, task, args, planned, *, stop=None):
    """One blocking native invocation per distinct missing parameter grid."""
    scene = task.scenario
    pending = set()
    input_cache = {}
    for method, point in task.grid():
        if stop is not None and stop.is_set():
            return 0
        key = (scene, method, point)
        if key in planned:
            continue
        directory = raw_directory(ns3, *key)
        if not args.force and (directory / state.MARKER).is_file():
            digest = point_signature(ns3, *key, input_cache=input_cache)
            if state.reusable(directory, digest, scene):
                continue
        pending.add((method, point))
    required = len(task.methods) * len(task.points)
    print(f"  required={required} reused={required - len(pending)} pending={len(pending)}", flush=True)
    matrix = None
    if pending and scene == "sndlib":
        matrix = "<input-id>" if args.dry_run else state.sndlib_matrix_id(ns3)
    dispatched = 0
    for batch in batches(task, pending):
        if stop is not None and stop.is_set():
            return dispatched
        command = simulation(ns3, batch, args.jobs, matrix)
        if args.dry_run:
            execute(ns3, command, True)
        else:
            run_batch(ns3, batch, command)
        dispatched += len(batch.methods) * len(batch.points)
    planned.update((scene, method, point) for method, point in task.grid())
    return dispatched
