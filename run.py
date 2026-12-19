#!/usr/bin/env python3
"""Run ns-3 and FPGA in parallel with one serial queue per platform. Live FPGA tasks reprogram the board."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager, nullcontext
import fcntl
from itertools import groupby
import os
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Event

from scripts.cases import BACKBONE, FPGA, add_case_argument, selected_cases
from scripts.execution import ns3
from scripts.execution.planner import MOTIVATION, build_plan
from scripts.fpga import runner
from scripts.layout import ABLATION, CROSSCHECK, NS3_EVALUATION, THEMIS_SWEEP

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
DEFAULT_JOBS = 24


def execute(command, dry_run):
    ns3.execute(ROOT / "ns3", command, dry_run)


def summarize(task, args):
    """Send each post-processor the directory used by its plotter."""
    scene = task.scenario
    if scene == MOTIVATION:
        output = RESULTS / CROSSCHECK / "ns3"
    else:
        section = THEMIS_SWEEP if task.group == "themis-sweep" else NS3_EVALUATION
        output = RESULTS / section / scene
    execute(ns3.summary_command(ROOT / "ns3", task, args.jobs, output), args.dry_run)
    if task.group == "ns3-main" and scene in BACKBONE:
        source = output / "bm-summary.csv"
        target = RESULTS / ABLATION / scene / source.name
        print(f"  Copy {source} -> {target}", flush=True)
        if not args.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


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
    mode.add_argument("--force", action="store_true",
                      help="Rerun completed ns-3 points. Live FPGA runs always recapture selected methods.")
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
    if args.jobs is None:
        args.jobs = DEFAULT_JOBS
    elif "ns3" not in platforms:
        parser.error("--jobs applies only to ns-3")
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
    for (platform, group), grouped in groupby(tasks, key=lambda task: (task.platform, task.group)):
        batch = list(grouped)
        if platform == "fpga":
            if stop is not None and stop.is_set():
                return
            # Preflight every requested bitstream before touching the shared board.
            cases = tuple(dict.fromkeys(task.scenario for task in batch))
            if group == "crosscheck":
                print(f"[fpga {done + 1}/{len(tasks)}] crosscheck/{cases[0]}", flush=True)
                selection = dict(crosscheck=True, methods=batch[0].methods)
            else:
                print(f"[fpga {done + 1}–{done + len(batch)}/{len(tasks)}] {', '.join(cases)}", flush=True)
                selection = dict(scope="main" if args.case == "main" else "fpga",
                                 methods=(args.method,) if args.method else None)
            runner.run_fpga(ROOT, cases, dry_run=args.dry_run, process_only=args.process_only,
                            image_source=args.fpga_images, **selection, **cancellation)
            done += len(batch)
            continue
        for task in batch:
            if stop is not None and stop.is_set():
                return
            done += 1
            print(f"[{task.platform} {done}/{len(tasks)}] {group}/{task.scenario}", flush=True)
            if not args.process_only:
                pending += ns3.simulate(ROOT / "ns3", task, args, planned, **cancellation)
                if stop is not None and stop.is_set():
                    return
            summarize(task, args)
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
    except (ImportError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"run.py: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
