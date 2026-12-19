#!/usr/bin/env python3
"""Run one serial queue per platform. Live FPGA tasks reprogram the board."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager, nullcontext
import fcntl
from itertools import groupby
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event

from scripts.cases import BACKBONE, FPGA, add_case_argument, selected_cases
from scripts.evaluation.ns3 import ai, backbone, themis
from scripts.execution import ns3
from scripts.execution.planner import MOTIVATION, build_plan
from scripts.fpga import runner
from scripts.layout import ABLATION, CROSSCHECK, NS3_EVALUATION, THEMIS_SWEEP

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
DEFAULT_JOBS = 24


def processing(scene, jobs, *, methods=(), source=None, output=None):
    tools = ROOT / "ns3/examples/hybrid-buffer/tools"
    source = source or ns3.raw_root(ROOT / "ns3", scene)
    output = output or RESULTS / NS3_EVALUATION / scene
    if scene in BACKBONE:
        flags = (["--segment-us", "400", "--input-bin-us", "400", "--link-gbps", "50",
                  "--port-count", "128", "--test-name", "star-sim-backbone-trace"]
                 if scene == "mawi-trace" else [])
        tool = "process_backbone_summary_data.py"
        args = ["--results-root", source, "--parallel", jobs, *flags]
        if methods:
            args.extend(["--bm", *methods])
    elif scene == "leaf-spine-ai":
        tool = "summarize_leaf_spine_ai_workload.py"
        args = [source, "--topology-regex", f"^{ai.TOPOLOGY}$", "--workers", jobs,
                "--scenario-regex", "^alltoallv-leaf-balanced64-skew08-msg(32|64|128|256)mb$"]
    else:
        raise ValueError(f"unsupported ns-3 case: {scene}")
    return [sys.executable, tools / tool, *args, "--output-dir", output]


def ablation_summary(scene, source=None, output=None):
    return [sys.executable, ROOT / "scripts" / ABLATION / "summarize.py",
            source or RESULTS / NS3_EVALUATION / scene, "--output-dir", output or RESULTS / ABLATION / scene]


def themis_summary(scene, source=None):
    return [sys.executable, ROOT / "scripts" / THEMIS_SWEEP / "summarize.py",
            source or RESULTS / NS3_EVALUATION / scene, "--output-dir", RESULTS / THEMIS_SWEEP / scene]


def execute(command, dry_run):
    ns3.execute(ROOT / "ns3", command, dry_run)


def publish_evaluation(stage):
    """Preflight destinations before replacing any of the staged CSVs."""
    outputs = {}
    for table in (stage / "evaluation").rglob("*.csv"):
        target = RESULTS / table.relative_to(stage)
        if target.parent.resolve() != RESULTS.resolve() / target.parent.relative_to(RESULTS):
            raise ValueError(f"Refusing to write through a linked directory: {target.parent}")
        if target.exists() and not target.is_file():
            raise ValueError(f"Expected a summary file at {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        outputs[table] = target
    for table, target in outputs.items():
        table.replace(target)


def summarize(task, args):
    """Stage only the selected view, including previously completed points."""
    scene = task.scenario
    raw = ns3.raw_root(ROOT / "ns3", scene)
    if scene == MOTIVATION:
        execute([sys.executable, ROOT / "scripts" / CROSSCHECK / "summarize.py", raw,
                 "--output-dir", RESULTS / CROSSCHECK / "ns3"], args.dry_run)
        return

    sweep = task.group == "themis-sweep"
    if not args.dry_run:
        RESULTS.mkdir(exist_ok=True)
    workspace = (nullcontext(RESULTS / ".stage-<id>") if args.dry_run
                 else TemporaryDirectory(prefix=".stage-", dir=RESULTS))
    with workspace as tmp:
        stage = Path(tmp)
        source = raw
        if scene == "leaf-spine-ai":
            # The native AI reader has no BM filter. Exclude unrelated or partial runs.
            source = stage / "inputs"
            if not args.dry_run:
                for method, point in task.grid():
                    directory = ns3.raw_directory(ROOT / "ns3", scene, method, point)
                    if not directory.is_dir():
                        raise FileNotFoundError(f"Missing AI run: {directory}")
                    link = source / directory.relative_to(raw)
                    link.parent.mkdir(parents=True, exist_ok=True)
                    link.symlink_to(directory, target_is_directory=True)
        tables = stage / NS3_EVALUATION / scene
        execute(processing(scene, args.jobs, methods=task.methods, source=source, output=tables),
                args.dry_run)
        if not args.dry_run:
            if scene in BACKBONE:
                hit = (themis.ORIGINAL, backbone.SELECTED_THEMIS) if sweep else ()
                backbone.read_rows(tables / "across-load/bm-summary.csv", task.methods, hit_methods=hit)
            else:
                ai.rows(tables / "ai-workload-summary.csv", task.methods)
        if sweep:
            # Never overwrite the main tables with a sweep-only policy set.
            execute(themis_summary(scene, tables), args.dry_run)
            return
        if scene in BACKBONE:
            execute(ablation_summary(scene, tables, stage / ABLATION / scene), args.dry_run)
            print(f"  Publish ablation at {RESULTS / ABLATION / scene / 'bm-summary.csv'}", flush=True)
        print(f"  Publish summaries at {RESULTS / NS3_EVALUATION / scene}", flush=True)
        if not args.dry_run:
            publish_evaluation(stage)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser)
    parser.add_argument("--method", help="Run one method in a single FPGA scenario.")
    parser.add_argument("--platform", choices=("ns3", "fpga"), help="Select one side of crosscheck.")
    parser.add_argument("--bitstream", choices=("prebuilt", "build"),
                        help="Use prebuilt FPGA images (default) or build temporary images.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--process-only", action="store_true",
                      help="Reprocess saved records without simulation, compilation or board access.")
    mode.add_argument("--force", action="store_true", help="Rerun completed points once per plan.")
    parser.add_argument("--dry-run", action="store_true", help="Preview the plan without running it.")
    parser.add_argument("-j", "--jobs", type=int,
                        help=f"Concurrency limit passed to each ns-3 script (default: {DEFAULT_JOBS}).")
    args = parser.parse_args()
    scenes = selected_cases(parser, args)
    if args.platform and args.case != "crosscheck":
        parser.error("--platform applies only to crosscheck")
    if args.method is not None and (args.case not in FPGA or args.method not in runner.VARIANTS[args.case]):
        parser.error("--method requires a valid method for a single FPGA scenario")
    tasks = build_plan(args.case, scenes, args.method, args.platform)
    platforms = {task.platform for task in tasks}
    if args.jobs is not None and "ns3" not in platforms:
        parser.error("--jobs applies only to ns-3")
    if args.bitstream and "fpga" not in platforms:
        parser.error("--bitstream requires an FPGA task")
    if args.jobs is None:
        args.jobs = DEFAULT_JOBS
    elif args.jobs < 1:
        parser.error("--jobs must be positive")
    if "ns3" in platforms and not args.dry_run and not (ROOT / "ns3/examples/hybrid-buffer/tools").is_dir():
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


def run_queue(tasks, args, *, stop=None):
    """Run a platform queue, or the complete serial plan for a live build."""
    planned = set()
    pending = 0
    done = 0
    mode = args.bitstream or "prebuilt"
    for group, grouped in groupby(tasks, key=lambda task: task.group):
        batch = list(grouped)
        if group == "fpga":
            if stop is not None and stop.is_set():
                return
            # Preflight every requested bitstream before touching the shared board.
            cases = tuple(dict.fromkeys(task.scenario for task in batch))
            print(f"[fpga {done + 1}–{done + len(batch)}/{len(tasks)}] {', '.join(cases)}", flush=True)
            runner.run_fpga(ROOT, cases, mode, args.dry_run, process_only=args.process_only,
                            methods=(args.method,) if args.method else None, force=args.force, stop=stop)
            done += len(batch)
            continue
        for task in batch:
            if stop is not None and stop.is_set():
                return
            done += 1
            print(f"[{task.platform} {done}/{len(tasks)}] {group}/{task.scenario}", flush=True)
            if task.platform == "ns3":
                if not args.process_only:
                    pending += ns3.simulate(ROOT / "ns3", task, args, planned, stop=stop)
                    if stop is not None and stop.is_set():
                        return
                summarize(task, args)
            elif args.case == "all":
                runner.publish_crosscheck(ROOT, args.dry_run)
            else:
                runner.run_fpga(ROOT, (task.scenario,), mode, args.dry_run,
                                process_only=args.process_only, methods=task.methods,
                                force=args.force, crosscheck=True, stop=stop)
    if planned:
        action = "to run" if args.dry_run else "run"
        print(f"ns-3: {len(planned)} unique simulations, {pending} {action}, "
              f"{len(planned) - pending} reused from previous runs.")


def run_plan(tasks, args):
    queues = {}
    for task in tasks:
        queues.setdefault(task.platform, []).append(task)
    if len(queues) < 2 or (args.bitstream == "build" and not args.process_only):
        if len(queues) == 2:
            print("The platforms run serially for FPGA bitstream builds.", flush=True)
        run_queue(tasks, args)
        return

    print("ns-3 and FPGA run in parallel, with one serial queue per platform.", flush=True)
    if args.dry_run:
        # Print complete queues in a stable order without launching either worker.
        for queue in queues.values():
            run_queue(queue, args)
        return

    stop = Event()
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="platform") as pool:
        try:
            futures = [pool.submit(run_queue, queue, args, stop=stop) for queue in queues.values()]
            for future in as_completed(futures):
                future.result()
        except BaseException as exc:
            # Let active native commands finish and save valid outputs before unlocking.
            stop.set()
            print(f"Stopping both queues after {type(exc).__name__}. Waiting for active work to finish.",
                  file=sys.stderr, flush=True)
            raise


def main():
    args, tasks = arguments()
    try:
        with nullcontext() if args.dry_run else exclusive_run():
            run_plan(tasks, args)
    except (ImportError, OSError, ValueError, csv.Error, subprocess.CalledProcessError) as exc:
        print(f"run.py: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
