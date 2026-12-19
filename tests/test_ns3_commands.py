"""Check which paper settings must override the native ns-3 runners."""

import os
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run
from scripts.execution import ns3, state
from scripts.execution.planner import Task, workload_task


class NativeCommandTests(unittest.TestCase):
    root = Path("/artifact/ns3")

    def test_fpga_failure_stops_before_next_native_batch(self):
        # The two disjoint MAWI loads need separate native invocations.
        task = Task("ns3-main", "mawi-trace", ("bbm",), (20, 40))
        args = SimpleNamespace(force=True, dry_run=False, jobs=24)
        stop = Event()
        planned = set()
        with patch.object(ns3, "run_batch", side_effect=lambda *_: stop.set()) as dispatch:
            count = ns3.simulate(self.root, task, args, planned, stop=stop)
        self.assertEqual(count, 1)
        dispatch.assert_called_once()
        self.assertNotIn(("mawi-trace", "bbm", 40), planned)

    def test_summaries_only_override_the_required_parameters(self):
        for scene in ("leaf-spine-ai", "mawi-trace", "sndlib"):
            cmd = run.processing(scene, 8, methods=("bbm", "dt"), source=Path("staged"))
            flags = {arg for arg in cmd if str(arg).startswith("--")}
            expected = {"--output-dir", "--workers"} if scene == "leaf-spine-ai" else {
                "--output-dir", "--results-root", "--bm", "--parallel"}
            if scene == "mawi-trace":
                expected.update(("--segment-us", "--link-gbps", "--port-count"))
            self.assertEqual(flags, expected)

    @unittest.skipUnless(Path("ns3/run-leaf-spine-ai-workload-8x16x8-400g.sh").is_file(),
                         "Requires the pinned ns-3 scripts")
    def test_cached_default_grid_survives_removal_of_explicit_ai_defaults(self):
        root = Path("ns3")
        scene = "leaf-spine-ai"
        before = (f"./{state.PROGRAMS[scene][0]}", "--workloads", "alltoallv", "--group-mode",
                  "leaf-balanced64", "--message-size-mb", "32", "--alltoallv-skew", "0.8",
                  "--bms", "bbm", "--num-rounds", "1", "--bm-profile-labels", "0",
                  "--enable-tracing", "0", "--max-parallel", "1")
        script = root / state.PROGRAMS[scene][0]
        with patch.object(state, "_inputs", return_value=[script]):
            original = state.signature(root, scene, "bbm", 32, before)
            self.assertEqual(ns3.point_signature(root, scene, "bbm", 32), original)
            other = (*before[:-3], "1", "--max-parallel", "1")
            self.assertNotEqual(state.signature(root, scene, "bbm", 32, other), original)
            with patch.object(state, "_hash", return_value="changed"):
                self.assertNotEqual(ns3.point_signature(root, scene, "bbm", 32),
                                    state.signature(root, scene, "bbm", 32, before))

    def test_full_workloads_use_native_grids_and_preserve_output_paths(self):
        for group in ("ns3-main", "themis-sweep"):
            for scene in ("mawi-trace", "sndlib", "leaf-spine-ai"):
                with self.subTest(group=group, scene=scene):
                    task = workload_task(group, scene)
                    cmd = ns3.simulation(self.root, task, 24, "input-id")
                    flags = {arg for arg in cmd if str(arg).startswith("--")}
                    if scene == "leaf-spine-ai":
                        self.assertEqual(flags, {"--bms", "--max-parallel"})
                        continue
                    folder = "mawi-trace" if scene == "mawi-trace" else "sndlib-traffic-matrix"
                    self.assertEqual(cmd[cmd.index("--run-root") + 1],
                                     self.root / "results/star-sim-backbone" / folder)
                    expected = {"--run-root", "--parallel"}
                    if group == "themis-sweep":
                        expected.update(("--enable-themis-varients", "--themis-varients-bm"))
                    else:
                        expected.add("--baseline-bm")
                    if scene == "sndlib":
                        expected.update(("--epoch-xml", "--matrix-prepare-parallel", "--matrix-base"))
                        self.assertEqual(cmd[cmd.index("--epoch-xml") + 1].name,
                                         "demandMatrix_1min_20120901-0000_brain.xml")
                        self.assertEqual(cmd[cmd.index("--matrix-base") + 1].name, "input-id")
                    self.assertEqual(flags, expected)

    def test_resume_overrides_only_missing_points_or_changed_range_limits(self):
        for scene, points, overrides in (
            ("leaf-spine-ai", (32, 256), ["--message-size-mb", "32 256"]),
            ("sndlib", (20, 60, 90), ["--loads", "20 60 90"]),
            ("mawi-trace", (20, 30), ["--end-load-percent", 30]),
            ("mawi-trace", (80, 90), ["--start-load-percent", 80]),
            ("mawi-trace", (50,), ["--start-load-percent", 50, "--end-load-percent", 50]),
        ):
            with self.subTest(scene=scene, points=points):
                full = workload_task("ns3-main", scene)
                partial = Task(full.group, scene, full.methods, points)
                self.assertEqual(ns3.simulation(self.root, partial, 7),
                                 ns3.simulation(self.root, full, 7) + overrides)

    def test_ai_defaults_are_protected_from_environment_overrides(self):
        task = workload_task("ns3-main", "leaf-spine-ai")
        overrides = dict.fromkeys(("LEAF_BMS", "SPINE_BMS", "GROUP_MODE", "GROUP_MODE_LIST",
                                   "WORKLOADS", "MESSAGE_SIZE_MB", "NUM_ROUNDS", "ALLTOALLV_SKEW",
                                   "ENABLE_TRACING", "BM_PROFILE_LABELS"), "override")
        with patch.dict(os.environ, overrides, RDMA_WINDOW_BDPS="3"), \
                patch.object(ns3.subprocess, "run") as run:
            ns3.execute(self.root, ns3.simulation(self.root, task, 7), False)
        env = run.call_args.kwargs["env"]
        self.assertTrue(overrides.keys().isdisjoint(env))
        self.assertEqual(env["RDMA_WINDOW_BDPS"], "3")


if __name__ == "__main__":
    unittest.main()
