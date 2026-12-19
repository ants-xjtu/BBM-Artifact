"""Check which paper settings must override the native ns-3 runners."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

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

    def test_summaries_select_the_native_runs_and_write_to_the_requested_directory(self):
        output = Path("/artifact/results/selected")
        for group in ("ns3-main", "themis-sweep"):
            for scene in ("leaf-spine-ai", "mawi-trace", "sndlib"):
                with self.subTest(group=group, scene=scene):
                    task = workload_task(group, scene)
                    cmd = ns3.summary_command(self.root, task, 8, output)
                    self.assertEqual(cmd[-2:], ["--output-dir", output])
                    self.assertEqual(cmd[cmd.index("--bm") + 1:-2], list(task.methods))
                    source = ns3.raw_root(self.root, scene)
                    if scene == "leaf-spine-ai":
                        self.assertEqual(cmd[2:5], [source, "--workers", 8])
                        topology = cmd[cmd.index("--topology-regex") + 1]
                        scenario = cmd[cmd.index("--scenario-regex") + 1]
                        for size in task.points:
                            path = ns3.raw_directory(self.root, scene, "bbm", size)
                            self.assertRegex(path.parent.parent.name, topology)
                            self.assertRegex(path.parent.name, scenario)
                        self.assertNotRegex("8x16x8-400g-extra", topology)
                        self.assertNotRegex("alltoallv-leaf-balanced64-skew08-msg512mb", scenario)
                    else:
                        self.assertEqual(cmd[2:6], ["--results-root", source, "--parallel", 8])
                        self.assertIn("--summary-only", cmd)
                        self.assertNotIn("--port-count", cmd)
                        self.assertEqual("--segment-us" in cmd, scene == "mawi-trace")
                        self.assertEqual("--link-gbps" in cmd, scene == "mawi-trace")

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
                    cmd = ns3.simulation(self.root, task, 24)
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
                    source = "--precomputed-matrix-dir" if scene == "sndlib" else "--trace-root"
                    expected.add(source)
                    archive = self.root / "examples/hybrid-buffer/star-sim-backbone-tests/workload-archive"
                    self.assertEqual(cmd[cmd.index(source) + 1], archive / scene)
                    if scene == "mawi-trace":
                        expected.add("--skip-generate")
                        self.assertEqual(cmd[cmd.index("--skip-generate") + 1], "1")
                    self.assertEqual(flags, expected)

    @unittest.skipUnless(Path("ns3/run-star-sim-backbone-pcap-trace.sh").is_file(),
                         "Requires the pinned ns-3 submodule")
    def test_backbone_inputs_cover_every_load(self):
        inputs = Path("ns3/examples/hybrid-buffer/star-sim-backbone-tests/workload-archive")
        traces = inputs / "mawi-trace/50G-400us-400us/prefix-ecmp-8way-timeslice-400us"
        for load in workload_task("ns3-main", "sndlib").points:
            with self.subTest(load=load):
                matrix = inputs / "sndlib" / f"50G-{load}%" / "matrix.txt"
                self.assertGreater(matrix.stat().st_size, 0)
                files = (traces / f"{load}%").glob("trace-*.csv")
                self.assertEqual({p.name for p in files if p.stat().st_size},
                                 {f"trace-{port:02d}.csv" for port in range(128)})

    @unittest.skipUnless(Path("ns3/run-star-sim-backbone-traffic-matrix.sh").is_file(),
                         "Requires the pinned ns-3 scripts")
    def test_precomputed_matrices_need_no_xml_or_conversion(self):
        root = Path("ns3").resolve()
        task = workload_task("ns3-main", "sndlib")
        cmd = ns3.simulation(root, task, 1)
        with TemporaryDirectory() as tmp:
            cmd[cmd.index("--run-root") + 1] = Path(tmp)
            ns3.execute(root, [*cmd, "--prepare-only", "1"], False)
            runs = Path(tmp).joinpath(*ns3.BACKBONE_PATHS["sndlib"].parts[1:], "data/runs")
            self.assertEqual((runs / "selected-xml-files.txt").read_text(), "")
            selected = (runs / "selected-epochs-by-load.tsv").read_text().splitlines()[1:]
            archive = root / "examples/hybrid-buffer/star-sim-backbone-tests/workload-archive/sndlib"
            self.assertEqual([line.split("\t")[-1] for line in selected],
                             [str(archive / f"50G-{p}%/matrix.txt") for p in task.points])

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
