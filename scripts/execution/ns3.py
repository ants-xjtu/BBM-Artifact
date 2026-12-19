"""Run exact ns-3 grids in the existing native output trees."""

from contextlib import contextmanager
import os
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory

from scripts.cases import BACKBONE
from scripts.evaluation.ns3 import ai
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
    return base / ai.TOPOLOGY / f"alltoallv-leaf-balanced64-skew08-msg{point}mb" / method


def simulation(ns3, task, jobs, matrix_id=None):
    """Pass exactly one list per flag, including the native 'varients' spelling."""
    scene = task.scenario
    methods = " ".join(task.methods)
    points = " ".join(map(str, task.points))
    if scene == MOTIVATION:
        return ["./run-motivation.sh", "--programs", MOTIVATION, "--bms", methods,
                "--max-parallel", jobs]
    if scene == "leaf-spine-ai":
        return [f"./run-leaf-spine-ai-workload-{ai.TOPOLOGY}.sh", "--workloads", "alltoallv",
                "--group-mode", "leaf-balanced64", "--message-size-mb", points,
                "--alltoallv-skew", "0.8", "--bms", methods, "--num-rounds", "1",
                "--bm-profile-labels", "0", "--enable-tracing", "0", "--max-parallel", jobs]

    group = "themis-varients" if task.group == "themis-sweep" else "baseline"
    common = [f"--enable-{group}", f"--{group}-bm", methods, "--no-summary-data",
              "--parallel", jobs, "--port-count", "128", "--flow-start-mode", "random",
              "--flow-start-mean-us", "20", "--enable-tracing", "1", "--pkt-size", "996"]
    example = ns3 / "examples/hybrid-buffer"
    star = example / "star-sim-backbone-tests"
    base = ns3 / "results/star-sim-backbone" / BACKBONE_PATHS[scene].parts[0]
    if scene == "sndlib":
        matrix = example / "sndlib/directed-brain-1hour-over-375day/demandMatrix_1min_20120901-0000_brain.xml"
        if matrix_id:
            common.extend(["--matrix-base", star / "traffic-matrix" / matrix_id])
        return ["./run-star-sim-backbone-traffic-matrix.sh", "--run-root", base,
                "--kind", "brain", "--epoch-xml", matrix, "--aggregate-epochs",
                "--aggregate-epoch-count", "720", "--epoch-sample-count", "1",
                "--epoch-duration-us", "400", "--matrix-prepare-parallel", jobs,
                "--matrix-mode", "group_weighted",
                "--group-hash-mode", "direct", "--port-rate-gbps", "50", "--loads", points, *common]
    return ["./run-star-sim-backbone-pcap-trace.sh", "--run-root", base,
            "--trace-root", star / "traces", "--skip-generate", "1",
            "--destination-key", "prefix-ecmp", "--ecmp-width", "8",
            "--hash-time-slice-us", "400", "--segment-us", "400",
            "--input-bin-us", "400", "--link-gbps", "50", "--num-segments", "128",
            "--start-load-percent", task.points[0], "--end-load-percent", task.points[-1],
            "--step-load-percent", "10", *common]


def execute(ns3, command, dry_run):
    args = list(map(str, command))
    print("+", shlex.join(args), flush=True)
    if not dry_run:
        # Native AI environment overrides can otherwise turn --bms into a cross product.
        env = os.environ.copy()
        for key in ("LEAF_BMS", "SPINE_BMS", "GROUP_MODE_LIST", "TOPOLOGY_YAML"):
            env.pop(key, None)
        subprocess.run(args, cwd=ns3, check=True, env=env)


def point_signature(ns3, scene, method, point):
    # Normalize the two paper views and the worker count to the same single run.
    one = Task("ns3-main", scene, (method,), (point,))
    settings = tuple(map(str, simulation(ns3, one, 1)))
    return state.signature(ns3, scene, method, point, settings)


@contextmanager
def fresh_outputs(ns3, batch):
    """Prevent native cache hits on stale points. Restore prior data for failed points."""
    raw = ns3 / "results"
    raw.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".rerun-", dir=raw) as tmp:
        previous = {}
        completed = set()
        try:
            for method, point in batch.grid():
                directory = raw_directory(ns3, batch.scenario, method, point)
                if directory.resolve() != raw.resolve() / directory.relative_to(raw):
                    raise ValueError(f"Refusing to replace a linked run: {directory}")
                if directory.exists() and not directory.is_dir():
                    raise ValueError(f"Expected a run directory: {directory}")
                if directory.exists():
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
            for method, point in batch.grid():
                directory = raw_directory(ns3, batch.scenario, method, point)
                try:
                    digest = point_signature(ns3, batch.scenario, method, point)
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
    for method, point in task.grid():
        key = (scene, method, point)
        if key in planned:
            continue
        directory = raw_directory(ns3, *key)
        if (not args.force and (directory / state.MARKER).is_file()
                and state.reusable(directory, point_signature(ns3, *key), scene)):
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
