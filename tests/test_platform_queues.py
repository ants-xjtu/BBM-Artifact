"""Exercise platform scheduling without a simulator, hardware or saved captures."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from threading import Event, current_thread
import unittest
from unittest.mock import patch

import run
from scripts.cases import FPGA


def plan(case, *options, dry_run=False):
    # Parse the real CLI without requiring an initialized simulator checkout.
    with patch("sys.argv", ["run.py", "--case", case, *options, "--dry-run"]):
        args, tasks = run.arguments()
    args.dry_run = dry_run
    return tasks, args


class PlatformQueueTests(unittest.TestCase):
    def test_mixed_queues_overlap_and_preserve_each_platform_order(self):
        for case in ("main", "all", "crosscheck"):
            for options in ((), ("--process-only",), ("--process-only", "--bitstream", "build")):
                with self.subTest(case=case, options=options):
                    self.check_overlap(*plan(case, *options))

    def check_overlap(self, tasks, args):
        ns3_started, fpga_finished = Event(), Event()
        ns3_steps, fpga_steps = [], []
        ns3_tasks = [task for task in tasks if task.platform == "ns3"]

        def step(stage, task):
            ns3_steps.append((stage, task))
            if len(ns3_steps) == 1:
                # Even the FPGA crosscheck must be able to finish independently.
                ns3_started.set()
                self.assertTrue(fpga_finished.wait(5), "FPGA queue blocked behind ns-3")
            return 0

        def capture(root, cases, mode, dry_run, **kwargs):
            self.assertTrue(ns3_started.wait(5), "ns-3 queue blocked behind FPGA")
            self.assertEqual(kwargs["process_only"], args.process_only)
            if args.case == "crosscheck":
                self.assertTrue(kwargs["crosscheck"])
                self.assertEqual(kwargs["methods"], ("bbm", "dt"))
            fpga_steps.append(cases)
            if args.case != "all":
                fpga_finished.set()

        def publish(*args, **kwargs):
            fpga_steps.append("publish")
            fpga_finished.set()

        with redirect_stdout(StringIO()), \
                patch.object(run.ns3, "simulate", lambda root, task, *a, **kw: step("run", task)), \
                patch.object(run, "summarize", lambda task, _: step("summary", task)), \
                patch.object(run.runner, "run_fpga", capture), \
                patch.object(run.runner, "publish_crosscheck", publish):
            run.run_plan(tasks, args)

        stages = ("summary",) if args.process_only else ("run", "summary")
        self.assertEqual(ns3_steps, [(stage, task) for task in ns3_tasks for stage in stages])
        expected = [("scenario-2",)] if args.case == "crosscheck" else [tuple(FPGA)]
        if args.case == "all":
            expected.append("publish")
        self.assertEqual(fpga_steps, expected)

    def test_either_failure_stops_new_work_and_joins_the_other_queue(self):
        for failed in ("ns3", "fpga"):
            with self.subTest(failed=failed):
                started, finished = Event(), Event()

                def work(platform, stop):
                    if platform == failed:
                        self.assertTrue(started.wait(5))
                        raise ValueError(f"{failed} failed")
                    started.set()
                    if stop.wait(5):
                        finished.set()
                    return 0

                def simulate(*args, stop):
                    return work("ns3", stop)

                def capture(*args, stop, **kwargs):
                    work("fpga", stop)

                with redirect_stderr(StringIO()), redirect_stdout(StringIO()), \
                        patch.object(run.ns3, "simulate", simulate), \
                        patch.object(run.runner, "run_fpga", capture), \
                        patch.object(run, "summarize") as summarize, \
                        patch.object(run.runner, "publish_crosscheck") as publish, \
                        self.assertRaisesRegex(ValueError, f"{failed} failed"):
                    run.run_plan(*plan("all"))
                self.assertTrue(finished.is_set())
                summarize.assert_not_called()
                publish.assert_not_called()

    def test_build_single_platform_and_previews_stay_synchronous(self):
        for case, options, dry_run in (("main", ("--bitstream", "build"), False),
                                       ("ns3-main", (), False), ("fpga", (), False),
                                       ("all", (), True)):
            with self.subTest(case=case, options=options, dry_run=dry_run):
                tasks, args = plan(case, *options, dry_run=dry_run)
                threads = []

                def record(*args, **kwargs):
                    threads.append(current_thread())
                    return 0

                with redirect_stdout(StringIO()), patch.object(run.ns3, "simulate", record), \
                        patch.object(run, "summarize", record), \
                        patch.object(run.runner, "run_fpga", record), \
                        patch.object(run.runner, "publish_crosscheck", record):
                    run.run_plan(tasks, args)
                # One simulation and summary per ns-3 task, one batched FPGA
                # capture, plus the FPGA comparison publication for "all".
                count = 2 * sum(task.platform == "ns3" for task in tasks)
                count += int(any(task.platform == "fpga" for task in tasks)) + int(case == "all")
                self.assertEqual(threads, [current_thread()] * count)
