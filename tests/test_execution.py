"""Check group selection, exact native batches and partial-run recovery."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import current_thread
import unittest
from unittest.mock import patch

import plot
import run
from scripts.cases import CASES, FPGA, GROUPS, NS3_CASES
from scripts.evaluation.ns3 import themis
from scripts.execution import ns3, state
from scripts.execution.planner import MOTIVATION, Task, batches, build_plan, workload_task
from scripts.layout import NS3_EVALUATION, THEMIS_SWEEP


class ExecutionTests(unittest.TestCase):
    def test_plan_matches_paper_points_and_serial_order(self):
        plan = build_plan("all", CASES)
        self.assertEqual([t.group for t in plan], ["ns3-main"] * 3 + ["fpga"] * 15
                         + ["themis-sweep"] * 3 + ["crosscheck"] * 2)
        self.assertEqual([t.scenario for t in plan[:3]], ["mawi-trace", "sndlib", "leaf-spine-ai"])
        self.assertEqual([set(t.grid()) for t in plan[-2:]], [{("bbm", None), ("dt", None)}] * 2)
        self.assertEqual(plan[-2].scenario, MOTIVATION)
        self.assertEqual(plan[-1].scenario, "scenario-2")
        for main, sweep, counts in zip(plan[:3], plan[18:21], [(56, 104, 96)] * 2 + [(20, 52, 48)]):
            workload = main.scenario
            self.assertEqual(workload, sweep.scenario)
            a, b = set(main.grid()), set(sweep.grid())
            self.assertEqual((len(a), len(b), len(b - a)), counts)
            self.assertEqual({bm for bm, _ in a & b}, {"themis-sbm-o8-i0p25"})
            ai = workload == "leaf-spine-ai"
            table = "ai-workload-summary.csv" if ai else "across-load/bm-summary.csv"
            with (run.ROOT / "paper/data" / NS3_EVALUATION / workload / table).open() as stream:
                points = {(row["bm"], float(row["message_size_mb" if ai else "load_percent"]))
                          for row in csv.DictReader(stream)}
            self.assertEqual(a | b, points)
        self.assertEqual(len({(t.scenario, m) for t in plan if t.platform == "fpga"
                              for m in t.methods}), 15)

    def test_standalone_and_combined_sweep(self):
        args = argparse.Namespace(force=True, dry_run=True, jobs=7)
        for scene in NS3_CASES:
            main, sweep = build_plan(scene, (scene,))
            planned = set()
            with patch.object(ns3, "execute") as execute:
                ns3.simulate(run.ROOT / "ns3", sweep, args, set())
                ns3.simulate(run.ROOT / "ns3", main, args, planned)
                ns3.simulate(run.ROOT / "ns3", sweep, args, planned)
            self.assertEqual(execute.call_count, 3)
            for call, expected in zip(execute.call_args_list, (set(themis.METHODS), set(main.methods),
                                                               set(themis.METHODS) - set(main.methods))):
                command = call.args[1]
                flag = next(x for x in ("--bms", "--baseline-bm", "--themis-varients-bm") if x in command)
                self.assertEqual(set(command[command.index(flag) + 1].split()), expected)
                parallel = "--max-parallel" if scene == "leaf-spine-ai" else "--parallel"
                self.assertEqual(command[command.index(parallel) + 1], 7)
                self.assertNotIn("--enable-ablation", command)

    def test_irregular_resumption_never_creates_extra_combinations(self):
        for scene in NS3_CASES:
            task = workload_task("ns3-main", scene)
            a, b, c, d = task.points[:4]
            pending = {("bbm", a), ("bbm", c), ("bbm", d), ("dt", b), ("dt", c),
                       ("occamy", a), ("occamy", c), ("occamy", d)}
            jobs = list(batches(task, pending))
            self.assertCountEqual([pair for batch in jobs for pair in batch.grid()], pending)
            self.assertEqual(len(jobs), 3 if scene == "mawi-trace" else 2)
            if scene == "mawi-trace":
                for batch in jobs:
                    self.assertEqual(tuple(range(batch.points[0], batch.points[-1] + 1, 10)), batch.points)

    def test_mixed_plans_run_serially_in_preview_order(self):
        thread = current_thread()
        for case in ("main", "all", "crosscheck"):
            for process_only, dry_run in ((False, False), (True, False), (False, True)):
                with self.subTest(case=case, process_only=process_only, dry_run=dry_run):
                    tasks = build_plan(case, GROUPS.get(case, (case,)))
                    args = argparse.Namespace(case=case, process_only=process_only, dry_run=dry_run,
                                              method=None, force=False, jobs=24, fpga_images="prebuild")
                    calls = []

                    def record(step):
                        self.assertIs(current_thread(), thread)
                        calls.append(step)
                        return 0

                    def capture(root, cases, **kwargs):
                        self.assertEqual(kwargs["process_only"], process_only)
                        self.assertEqual(kwargs["dry_run"], dry_run)
                        record(cases)

                    with redirect_stdout(StringIO()), patch.object(run.runner, "run_fpga", capture), \
                            patch.object(run.runner, "publish_crosscheck", lambda *_: record("reuse")), \
                            patch.object(ns3, "simulate", lambda _, task, *a: record(("run", task))), \
                            patch.object(run, "summarize", lambda task, _: record(("summary", task))):
                        run.run_plan(tasks, args)

                    expected = []
                    for task in tasks:
                        if task.platform == "ns3":
                            if not process_only:
                                expected.append(("run", task))
                            expected.append(("summary", task))
                        elif task.group == "crosscheck":
                            expected.append("reuse" if case == "all" else ("scenario-2",))
                        elif tuple(FPGA) not in expected:
                            expected.append(tuple(FPGA))
                    self.assertEqual(calls, expected)

    def test_ns3_failure_prevents_fpga_dispatch(self):
        args = argparse.Namespace(case="main", dry_run=False, process_only=False)
        with patch.object(ns3, "simulate", side_effect=ValueError("failed simulation")), \
                patch.object(run.runner, "run_fpga") as capture, self.assertRaisesRegex(ValueError, "failed"):
            run.run_plan(build_plan("main", GROUPS["main"]), args)
        capture.assert_not_called()

    def test_retry_after_one_failed_point_keeps_success_and_restores_old_data(self):
        task = Task("crosscheck", MOTIVATION, ("bbm", "dt"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = ns3.raw_directory(root, MOTIVATION, "dt", None)
            old.mkdir(parents=True)
            (old / "old").write_text("previous")
            good = old.parent / "bbm"

            def partial(*_):
                self.assertFalse(old.exists())
                old.mkdir()
                good.mkdir()
                (good / "new").write_text("done")
                raise subprocess.CalledProcessError(1, "native")

            def check(directory, *_):
                if not (directory / "new").exists():
                    raise ValueError("incomplete")
                (directory / state.MARKER).touch()

            with patch.object(ns3, "execute", partial), patch.object(state, "record", check):
                with self.assertRaises(subprocess.CalledProcessError):
                    ns3.run_batch(root, task, ["native"])
            self.assertEqual((old / "old").read_text(), "previous")
            self.assertTrue((good / state.MARKER).exists())
            args = argparse.Namespace(force=False, dry_run=False, jobs=4)
            with patch.object(state, "reusable", return_value=True), patch.object(ns3, "run_batch") as retry:
                ns3.simulate(root, task, args, set())
                self.assertEqual(retry.call_args.args[1].methods, ("dt",))
                args.force = True
                ns3.simulate(root, task, args, set())
                self.assertEqual(retry.call_args.args[1].methods, ("bbm", "dt"))

    def test_plot_group_selection_and_workload_compatibility(self):
        for group, count in (("main", 30), ("fpga", 32), ("ns3-main", 8),
                             ("themis-sweep", 16), ("all", 64)):
            outputs = plot.panel_outputs(GROUPS[group], Path("figures"), "quick-start", case=group)
            self.assertEqual(len(outputs), count)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = run.ROOT / "paper/data"
            for group, section in (("ns3-main", NS3_EVALUATION), ("themis-sweep", THEMIS_SWEEP)):
                local = root / group
                (local / section).parent.mkdir(parents=True)
                (local / section).symlink_to(data / section)
                # In main-only mode the ablation reader can use the combined legacy table.
                with patch.object(plot.plotter(section / "sndlib" if group == "ns3-main" else section),
                                  "render") as render, patch.object(plot.plotter(plot.ABLATION), "render"):
                    plot.plot_scenarios(("sndlib",), local, root, case=group)
                    render.assert_called_once()
            self.assertEqual(len(plot.panel_outputs(("sndlib",), root, "reproduce")), 8)

    def test_crosscheck_platform_selection_and_group_workload(self):
        for flags, expected in [
            (["crosscheck", "--platform", "ns3"], ["ns3"]),
            (["crosscheck", "--platform", "fpga"], ["fpga"]),
            (["crosscheck"], ["ns3", "fpga"]),
            (["ns3-main", "--workload", "sndlib"], ["ns3"]),
            (["sndlib"], ["ns3", "ns3"]),
            (["fpga"], ["fpga"] * 15),
        ]:
            with patch("sys.argv", ["run.py", "--case", *flags, "--dry-run"]):
                _, tasks = run.arguments()
            self.assertEqual([t.platform for t in tasks], expected)

    def test_invalid_combinations_fail_before_dispatch(self):
        for flags in (["main", "--workload", "sndlib"], ["sndlib", "--platform", "ns3"],
                      ["fpga", "--method", "dt"], ["crosscheck", "--platform", "fpga", "-j", "2"],
                      ["ns3-main", "--force", "--process-only"], ["all", "--case", "fpga"]):
            with self.subTest(flags=flags), patch("sys.argv", ["run.py", "--case", *flags]), \
                    redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                run.arguments()
            self.assertEqual(error.exception.code, 2)

    def test_filtered_plot_cli(self):
        with patch("sys.argv", ["plot.py", "--case", "themis-sweep", "--workload", "sndlib",
                                "--quick-start"]), patch.object(plot, "publish") as publish:
            plot.main()
            self.assertEqual(publish.call_args.args[0], ("sndlib",))
            self.assertEqual(publish.call_args.kwargs, {"case": "themis-sweep"})

    def test_main_and_sweep_summaries_are_isolated(self):
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            args = argparse.Namespace(dry_run=False, jobs=2)
            scene = "sndlib"
            main, sweep = build_plan(scene, (scene,))
            real = run.execute

            def native(command, dry_run):
                if command[1].name != "process_backbone_summary_data.py":
                    return real(command, dry_run)
                methods = command[command.index("--bm") + 1:-2]
                source = run.ROOT / "paper/data" / NS3_EVALUATION / scene
                for table in source.rglob("*.csv"):
                    dest = command[-1] / table.relative_to(source)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with table.open() as src, dest.open("w") as out:
                        reader = csv.DictReader(src)
                        writer = csv.DictWriter(out, reader.fieldnames)
                        writer.writeheader()
                        writer.writerows(r for r in reader if r["bm"] in methods)

            with patch.object(run, "execute", native), redirect_stdout(StringIO()):
                run.summarize(sweep, args)
                self.assertFalse((run.RESULTS / NS3_EVALUATION).exists())
                appendix = run.RESULTS / THEMIS_SWEEP / scene / "across-load/bm-summary.csv"
                saved = appendix.read_bytes()
                run.summarize(main, args)
                self.assertEqual(saved, appendix.read_bytes())
                output = run.RESULTS / NS3_EVALUATION / scene / "across-load/bm-summary.csv"
                self.assertEqual(len(output.read_text().splitlines()), 57)
                self.assertEqual(len(saved.splitlines()), 105)
                self.assertEqual(len((run.RESULTS / "evaluation/ablation/sndlib/bm-summary.csv")
                                     .read_text().splitlines()), 33)
                original = output.read_bytes()
                run.summarize(sweep, args)
                self.assertEqual(original, output.read_bytes())
