"""Dispatch serial platform queues concurrently, stopping between complete tasks."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
from threading import Event

from scripts.experiments.fpga.runner import execute_fpga_task
from scripts.experiments.ns3.runner import execute_ns3_task
from .tasks import FPGATask


def run_queue(root, queue, args, stop):
    """A runner returns only after the task's post-processing has finished."""
    for index, task in enumerate(queue):
        if stop.is_set():
            return
        print(f"[{task.platform} {index + 1}/{len(queue)}] {task.label}", flush=True)
        if isinstance(task, FPGATask):
            following = queue[index + 1] if index + 1 < len(queue) else None
            last = following is None or (task.scope, task.scenario) != (following.scope, following.scenario)
            execute_fpga_task(root, task, args, last_in_scenario=last)
        else:
            execute_ns3_task(root, task, args)


def run_plan(root, tasks, args):
    queues = {}
    for task in tasks:
        queues.setdefault(task.platform, []).append(task)
    stop = Event()
    if len(queues) > 1:
        print("ns-3 and FPGA run in parallel, with one serial queue per platform.", flush=True)
    if len(queues) < 2 or args.dry_run:
        # Keep previews deterministic.
        for queue in queues.values():
            run_queue(root, queue, args, stop)
        return

    def worker(queue):
        try:
            run_queue(root, queue, args, stop)
        except BaseException:
            stop.set()
            raise

    with ThreadPoolExecutor(max_workers=len(queues), thread_name_prefix="platform") as pool:
        try:
            futures = [pool.submit(worker, queue) for queue in queues.values()]
            for future in as_completed(futures):
                future.result()
        except BaseException as exc:
            # Keep the checkout locked until the other platform finishes its active task.
            stop.set()
            print(f"Stopping both queues after {type(exc).__name__}. Waiting for active work to finish.",
                  file=sys.stderr, flush=True)
            raise
