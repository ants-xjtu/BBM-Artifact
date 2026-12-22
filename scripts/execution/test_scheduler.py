"""Integration checks for case selection, platform queues and command previews."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import shlex
from threading import Barrier, Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.cases import CASES, GROUPS, NS3_CASES
from scripts.execution import scheduler
from scripts.execution.planner import build_plan
from scripts.execution.tasks import FPGATask, NS3Task
from scripts.experiments.ns3.config import MOTIVATION, SELECTED_THEMIS, THEMIS_METHODS


class SelectionTest(unittest.TestCase):
    def test_all_includes_three_main_three_sweeps_and_the_existing_crosscheck(self):
        tasks = build_plan("all", CASES)
        ns3 = [t for t in tasks if isinstance(t, NS3Task)]
        self.assertEqual([(t.group, t.workload) for t in ns3], [
            *((group, scene) for group in ("ns3-main", "themis-sweep") for scene in NS3_CASES),
            ("crosscheck", MOTIVATION),
        ])
        for task in ns3[:3]:
            self.assertEqual([m for m in task.methods if m.startswith("themis")], [SELECTED_THEMIS])
        self.assertEqual(len(THEMIS_METHODS), 13)
        for task in ns3[3:6]:
            self.assertEqual(task.methods, THEMIS_METHODS)
        self.assertEqual(ns3[-1].methods, ("bbm", "dt"))
        fpga = [t for t in tasks if isinstance(t, FPGATask)]
        self.assertEqual(len(fpga), 17)
        self.assertEqual(len(set(fpga)), 17)
        self.assertEqual(fpga[-2:], [FPGATask("crosscheck", "scenario-2", m) for m in ("bbm", "dt")])

    def test_filters_select_whole_tasks(self):
        main, sweep = build_plan("mawi-trace", ("mawi-trace",))
        self.assertEqual(build_plan("ns3-main", ("mawi-trace",)), [main])
        self.assertEqual(build_plan("themis-sweep", ("mawi-trace",)), [sweep])
        self.assertEqual(build_plan("scenario-2", ("scenario-2",), "dt"),
                         [FPGATask("fpga", "scenario-2", "dt")])
        for platform, count in [("ns3", 1), ("fpga", 2)]:
            tasks = build_plan("crosscheck", ("crosscheck",), platform=platform)
            self.assertEqual([t.platform for t in tasks], [platform] * count)

    def test_fpga_capture_is_independent_of_selection(self):
        regular = build_plan("fpga", GROUPS["fpga"])
        self.assertEqual(len(regular), 15)
        for case in ("main", "all"):
            selected = [t for t in build_plan(case, GROUPS[case])
                        if isinstance(t, FPGATask) and t.scope != "crosscheck"]
            self.assertEqual(selected, regular)
        for task in regular:
            scene = task.scenario
            self.assertIn(task, build_plan(scene, (scene,)))
            self.assertEqual(build_plan(scene, (scene,), task.method), [task])


class QueueTest(unittest.TestCase):
    def preview(self):
        out = StringIO()
        args = SimpleNamespace(jobs=3, dry_run=True, fpga_images="rebuild")
        with redirect_stdout(out), patch("subprocess.run") as run:
            scheduler.run_plan(Path("/artifact"), build_plan("all", CASES), args)
        run.assert_not_called()
        return [shlex.split(line[2:]) for line in out.getvalue().splitlines() if line.startswith("+ ")]

    def test_each_preview_has_one_native_command_and_one_export_per_task(self):
        commands = self.preview()
        self.assertEqual(len(commands), 48)
        exports = commands[1::2]
        for cmd, summary in zip(commands[:14:2], exports[:7]):
            self.assertTrue(cmd[0].startswith("./run-"))
            self.assertIn("/artifact/ns3/examples/hybrid-buffer/tools/", summary[1])
            self.assertTrue(summary[-1].startswith("/artifact/results/"))
        for cmd, decode in zip(commands[14::2], exports[7:]):
            self.assertEqual(cmd[1], "/artifact/fpga/run.sh")
            self.assertEqual(decode[1], "/artifact/fpga/post-process.sh")
            self.assertEqual(cmd[cmd.index("-o") + 1], decode[decode.index("-i") + 1])

    def test_decode_failure_prevents_the_next_capture(self):
        tasks = build_plan("scenario-2", ("scenario-2",))
        args = SimpleNamespace(dry_run=True)
        with patch("scripts.experiments.fpga.runner.execute", side_effect=[None, ValueError("decode")]) as execute, \
                redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "decode"):
            scheduler.run_plan(Path("/artifact"), tasks, args)
        self.assertEqual(execute.call_count, 2)

    def test_concurrent_queues_finish_active_work_and_stop_before_the_next_task(self):
        tasks = build_plan("all", CASES)
        both_running = Barrier(2, timeout=5)
        stop = Event()
        events = []

        def simulate(root, task, args):
            both_running.wait()
            raise ValueError("failed simulation")

        def capture(root, task, args, *, last_in_scenario):
            events.append(("run", task.method))
            both_running.wait()
            self.assertTrue(stop.wait(timeout=5))
            events.append(("decode", task.method))

        with patch.object(scheduler, "Event", return_value=stop), \
                patch.object(scheduler, "execute_ns3_task", simulate), \
                patch.object(scheduler, "execute_fpga_task", capture), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
                self.assertRaisesRegex(ValueError, "failed simulation"):
            scheduler.run_plan(Path("/artifact"), tasks, SimpleNamespace(dry_run=False))
        self.assertEqual(events, [("run", "bbm"), ("decode", "bbm")])


if __name__ == "__main__":
    unittest.main()
