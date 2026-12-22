"""Focused tests for one-task FPGA capture and post-processing."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.execution.planner import build_plan
from scripts.execution.tasks import FPGATask
from scripts.experiments.fpga import runner


class ExecuteFPGATaskTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    @staticmethod
    def args(*, dry_run=False, fpga_images="rebuild"):
        return SimpleNamespace(
            dry_run=dry_run,
            fpga_images=fpga_images,
        )

    def test_live_task_calls_capture_then_decode_once(self):
        task = FPGATask("fpga", "scenario-1", "dt")
        with patch("scripts.experiments.fpga.runner.execute") as execute, \
                patch("scripts.experiments.fpga.runner.summarize_scenario") as summarize:
            runner.execute_fpga_task(self.root, task, self.args(fpga_images="prebuild"))

        self.assertEqual(execute.call_count, 2)
        capture, decode = [call.args[0] for call in execute.call_args_list]
        self.assertEqual(capture[:2], ["bash", str(self.root / "fpga/run.sh")])
        self.assertEqual(decode[:2], ["bash", str(self.root / "fpga/post-process.sh")])
        self.assertEqual(capture[capture.index("--image-dir") + 1],
                         str(self.root / "bitstreams/scenario-1/dt/prebuild"))
        self.assertEqual(capture[capture.index("-o") + 1],
                         str(self.root / "fpga/results/scenario-1/dt/run"))
        self.assertEqual(execute.call_args_list[0].kwargs["cwd"], self.root / "fpga")
        summarize.assert_not_called()

    def test_main_capture_includes_appendix_probes_and_refreshes_summary(self):
        task = next(t for t in build_plan("main", ("scenario-1",)) if t.method == "bbm")
        with patch("scripts.experiments.fpga.runner.execute") as execute, \
                patch("scripts.experiments.fpga.runner.summarize_scenario") as summarize:
            runner.execute_fpga_task(
                self.root, task, self.args(dry_run=True), last_in_scenario=True
            )

        capture, decode = [call.args[0] for call in execute.call_args_list]
        probes = capture[capture.index("--image-dir") + 2:]
        expected = {"sram_usage", "dram_usage", "buffer_throughput", "port_tx", "cell_tx"}
        expected.update(f"{signal}_{port}" for port in range(4)
                        for signal in ("voq_len", "sram_voq_len", "dram_voq_len"))
        self.assertCountEqual(probes, expected)
        self.assertIn(str(self.root / "results/evaluation/fpga/scenario-1/bbm"), decode)
        self.assertIn(str(self.root / "results/appendix/fpga-supplement/scenario-1/bbm"), decode)
        summarize.assert_called_once_with(self.root, "scenario-1", dry_run=True)

    def test_crosscheck_keeps_its_separate_capture_directory(self):
        task = FPGATask("crosscheck", "scenario-2", "bbm")
        with patch("scripts.experiments.fpga.runner.execute") as execute, \
                patch("scripts.experiments.fpga.runner.summarize_scenario") as summarize:
            runner.execute_fpga_task(self.root, task, self.args(dry_run=True), last_in_scenario=True)
        capture = execute.call_args_list[0].args[0]
        self.assertEqual(capture[capture.index("-o") + 1],
                         str(self.root / "fpga/results/crosscheck/bbm/run"))
        self.assertNotIn("port_tx", capture)
        summarize.assert_not_called()


class ScenarioSummaryTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def _write_inputs(self, scenario):
        from scripts.experiments.fpga.summary import _missing_port_inputs

        expected = _missing_port_inputs(self.root, scenario)
        for path in expected:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fresh measurement\n")

    def test_complete_method_tables_refresh_summary_without_reading_old_tsv(self):
        from scripts.experiments.fpga import summary

        self._write_inputs("scenario-1")
        target = (self.root / "results/appendix/fpga-supplement/scenario-1"
                  / "port-utilization.tsv")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("stale or invalid summary")

        with patch("scripts.experiments.fpga.port_summary.write_port_summary") as write:
            refreshed = summary.summarize_scenario(self.root, "scenario-1")

        self.assertTrue(refreshed)
        write.assert_called_once_with(target, "scenario-1")

    def test_missing_method_tables_defer_even_when_old_summary_exists(self):
        from scripts.experiments.fpga import summary

        target = (self.root / "results/appendix/fpga-supplement/scenario-1"
                  / "port-utilization.tsv")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("stale summary")

        with patch("scripts.experiments.fpga.port_summary.write_port_summary") as write:
            refreshed = summary.summarize_scenario(self.root, "scenario-1")

        self.assertFalse(refreshed)
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
