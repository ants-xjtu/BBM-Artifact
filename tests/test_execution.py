"""Check group selection, exact native batches and partial-run recovery."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, current_thread
import unittest
from unittest.mock import patch

import plot
import run
from scripts.cases import CASES, FPGA, GROUPS, NS3_CASES
from scripts.evaluation.ns3 import themis
from scripts.execution import ns3, state
from scripts.execution.planner import MOTIVATION, Task, batches, build_plan, workload_task
from scripts.layout import ABLATION, NS3_EVALUATION, THEMIS_SWEEP


class ExecutionTests(unittest.TestCase):
    def test_plan_matches_paper_points_and_group_order(self):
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

    @staticmethod
    def platform_plan(case, *options, dry_run=False):
        # Parse the real CLI even in checkouts without the simulator submodule.
        with patch("sys.argv", ["run.py", "--case", case, *options, "--dry-run"]):
            args, tasks = run.arguments()
        args.dry_run = dry_run
        return tasks, args

    def test_platform_queues_overlap_and_preserve_their_own_order(self):
        for case in ("main", "all", "crosscheck"):
            for options in ((), ("--process-only",)):
                with self.subTest(case=case, options=options):
                    self.check_overlap(*self.platform_plan(case, *options))

    def check_overlap(self, tasks, args):
        started, finished = Event(), Event()
        ns3_steps, fpga_steps = [], []
        expected_fpga = [] if args.case == "crosscheck" else [tuple(FPGA)]
        if args.case != "main":
            expected_fpga.append(("scenario-2",))

        def step(stage, task):
            ns3_steps.append((stage, task))
            if len(ns3_steps) == 1:
                # The FPGA queue can finish, including its independent comparison,
                # while the first ns-3 task is still running.
                started.set()
                self.assertTrue(finished.wait(5), "FPGA queue blocked behind ns-3")
            return 0

        def capture(root, cases, **kwargs):
            self.assertTrue(started.wait(5), "ns-3 queue blocked behind FPGA")
            self.assertEqual(kwargs["process_only"], args.process_only)
            self.assertEqual(kwargs.get("crosscheck", False), cases == ("scenario-2",))
            if cases == ("scenario-2",):
                self.assertEqual(kwargs["methods"], ("bbm", "dt"))
            fpga_steps.append(cases)
            if len(fpga_steps) == len(expected_fpga):
                finished.set()

        with redirect_stdout(StringIO()), patch.object(run.runner, "run_fpga", capture), \
                patch.object(ns3, "simulate", lambda _, task, *a, **kw: step("run", task)), \
                patch.object(run, "summarize", lambda task, _: step("summary", task)):
            run.run_plan(tasks, args)

        stages = ("summary",) if args.process_only else ("run", "summary")
        self.assertEqual(ns3_steps, [(stage, t) for t in tasks if t.platform == "ns3" for stage in stages])
        self.assertEqual(fpga_steps, expected_fpga)

    def test_single_platform_serial_override_and_previews_run_without_workers(self):
        main = ["ns3-main"] * 3
        sweep = ["themis-sweep"] * 3
        for case, options, dry_run, expected in (
            ("ns3-main", (), False, main),
            ("fpga", (), False, ["fpga"]),
            ("all", ("--serial-platforms",), False, main + ["fpga"] + sweep + ["crosscheck", "pair"]),
            ("all", (), True, main + sweep + ["crosscheck", "fpga", "pair"]),
        ):
            with self.subTest(case=case, options=options, dry_run=dry_run):
                tasks, args = self.platform_plan(case, *options, dry_run=dry_run)
                calls = []
                thread = current_thread()

                def record(step):
                    self.assertIs(current_thread(), thread)
                    calls.append(step)

                with redirect_stdout(StringIO()), patch.object(ns3, "simulate", return_value=0), \
                        patch.object(run, "summarize", lambda task, _: record(task.group)), \
                        patch.object(run.runner, "run_fpga", lambda *a, **kw:
                                     record("pair" if kw.get("crosscheck") else "fpga")):
                    run.run_plan(tasks, args)
                self.assertEqual(calls, expected)

    def test_either_platform_failure_stops_new_work_and_joins_active_work(self):
        for failed in ("ns3", "fpga"):
            with self.subTest(failed=failed):
                started, finished = Event(), Event()
                calls = []

                def work(platform, stop):
                    calls.append(platform)
                    if platform == failed:
                        self.assertTrue(started.wait(5))
                        raise ValueError(f"{failed} failed")
                    started.set()
                    if stop.wait(5):
                        finished.set()
                    return 0

                with redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
                        patch.object(ns3, "simulate", lambda *a, stop: work("ns3", stop)), \
                        patch.object(run.runner, "run_fpga", lambda *a, stop, **kw: work("fpga", stop)), \
                        patch.object(run, "summarize") as summarize, \
                        self.assertRaisesRegex(ValueError, f"{failed} failed"):
                    run.run_plan(*self.platform_plan("all"))
                self.assertTrue(finished.is_set())
                self.assertCountEqual(calls, ["ns3", "fpga"])
                summarize.assert_not_called()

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
                table = Path("across-load/bm-summary.csv")
                dest = command[-1] / table
                dest.parent.mkdir(parents=True)
                with (source / table).open() as src, dest.open("w") as out:
                    reader = csv.DictReader(src)
                    writer = csv.DictWriter(out, [*reader.fieldnames, "worst_port_sram_hit_rate"])
                    writer.writeheader()
                    for row in reader:
                        if row["bm"] in methods:
                            writer.writerow(dict(row, worst_port_sram_hit_rate="0.25"))
                detail = command[-1] / "by-load/50G-20%/voq-hit-rate-summary.csv"
                detail.parent.mkdir(parents=True)
                detail.write_text("unused")

            with patch.object(run, "execute", native), redirect_stdout(StringIO()):
                run.summarize(sweep, args)
                self.assertFalse((run.RESULTS / NS3_EVALUATION).exists())
                appendix = run.RESULTS / THEMIS_SWEEP / scene / "bm-summary.csv"
                self.assertEqual(list((run.RESULTS / THEMIS_SWEEP).rglob("*.csv")), [appendix])
                with appendix.open() as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual({r["bm"] for r in rows}, set(sweep.methods))
                self.assertEqual({r["worst_port_sram_hit_rate"] for r in rows}, {"0.25"})
                saved = appendix.read_bytes()
                run.summarize(main, args)
                self.assertEqual(saved, appendix.read_bytes())
                output = run.RESULTS / NS3_EVALUATION / scene / "bm-summary.csv"
                ablation = run.RESULTS / ABLATION / scene / "bm-summary.csv"
                self.assertEqual(len(output.read_text().splitlines()), 57)
                self.assertEqual(len(ablation.read_text().splitlines()), 33)
                expected = run.ROOT / "paper/data" / ABLATION / scene / "bm-summary.csv"
                with expected.open() as src, ablation.open() as actual:
                    self.assertEqual(list(csv.DictReader(actual)),
                                     [dict(r, worst_port_sram_hit_rate="0.25") for r in csv.DictReader(src)])
                self.assertEqual(len(saved.splitlines()), 105)
                self.assertCountEqual((run.RESULTS / "evaluation").rglob("*.csv"), [output, ablation])
                self.assertFalse((output.parent / "by-load").exists())
                self.assertFalse((output.parent / "across-load").exists())
                original = output.read_bytes()
                original_ablation = ablation.read_bytes()
                run.summarize(sweep, args)
                self.assertEqual(original, output.read_bytes())
                self.assertEqual(original_ablation, ablation.read_bytes())
