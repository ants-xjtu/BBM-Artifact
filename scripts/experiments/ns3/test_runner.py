from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.experiments.ns3 import config, runner, summary


ROOT = Path("/artifact")
NS3 = ROOT / "ns3"


class NS3ConfigTest(unittest.TestCase):
    def test_methods_for_main_and_themis_sweep(self):
        self.assertEqual(config.MOTIVATION, "star-sim-motivation-02")
        self.assertEqual(config.methods_for("ns3-main", "sndlib"),
                         ("bbm", "dt", config.SELECTED_THEMIS, "occamy", "pushout",
                          "bbm-bandwidth-agnostic", "dt-spill"))
        self.assertEqual(config.methods_for("ns3-main", "leaf-spine-ai"),
                         tuple(key for key, _ in config.AI_METHODS))
        self.assertEqual(config.methods_for("themis-sweep", "mawi-trace"),
                         config.THEMIS_METHODS)
        with self.assertRaises(ValueError):
            config.methods_for("ns3-main", "unknown")


class NS3CommandTest(unittest.TestCase):
    def test_main_backbone_invocation_uses_native_full_grid_defaults(self):
        task = SimpleNamespace(group="ns3-main", workload="sndlib", methods=("bbm", "dt"))
        command = runner.simulation_command(NS3, task, 9)
        self.assertEqual(command[:4], ["./run-star-sim-backbone-traffic-matrix.sh",
                                      "--run-root", NS3 / "results/star-sim-backbone/sndlib-traffic-matrix",
                                      "--parallel"])
        self.assertEqual(command[4:], [9, "--baseline-bm", "bbm dt", "--precomputed-matrix-dir",
                                      NS3 / "examples/hybrid-buffer/star-sim-backbone-tests/workload-archive/sndlib",
                                      "--force-rerun"])
        self.assertNotIn("--loads", command)

    def test_themis_sweep_uses_native_variant_option_without_baseline(self):
        task = SimpleNamespace(group="themis-sweep", workload="mawi-trace", methods=("themis",))
        command = runner.simulation_command(NS3, task, 3)
        self.assertEqual(command[0], "./run-star-sim-backbone-pcap-trace.sh")
        self.assertIn("--enable-themis-varients", command)
        self.assertEqual(command[command.index("--themis-varients-bm") + 1], "themis")
        self.assertNotIn("--baseline-bm", command)
        self.assertEqual(command[command.index("--skip-generate") + 1], "1")
        self.assertIn("--force-rerun", command)
        self.assertNotIn("--start-load-percent", command)
        self.assertNotIn("--end-load-percent", command)

    def test_ai_invocation_uses_native_size_defaults(self):
        task = SimpleNamespace(group="ns3-main", workload="leaf-spine-ai", methods=("bbm",))
        command = runner.simulation_command(NS3, task, 2)
        self.assertEqual(command, ["./run-leaf-spine-ai-workload-8x16x8-400g.sh",
                                   "--bms", "bbm", "--max-parallel", 2])
        self.assertNotIn("--message-size-mb", command)

    def test_ai_summary_selects_all_configured_sizes_and_methods(self):
        task = SimpleNamespace(group="ns3-main", workload="leaf-spine-ai", methods=("bbm", "dt"))
        command = summary.summary_command(NS3, task, 4, ROOT / "results/evaluation/ns3/leaf-spine-ai")
        self.assertIn("--scenario-regex", command)
        self.assertEqual(command[command.index("--bm") + 1:],
                         ["bbm", "dt", "--output-dir", ROOT / "results/evaluation/ns3/leaf-spine-ai"])
        regex = command[command.index("--scenario-regex") + 1]
        self.assertIn("32|64|128|256", regex)

    def test_environment_clears_ai_overrides_without_resume_metadata(self):
        overrides = {key: "inherited" for key in runner._CLEAR_ENV}
        with patch.dict(os.environ, overrides, clear=True):
            env = runner.simulation_environment()
        for key in runner._CLEAR_ENV:
            self.assertNotIn(key, env)
        self.assertNotIn("BBM_ARTIFACT_COMMAND", env)

    def test_execute_runs_one_simulation_then_one_summary(self):
        task = SimpleNamespace(group="ns3-main", workload="sndlib", methods=("bbm", "dt"))
        args = SimpleNamespace(dry_run=True, jobs=5)
        with patch.object(runner, "execute") as execute, \
             patch.object(summary, "summarize_task") as summarize:
            runner.execute_ns3_task(ROOT, task, args)
        execute.assert_called_once()
        self.assertEqual(execute.call_args.kwargs["cwd"], NS3)
        self.assertTrue(execute.call_args.kwargs["dry_run"])
        for key in runner._CLEAR_ENV:
            self.assertNotIn(key, execute.call_args.kwargs["env"])
        self.assertNotIn("BBM_ARTIFACT_COMMAND", execute.call_args.kwargs["env"])
        summarize.assert_called_once_with(ROOT, task, args)

    def test_summary_paths_are_relative_to_repository_results_directory(self):
        task = SimpleNamespace(group="ns3-main", workload="sndlib", methods=("bbm",))
        args = SimpleNamespace(dry_run=True, jobs=5)
        with patch.object(summary, "execute") as execute:
            summary.summarize_task(ROOT, task, args)
        command = execute.call_args.args[0]
        self.assertEqual(command[-1], ROOT / "results/evaluation/ns3/sndlib")


if __name__ == "__main__":
    unittest.main()
