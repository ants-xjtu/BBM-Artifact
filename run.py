#!/usr/bin/env python3
"""Run ns-3 and FPGA in parallel with one serial queue per platform. Live FPGA tasks reprogram the board."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from contextlib import ExitStack, contextmanager, nullcontext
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
        flags = (["--segment-us", "400", "--link-gbps", "50", "--port-count", "128"]
                 if scene == "mawi-trace" else [])
        tool = "process_backbone_summary_data.py"
        args = ["--results-root", source, "--parallel", jobs, *flags]
        if methods:
            args.extend(["--bm", *methods])
    elif scene == "leaf-spine-ai":
        tool = "summarize_leaf_spine_ai_workload.py"
        args = [source, "--workers", jobs]
    else:
        raise ValueError(f"unsupported ns-3 case: {scene}")
    return [sys.executable, tools / tool, *args, "--output-dir", output]


def themis_summary(scene, source=None):
    return [sys.executable, ROOT / "scripts" / THEMIS_SWEEP / "summarize.py",
            source or RESULTS / NS3_EVALUATION / scene, "--output-dir", RESULTS / THEMIS_SWEEP / scene]


def execute(command, dry_run):
    ns3.execute(ROOT / "ns3", command, dry_run)


def publish_evaluation(scene, summaries, dry_run):
    """Keep the main and ablation tables from the same run if publication fails."""
    outputs = []
    for section, table in summaries.items():
        target = RESULTS / section / scene / table.name
        print(f"  Publish summary at {target}", flush=True)
        if dry_run:
            continue
        if target.parent.resolve() != RESULTS.resolve() / section / scene:
            raise ValueError(f"Refusing to write through a linked directory: {target.parent}")
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f"Expected a regular summary file at {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        outputs.append((table, target))

    with ExitStack() as rollback:
        for table, target in outputs:
            if target.exists():
                backup = table.with_suffix(".previous")
                backup.hardlink_to(target)
                rollback.callback(backup.replace, target)
            else:
                rollback.callback(target.unlink, missing_ok=True)
            table.replace(target)
        rollback.pop_all()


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
        table = tables / ("across-load/bm-summary.csv" if scene in BACKBONE else "ai-workload-summary.csv")
        if not args.dry_run:
            if scene in BACKBONE:
                hit = (themis.ORIGINAL, backbone.SELECTED_THEMIS) if sweep else ()
                backbone.read_rows(table, task.methods, hit_methods=hit)
            else:
                ai.rows(table, task.methods)
        if sweep:
            # Never overwrite the main tables with a sweep-only policy set.
            execute(themis_summary(scene, tables), args.dry_run)
            return
        summaries = {NS3_EVALUATION: table}
        if scene in BACKBONE:
            ablation = stage / ABLATION / scene
            execute([sys.executable, ROOT / "scripts" / ABLATION / "summarize.py", tables,
                     "--output-dir", ablation], args.dry_run)
            summaries[ABLATION] = ablation / "bm-summary.csv"
        publish_evaluation(scene, summaries, args.dry_run)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_case_argument(parser)
    parser.add_argument("--method", help="Run one method in a single FPGA scenario.")
    parser.add_argument("--fpga-images", choices=runner.IMAGE_SOURCES,
                        help="Use reviewer images (prebuild, default) or local images (rebuild) for FPGA captures.")
    parser.add_argument("--platform", choices=("ns3", "fpga"),
                        help="Run one side of crosscheck. FPGA captures are independent of scenario-2.")
    parser.add_argument("--serial-platforms", action="store_true",
                        help="Run experiment groups sequentially. Each ns-3 script still uses --jobs.")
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
    if args.fpga_images is None:
        args.fpga_images = "prebuild"
    elif "fpga" not in platforms or args.process_only:
        parser.error("--fpga-images applies only to live FPGA runs")
    if args.jobs is not None and "ns3" not in platforms:
        parser.error("--jobs applies only to ns-3")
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
    """Process one ordered queue, including each task's post-processing."""
    planned = set()
    pending = 0
    done = 0
    cancellation = {"stop": stop} if stop is not None else {}
    for group, grouped in groupby(tasks, key=lambda task: task.group):
        batch = list(grouped)
        if group == "fpga":
            if stop is not None and stop.is_set():
                return
            # Preflight every requested bitstream before touching the shared board.
            cases = tuple(dict.fromkeys(task.scenario for task in batch))
            print(f"[fpga {done + 1}–{done + len(batch)}/{len(tasks)}] {', '.join(cases)}", flush=True)
            runner.run_fpga(ROOT, cases, dry_run=args.dry_run, process_only=args.process_only,
                            methods=(args.method,) if args.method else None, force=args.force,
                            image_source=args.fpga_images,
                            scope="main" if args.case == "main" else "fpga", **cancellation)
            done += len(batch)
            continue
        for task in batch:
            if stop is not None and stop.is_set():
                return
            done += 1
            print(f"[{task.platform} {done}/{len(tasks)}] {group}/{task.scenario}", flush=True)
            if task.platform == "ns3":
                if not args.process_only:
                    pending += ns3.simulate(ROOT / "ns3", task, args, planned, **cancellation)
                    if stop is not None and stop.is_set():
                        return
                summarize(task, args)
            else:
                runner.run_fpga(ROOT, (task.scenario,), dry_run=args.dry_run,
                                process_only=args.process_only, methods=task.methods,
                                force=args.force, crosscheck=True, image_source=args.fpga_images,
                                **cancellation)
    if planned:
        action = "to run" if args.dry_run else "run"
        print(f"ns-3: {len(planned)} unique simulations, {pending} {action}, "
              f"{len(planned) - pending} reused from previous runs.")


def run_plan(tasks, args):
    """Keep the original order within each platform and run both queues concurrently."""
    queues = {}
    for task in tasks:
        queues.setdefault(task.platform, []).append(task)
    if len(queues) < 2 or args.serial_platforms:
        run_queue(tasks, args)
        return

    print("ns-3 and FPGA run in parallel, with one serial queue per platform.", flush=True)
    if args.dry_run:
        # Keep previews deterministic and avoid creating worker threads.
        for queue in queues.values():
            run_queue(queue, args)
        return

    stop = Event()

    def worker(queue):
        try:
            run_queue(queue, args, stop=stop)
        except BaseException:
            # Signal the other queue immediately, before the main thread wakes.
            stop.set()
            raise

    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="platform") as pool:
        try:
            futures = [pool.submit(worker, queue) for queue in queues.values()]
            for future in as_completed(futures):
                future.result()
        except BaseException as exc:
            # Also handle interrupts on the main thread. Join workers before unlocking.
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
