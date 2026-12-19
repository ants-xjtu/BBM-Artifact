"""Check that the CLI, paper README and local result paths agree."""

from collections import Counter
import csv
from pathlib import Path
import re
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import call, patch

import plot
import run
from scripts import layout
from scripts.cases import BACKBONE, FPGA, NS3_CASES
from scripts.evaluation.ablation.summarize import METHODS as ABLATION_METHODS
from scripts.evaluation.ns3 import backbone
from scripts.execution.planner import workload_task


ARCHIVE = plot.ROOT / "paper/data"
PAPER_GUIDE = (plot.ROOT / "paper/README.md").read_text(encoding="utf-8")


class LayoutTests(unittest.TestCase):
    def test_panel_scripts_mirror_result_directories(self):
        directories = {Path(path) for path in re.findall(r"\(\.\./scripts/([^)]+)/plot\.py\)", PAPER_GUIDE)}
        expected = {section / f"scenario-{n}" for section in layout.FPGA_SECTIONS for n in range(1, 5)}
        expected.update(layout.NS3_EVALUATION / name for name in NS3_CASES)
        expected.update((layout.ABLATION, layout.CROSSCHECK, layout.THEMIS_SWEEP))
        self.assertEqual(directories, expected)
        for directory in directories:
            with self.subTest(directory=directory):
                self.assertTrue((plot.ROOT / "results" / directory).is_dir())
                self.assertTrue((plot.ROOT / "figures" / directory).is_dir())
                self.assertTrue(callable(plot.plotter(directory).render))

    def test_paper_guide_matches_each_case_and_reference_pdf(self):
        figures = plot.ROOT / "figures"
        references = []
        for scene in plot.PLOT_CASES:
            with self.subTest(scene=scene):
                row, = (line for line in PAPER_GUIDE.splitlines() if line.startswith(f"| `{scene}` |"))
                links = re.findall(r"\[(\d+)\(([a-z])\)\]\(\.\./figures/([^)]+)\)", row)
                documented = []
                for number, panel, path in links:
                    reference = Path(path)
                    name = f"fig{int(number):02d}{panel}.pdf"
                    self.assertEqual(reference.name, "reference-" + name)
                    self.assertTrue((ARCHIVE / reference.parent).is_dir(), reference)
                    references.append(reference)
                    documented.append(reference.with_name("quick-start-" + name))
                outputs = plot.panel_outputs((scene,), Path("."), "quick-start")
                self.assertCountEqual(documented, outputs.values())

        self.assertCountEqual(references, (pdf.relative_to(figures) for pdf in figures.rglob("reference-*.pdf")))
        self.assertEqual(Counter(p.parts[0] for p in references),
                         {"motivation": 14, "evaluation": 16, "appendix": 34})

    def test_archive_mirrors_section_layout(self):
        for case in plot.FPGA:
            with self.subTest(case=case):
                for section in layout.FPGA_SECTIONS:
                    path = layout.fpga_directory(ARCHIVE, case, section)
                    self.assertEqual(path, ARCHIVE / layout.fpga_path(section, case))
                    self.assertTrue(path.is_dir())
        for workload in NS3_CASES:
            with self.subTest(workload=workload):
                evaluation = layout.ns3_directory(ARCHIVE, workload)
                appendix = layout.ns3_directory(ARCHIVE, workload, layout.THEMIS_SWEEP)
                self.assertEqual(evaluation, ARCHIVE / layout.NS3_EVALUATION / workload)
                self.assertEqual(appendix, ARCHIVE / layout.THEMIS_SWEEP / workload)
                self.assertTrue(evaluation.is_dir())
                self.assertTrue(appendix.is_dir())
        self.assertEqual(layout.crosscheck_directory(ARCHIVE), ARCHIVE / layout.CROSSCHECK)
        self.assertTrue((ARCHIVE / layout.CROSSCHECK / "ns3").is_dir())

    def test_section_capture_precedence_and_crosscheck(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            motivation = data / "motivation/scenario-2"
            evaluation = data / "evaluation/fpga/scenario-2"
            supplement = data / "appendix/fpga-supplement/scenario-2"
            comparison = data / "appendix/crosscheck/fpga"
            (motivation / "dt").mkdir(parents=True)
            (motivation / "dt/port.csv").touch()
            self.assertEqual(layout.fpga_directory(data, "scenario-2", layout.FPGA_EVALUATION),
                             motivation)
            (evaluation / "bbm").mkdir(parents=True)
            (evaluation / "bbm/buffer-summary.csv").touch()
            supplement.mkdir(parents=True)
            (supplement / "port-utilization.tsv").touch()
            for section, path in zip(layout.FPGA_SECTIONS, (motivation, evaluation, supplement)):
                self.assertEqual(layout.fpga_directory(data, "scenario-2", section), path)
            self.assertEqual(layout.crosscheck_captures(data),
                             {"dt": motivation / "dt", "bbm": evaluation / "bbm"})
            (comparison / "dt").mkdir(parents=True)
            (comparison / "dt/port.csv").touch()
            # A partial dedicated comparison must not silently mix two experiments.
            self.assertEqual(layout.crosscheck_captures(data),
                             {"dt": comparison / "dt", "bbm": comparison / "bbm"})

    def test_scenario_directories_take_precedence_over_legacy_captures(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            for section in layout.FPGA_SECTIONS:
                legacy = data / section / "case-2"
                native = data / section / "scenario-2"
                (legacy / "dt").mkdir(parents=True)
                (legacy / "dt/port.csv").touch()
                native.mkdir(parents=True)
                self.assertEqual(layout.fpga_directory(data, "scenario-2", section), legacy)
                (native / "dt").mkdir()
                (native / "dt/port.csv").touch()
                self.assertEqual(layout.fpga_directory(data, "scenario-2", section), native)

    def test_live_crosscheck_does_not_fall_back_to_decoded_scenarios(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "results"
            case = "scenario-2"
            previous = data / "motivation" / case
            native = root / "fpga/results" / case
            (previous / "dt").mkdir(parents=True)
            (previous / "dt/port.csv").touch()
            (native / "dt/run").mkdir(parents=True)
            (native / "dt/run/probe.csv").touch()
            # Raw probes alone cannot replace previously decoded tables.
            self.assertEqual(layout.fpga_directory(data, case), previous)
            (native / "bbm").mkdir()
            for method in ("bbm", "dt"):
                (native / method / "port.csv").touch()
            for section in layout.FPGA_SECTIONS:
                self.assertEqual(layout.fpga_directory(data, case, section), native)
            dedicated = data / layout.CROSSCHECK / "fpga"
            self.assertEqual(layout.crosscheck_captures(data),
                             {"bbm": dedicated / "bbm", "dt": dedicated / "dt"})
            (dedicated.parent / "ns3").mkdir(parents=True)
            (dedicated.parent / "ns3/buffer-occupancy.csv").touch()
            with self.assertRaisesRegex(FileNotFoundError, "no FPGA inputs"):
                tuple(plot.available_cases(("crosscheck",), data))
            dedicated.mkdir()
            (dedicated / ".current").symlink_to(root / "fpga/results/.runs/scenario-2/run-old")
            with self.assertRaisesRegex(FileNotFoundError, "--case crosscheck --platform fpga"):
                layout.crosscheck_captures(data)
            self.assertEqual(tuple(plot.available_cases((case,), data)), (case,))
            # Quick-start must never borrow measurements from the FPGA checkout.
            with self.assertRaisesRegex(FileNotFoundError, "no FPGA inputs"):
                tuple(plot.available_cases((case,), root / "paper/data"))

    def test_summary_outputs_and_themis_selection(self):
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            for workload in NS3_CASES:
                with self.subTest(workload=workload):
                    evaluation = run.RESULTS / "evaluation/ns3" / workload
                    appendix = run.RESULTS / "appendix/themis-sweep" / workload
                    self.assertEqual(run.processing(workload, 2)[-2:], ["--output-dir", evaluation])
                    evaluation.parent.mkdir(parents=True, exist_ok=True)
                    evaluation.symlink_to(ARCHIVE / layout.NS3_EVALUATION / workload)
                    subprocess.run(run.themis_summary(workload), check=True)
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload), evaluation)
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload, layout.THEMIS_SWEEP),
                                     appendix)
                    tables = list(appendix.rglob("*.csv"))
                    self.assertEqual(len(tables), 9 if workload in BACKBONE else 1)
                    for table in tables:
                        relative = table.relative_to(appendix)
                        archived = ARCHIVE / layout.THEMIS_SWEEP / workload / relative
                        self.assertEqual(table.read_bytes(), archived.read_bytes(), relative)
                        with (evaluation / relative).open() as src, table.open() as dst:
                            selected = [r for r in csv.DictReader(src) if r["bm"].startswith("themis")]
                            self.assertTrue(selected)
                            self.assertEqual(list(csv.DictReader(dst)), selected)

    def test_ablation_prefers_dedicated_table_and_accepts_older_main_tables(self):
        combined = Path("across-load/bm-summary.csv")
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            for workload in BACKBONE:
                with self.subTest(workload=workload):
                    source = run.RESULTS / layout.NS3_EVALUATION / workload
                    dedicated = run.RESULTS / layout.ABLATION / workload
                    archived = ARCHIVE / layout.NS3_EVALUATION / workload
                    (source / combined).parent.mkdir(parents=True)
                    copyfile(archived / combined, source / combined)
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload, layout.ABLATION), source)
                    copyfile(archived / combined, source / "bm-summary.csv")
                    (source / combined).write_text("stale")
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload), source)
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload, layout.ABLATION), source)
                    self.assertEqual(backbone.load_loss(source), backbone.load_loss(archived))
                    self.assertEqual(backbone.load_loss(source, ABLATION_METHODS),
                                     backbone.load_loss(ARCHIVE / layout.ABLATION / workload, ABLATION_METHODS))
                    dedicated.mkdir(parents=True)
                    (dedicated / "bm-summary.csv").write_text("invalid")
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload, layout.ABLATION), dedicated)
                    # A broken dedicated export must not silently fall back to the valid main table.
                    with patch.object(plot.plotter(layout.NS3_EVALUATION / workload), "render"), \
                            self.assertRaisesRegex(ValueError, "evaluation/ablation/.*bm-summary.csv"):
                        plot.plot_scenarios((workload,), run.RESULTS, Path(tmp), case="ns3-main")

    def test_only_backbone_workloads_plot_ablation_from_dedicated_tables(self):
        with TemporaryDirectory() as tmp, patch.object(plot.plotter(layout.ABLATION), "render") as render, \
                patch.object(plot.plotter(layout.THEMIS_SWEEP), "render"):
            output = Path(tmp)
            for workload in NS3_CASES:
                with patch.object(plot.plotter(layout.NS3_EVALUATION / workload), "render"):
                    plot.plot_scenarios((workload,), ARCHIVE, output)
            self.assertEqual(render.call_args_list, [
                call(ARCHIVE / "evaluation/ablation" / workload, output, workload)
                for workload in BACKBONE
            ])

    def test_missing_ablation_point_preserves_previous_summary(self):
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            task = workload_task("ns3-main", "sndlib")
            previous = [run.RESULTS / section / "sndlib/bm-summary.csv"
                        for section in (layout.NS3_EVALUATION, layout.ABLATION)]
            for table in previous:
                table.parent.mkdir(parents=True)
                table.write_text("previous")

            def incomplete(command, dry_run):
                table = command[-1] / "across-load/bm-summary.csv"
                table.parent.mkdir(parents=True)
                rows = [f"{bm},{load},OK,0" for bm, load in task.grid() if (bm, load) != ("dt-spill", 20)]
                table.write_text("bm,load_percent,status,drop_rate\n" + "\n".join(rows))

            with patch.object(run, "execute", incomplete), self.assertRaisesRegex(ValueError, "missing dt-spill"):
                run.summarize(task, SimpleNamespace(dry_run=False, jobs=2))
            for table in previous:
                self.assertEqual(table.read_text(), "previous")

    def test_ablation_replace_failure_rolls_back_main_summary(self):
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            main = run.RESULTS / layout.NS3_EVALUATION / "sndlib/bm-summary.csv"
            ablation = run.RESULTS / layout.ABLATION / "sndlib/bm-summary.csv"
            staged = {}
            for section, target in ((layout.NS3_EVALUATION, main), (layout.ABLATION, ablation)):
                target.parent.mkdir(parents=True)
                target.write_text("previous")
                staged[section] = run.RESULTS / ".stage" / section / target.name
                staged[section].parent.mkdir(parents=True)
                staged[section].write_text("new")

            replace = Path.replace

            def fail_second(source, target):
                if source == staged[layout.ABLATION]:
                    self.assertEqual(main.read_text(), "new")
                    raise OSError("failed to replace ablation")
                return replace(source, target)

            with patch.object(Path, "replace", fail_second), self.assertRaisesRegex(OSError, "replace ablation"):
                run.publish_evaluation("sndlib", staged, False)
            self.assertEqual(main.read_text(), "previous")
            self.assertEqual(ablation.read_text(), "previous")

    def test_shared_fpga_queues(self):
        for case in ("scenario-2", "scenario-3"):
            with self.subTest(case=case):
                evaluation = ARCHIVE / layout.FPGA_EVALUATION / case / "bbm/dram_voq_len.csv"
                supplement = ARCHIVE / layout.FPGA_SUPPLEMENT / case / "bbm/dram_voq_len.csv"
                self.assertTrue(evaluation.is_file())
                self.assertTrue(supplement.is_file())
                self.assertEqual(evaluation.read_bytes(), supplement.read_bytes())

    def test_process_only_dispatches_workload_summaries_and_all_fpga_scenarios(self):
        argv = ["run.py", "--case", "all", "--process-only", "--dry-run"]
        with patch("sys.argv", argv), patch.object(run, "execute") as execute, \
                patch("scripts.fpga.runner.run_fpga") as run_fpga:
            run.main()
        commands = [args[0] for args, kwargs in execute.call_args_list]
        self.assertTrue(all(args[1] for args, kwargs in execute.call_args_list))
        self.assertEqual([cmd[1].name for cmd in commands], [
            "process_backbone_summary_data.py", "summarize.py",
            "process_backbone_summary_data.py", "summarize.py",
            "summarize_leaf_spine_ai_workload.py",
            "process_backbone_summary_data.py", "summarize.py",
            "process_backbone_summary_data.py", "summarize.py",
            "summarize_leaf_spine_ai_workload.py", "summarize.py", "summarize.py",
        ])
        for native, extract in ((commands[0], commands[1]), (commands[2], commands[3])):
            self.assertEqual(extract[1], run.ROOT / "scripts" / layout.ABLATION / "summarize.py")
            self.assertEqual(extract[2], native[-1])
        self.assertEqual([cmd[-1] for cmd in commands[6:11:2]],
                         [run.RESULTS / layout.THEMIS_SWEEP / w for w in NS3_CASES])
        self.assertEqual(commands[-1][-1], run.RESULTS / layout.CROSSCHECK / "ns3")
        shared = dict(dry_run=True, process_only=True, force=False, image_source="prebuild")
        self.assertEqual(run_fpga.call_args_list, [
            call(run.ROOT, tuple(FPGA), methods=None, scope="fpga", **shared),
            call(run.ROOT, ("scenario-2",), methods=("bbm", "dt"), crosscheck=True, **shared),
        ])

    def test_missing_voq_table_preserves_previous_sweep(self):
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            table = Path("across-load/bm-summary.csv")
            source = run.RESULTS / "evaluation/ns3/sndlib" / table
            previous = run.RESULTS / "appendix/themis-sweep/sndlib" / table
            source.parent.mkdir(parents=True)
            previous.parent.mkdir(parents=True)
            source.write_text("bm,load_label\nthemis,50G-20%\n")
            previous.write_text("previous summary\n")
            result = subprocess.run(run.themis_summary("sndlib"), capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("voq-hit-rate-summary.csv", result.stderr)
            self.assertEqual(previous.read_text(), "previous summary\n")


if __name__ == "__main__":
    unittest.main()
