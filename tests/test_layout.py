"""Check that the CLI, paper README and local result paths agree."""

from collections import Counter
import csv
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import call, patch

import plot
import run
from scripts import layout
from scripts.cases import BACKBONE, FPGA, NS3_CASES
from scripts.evaluation.ablation.summarize import METHODS as ABLATION_METHODS
from scripts.evaluation.ns3 import backbone, themis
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
                self.assertEqual(layout.fpga_directory(data, case, section), data / section / case)
            dedicated = data / layout.CROSSCHECK / "fpga"
            self.assertEqual(layout.crosscheck_captures(data),
                             {"bbm": dedicated / "bbm", "dt": dedicated / "dt"})
            (dedicated.parent / "ns3").mkdir(parents=True)
            (dedicated.parent / "ns3/buffer-occupancy.csv").touch()
            with self.assertRaisesRegex(FileNotFoundError, "no FPGA inputs"):
                tuple(plot.available_cases(("crosscheck",), data))
            dedicated.mkdir()
            (dedicated / ".current").symlink_to(root / "fpga/results/.runs/scenario-2/run-old")
            (dedicated / "bbm").mkdir()
            table = dedicated / "bbm/sram_buffer_usage.csv"
            table.symlink_to("../.current/bbm/sram_buffer_usage.csv")
            with self.assertRaisesRegex(FileNotFoundError, "--case crosscheck --platform fpga"):
                layout.crosscheck_captures(data)
            table.unlink()
            table.write_text("independent")
            self.assertEqual(layout.crosscheck_captures(data)["bbm"], table.parent)
            self.assertEqual(tuple(plot.available_cases((case,), data)), (case,))
            # Quick-start must never borrow measurements from the FPGA checkout.
            with self.assertRaisesRegex(FileNotFoundError, "no FPGA inputs"):
                tuple(plot.available_cases((case,), root / "paper/data"))

    def test_flat_sweep_precedes_legacy_tables_and_reads_port_rates_directly(self):
        sweep = plot.plotter(layout.THEMIS_SWEEP)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for workload in BACKBONE:
                with self.subTest(workload=workload):
                    archived = ARCHIVE / layout.THEMIS_SWEEP / workload
                    loss, average, _ = sweep._read_backbone(archived)
                    evaluation = root / layout.NS3_EVALUATION / workload
                    evaluation.parent.mkdir(parents=True, exist_ok=True)
                    evaluation.symlink_to(ARCHIVE / layout.NS3_EVALUATION / workload)
                    appendix = root / layout.THEMIS_SWEEP / workload
                    appendix.mkdir(parents=True)
                    rates = {themis.ORIGINAL: "0.25", backbone.SELECTED_THEMIS: "0.125"}
                    with (archived / "across-load/bm-summary.csv").open() as src, \
                            (appendix / "bm-summary.csv").open("w") as out:
                        reader = csv.DictReader(src)
                        writer = csv.DictWriter(out, [*reader.fieldnames, "worst_port_sram_hit_rate"])
                        writer.writeheader()
                        for row in reader:
                            writer.writerow(dict(row, worst_port_sram_hit_rate=rates.get(row["bm"], "")))
                    self.assertEqual(layout.ns3_directory(root, workload, layout.THEMIS_SWEEP), appendix)
                    expected = {bm: [100 * float(rate)] * len(backbone.LOADS) for bm, rate in rates.items()}
                    self.assertEqual(sweep._read_backbone(appendix), (loss, average, expected))
                    # Old per-load files may coexist with a new summary.
                    for name in ("across-load", "by-load"):
                        (appendix / name).symlink_to(archived / name)
                    self.assertEqual(sweep._read_backbone(appendix), (loss, average, expected))

    def test_ai_sweep_publishes_only_the_native_ai_summary(self):
        with TemporaryDirectory() as tmp, patch.object(run, "ROOT", Path(tmp)), \
                patch.object(run, "RESULTS", Path(tmp) / "results"):
            scene = "leaf-spine-ai"
            task = workload_task("themis-sweep", scene)
            for method, point in task.grid():
                run.ns3.raw_directory(run.ROOT / "ns3", scene, method, point).mkdir(parents=True)
            source = ARCHIVE / layout.THEMIS_SWEEP / scene / "ai-workload-summary.csv"

            def native(command, dry_run):
                command[-1].mkdir(parents=True)
                copyfile(source, command[-1] / source.name)
                (command[-1] / "extra.csv").touch()

            with patch.object(run, "execute", native):
                run.summarize(task, SimpleNamespace(dry_run=False, jobs=2))
            target = run.RESULTS / layout.THEMIS_SWEEP / scene / source.name
            self.assertEqual(list(run.RESULTS.rglob("*.csv")), [target])
            self.assertEqual(target.read_bytes(), source.read_bytes())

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
            "process_backbone_summary_data.py", "process_backbone_summary_data.py",
            "summarize_leaf_spine_ai_workload.py", "summarize_motivation.py",
        ])
        for native, extract in ((commands[0], commands[1]), (commands[2], commands[3])):
            self.assertEqual(extract[1], run.ROOT / "scripts" / layout.ABLATION / "summarize.py")
            self.assertEqual(extract[2], native[-1])
        for native, workload in zip(commands[5:7], BACKBONE):
            self.assertEqual(native[native.index("--bm") + 1:-2], list(themis.METHODS))
            self.assertEqual(native[-1].name, workload)
        self.assertEqual(commands[-1][1:], [
            run.ROOT / "ns3/examples/hybrid-buffer/tools/summarize_motivation.py",
            run.ROOT / "ns3/results/star-sim-motivation/star-sim-motivation-02",
            "--output-dir", run.RESULTS / layout.CROSSCHECK / "ns3",
        ])
        shared = dict(dry_run=True, process_only=True, image_source="prebuild")
        self.assertEqual(run_fpga.call_args_list, [
            call(run.ROOT, tuple(FPGA), methods=None, scope="fpga", **shared),
            call(run.ROOT, ("scenario-2",), methods=("bbm", "dt"), crosscheck=True, **shared),
        ])

    def test_invalid_port_rate_preserves_previous_sweep_and_cannot_be_plotted(self):
        scene = "sndlib"
        task = workload_task("themis-sweep", scene)
        sweep = plot.plotter(layout.THEMIS_SWEEP)
        column = "worst_port_sram_hit_rate"
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            previous = run.RESULTS / layout.THEMIS_SWEEP / scene / "bm-summary.csv"
            previous.parent.mkdir(parents=True)
            previous.write_text("previous summary")
            bad = Path(tmp) / "invalid"
            bad.mkdir()
            archived = ARCHIVE / layout.THEMIS_SWEEP / scene
            for name in ("across-load", "by-load"):
                (bad / name).symlink_to(archived / name)

            def native(command, dry_run):
                target = command[-1] / "across-load/bm-summary.csv"
                target.parent.mkdir(parents=True)
                copyfile(bad / "bm-summary.csv", target)

            for rate in (None, "", "nan", "-0.1", "1.1"):
                with self.subTest(rate=rate):
                    with (archived / "across-load/bm-summary.csv").open() as src, \
                            (bad / "bm-summary.csv").open("w") as out:
                        reader = csv.DictReader(src)
                        fields = reader.fieldnames if rate is None else [*reader.fieldnames, column]
                        writer = csv.DictWriter(out, fields)
                        writer.writeheader()
                        for row in reader:
                            if rate is not None:
                                row[column] = rate if row["bm"] == backbone.SELECTED_THEMIS else "0.5"
                            writer.writerow(row)
                    with patch.object(run, "execute", native), self.assertRaisesRegex(ValueError, column):
                        run.summarize(task, SimpleNamespace(dry_run=False, jobs=2))
                    self.assertEqual(previous.read_text(), "previous summary")
                    with self.assertRaisesRegex(ValueError, column):
                        sweep._read_backbone(bad)


if __name__ == "__main__":
    unittest.main()
