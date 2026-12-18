"""Check that the CLI, script index and local result paths agree."""

import csv
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

import plot
import run
from scripts import layout
from scripts.cases import BACKBONE, NS3_CASES


class LayoutTests(unittest.TestCase):
    def test_panel_scripts_mirror_result_directories(self):
        with (plot.ROOT / "paper/panels.tsv").open() as stream:
            rows = list(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual(len(rows), 64)
        directories = {Path(row["scripts"]).parent.relative_to("scripts") for row in rows}
        expected = {section / f"case-{n}" for section in layout.FPGA_SECTIONS for n in range(1, 5)}
        expected.update(layout.NS3_EVALUATION / name for name in NS3_CASES)
        expected.update((layout.CROSSCHECK, layout.THEMIS_SWEEP))
        self.assertEqual(directories, expected)
        for directory in directories:
            with self.subTest(directory=directory):
                self.assertTrue((plot.ROOT / "results" / directory).is_dir())
                self.assertTrue(callable(plot.plotter(directory).render))

    def test_section_capture_precedence_and_crosscheck(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            motivation = data / "motivation/case-2"
            evaluation = data / "evaluation/fpga/case-2"
            supplement = data / "appendix/fpga-supplement/case-2"
            comparison = data / "appendix/crosscheck/fpga"
            (motivation / "dt").mkdir(parents=True)
            (motivation / "dt/port.csv").touch()
            self.assertEqual(layout.fpga_directory(data, "motivation-2", layout.FPGA_EVALUATION),
                             motivation)
            (evaluation / "bbm").mkdir(parents=True)
            (evaluation / "bbm/buffer-summary.csv").touch()
            supplement.mkdir(parents=True)
            (supplement / "port-utilization.tsv").touch()
            for section, path in zip(layout.FPGA_SECTIONS, (motivation, evaluation, supplement)):
                self.assertEqual(layout.fpga_directory(data, "motivation-2", section), path)
            self.assertEqual(layout.crosscheck_captures(data),
                             {"dt": motivation / "dt", "bbm": evaluation / "bbm"})
            (comparison / "dt").mkdir(parents=True)
            (comparison / "dt/port.csv").touch()
            # A partial dedicated comparison must not silently mix two experiments.
            self.assertEqual(layout.crosscheck_captures(data),
                             {"dt": comparison / "dt", "bbm": comparison / "bbm"})

    def test_summary_outputs_and_themis_selection(self):
        with TemporaryDirectory() as tmp, patch.object(run, "RESULTS", Path(tmp)):
            for workload in NS3_CASES:
                with self.subTest(workload=workload):
                    evaluation = run.RESULTS / "evaluation/ns3" / workload
                    appendix = run.RESULTS / "appendix/themis-sweep" / workload
                    self.assertEqual(run.processing(workload, 2)[-2:], ["--output-dir", evaluation])
                    evaluation.parent.mkdir(parents=True, exist_ok=True)
                    evaluation.symlink_to(plot.ROOT / "paper/data/ns3" / workload)
                    subprocess.run(run.themis_summary(workload), check=True)
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload), evaluation)
                    self.assertEqual(layout.ns3_directory(run.RESULTS, workload, layout.THEMIS_SWEEP),
                                     appendix)
                    tables = list(appendix.rglob("*.csv"))
                    self.assertEqual(len(tables), 9 if workload in BACKBONE else 1)
                    for table in tables:
                        with (evaluation / table.relative_to(appendix)).open() as src, table.open() as dst:
                            selected = [r for r in csv.DictReader(src) if r["bm"].startswith("themis")]
                            self.assertTrue(selected)
                            self.assertEqual(list(csv.DictReader(dst)), selected)

    def test_process_only_dispatches_both_summary_steps(self):
        argv = ["run.py", "--case", "all", "--process-only", "--dry-run"]
        with patch("sys.argv", argv), patch.object(run, "execute") as execute:
            run.main()
        expected = []
        for workload in NS3_CASES:
            expected.append(call(run.processing(workload, 4), True))
            expected.append(call(run.themis_summary(workload), True))
        self.assertEqual(execute.call_args_list, expected)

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
