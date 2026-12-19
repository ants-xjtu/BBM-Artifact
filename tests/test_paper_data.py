"""Regression checks for archived paper inputs and local capture compatibility."""

import csv
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import plot
from scripts.appendix.crosscheck.data import load_comparison
from scripts.common.fpga.data import read_dropped, read_usage
from scripts.common.fpga.port_utilization_data import load_port_summary
from scripts.common.fpga.queue_events import migration_time_us
from scripts.common.fpga.summarize import _write_buffer_summary, summarize
from scripts.evaluation.ns3 import ai, themis
from scripts.layout import crosscheck_captures, fpga_directory


PORT_UTILIZATION_CONFIG = import_module("scripts.appendix.fpga-supplement.scenario-2.config").PORT_UTILIZATION_CONFIG
sweep = import_module("scripts.appendix.themis-sweep.plot")
DATA = plot.ROOT / "paper/data"


class PaperDataTests(unittest.TestCase):
    def test_plot_modes_select_matching_inputs_and_outputs(self):
        modes = [
            (["--quick-start"], "paper/data", "quick-start"),
            (["--reproduce"], "results", "reproduce"),
            ([], "results", "reproduce"),
        ]
        for flags, source, mode in modes:
            argv = ["plot.py", "--case", "sndlib", *flags]
            with self.subTest(flags=flags), patch("sys.argv", argv), patch.object(plot, "publish") as publish:
                plot.main()
                publish.assert_called_once_with(
                    ("sndlib",), (plot.ROOT / source).resolve(),
                    (plot.ROOT / "figures").resolve(), mode,
                )

    def test_motivation_directories(self):
        self.assertEqual(tuple(plot.available_cases(plot.PLOT_CASES, DATA)), plot.PLOT_CASES)
        for case in plot.FPGA:
            self.assertEqual(fpga_directory(DATA, case), DATA / "motivation" / case)
        self.assertEqual(crosscheck_captures(DATA)["bbm"],
                         DATA / "evaluation/fpga/scenario-2/bbm")
        self.assertEqual(crosscheck_captures(DATA)["dt"],
                         DATA / "motivation/scenario-2/dt")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for directory in ("fpga-results/motivation_2", "fpga/motivation_2",
                              "fpga/differentiation", "fpga/motivation-2"):
                path = root / directory
                (path / "dt").mkdir(parents=True)
                (path / "dt/port.csv").touch()
                self.assertEqual(fpga_directory(root, "scenario-2"), path)
                self.assertEqual(crosscheck_captures(root)["dt"], path / "dt")
            with self.assertRaises(FileNotFoundError):
                tuple(plot.available_cases(("scenario-1",), root))

    def test_scenario_selectors_dispatch_individual_targets(self):
        for number in range(1, 5):
            selector = f"scenario-{number}"
            argv = ["plot.py", "--case", selector, "--quick-start"]
            with self.subTest(selector=selector), patch("sys.argv", argv), patch.object(plot, "publish") as publish:
                plot.main()
                publish.assert_called_once_with(
                    (selector,), DATA.resolve(), (plot.ROOT / "figures").resolve(), "quick-start",
                )

    def test_publish_places_prefixed_outputs_beside_references(self):
        with (plot.ROOT / "paper/panels.tsv").open() as stream:
            panels = list(csv.DictReader(stream, delimiter="\t"))

        def stage_panels(scenes, data, stage):
            for row in panels:
                if row["scenario"] in scenes:
                    (stage / row["rendered_pdf"]).write_text(str(data / row["rendered_pdf"]))

        with TemporaryDirectory() as tmp, patch.object(plot, "plot_scenarios", stage_panels):
            output = Path(tmp)
            reference = output / "evaluation/ns3/sndlib/reference-fig14b.pdf"
            reference.parent.mkdir(parents=True)
            reference.write_text("original")
            local = plot.ROOT / "results"

            plot.publish(plot.PLOT_CASES, DATA, output, "quick-start")
            plot.publish(("sndlib",), local, output, "reproduce")

            expected = {reference: "original"}
            for row in panels:
                path = output / Path(row["pdf"]).relative_to("figures")
                name = path.name.removeprefix("reference-")
                expected[path.with_name(f"quick-start-{name}")] = str(DATA / row["rendered_pdf"])
                if row["scenario"] == "sndlib":
                    expected[path.with_name(f"reproduce-{name}")] = str(local / row["rendered_pdf"])
            self.assertEqual({p: p.read_text() for p in output.rglob("*.pdf")}, expected)

    def test_missing_panels_preserve_previous_output(self):
        def stage_one_panel(scenes, data, stage):
            (stage / "backbone-sndlib-packet-loss.pdf").write_text("new")

        with TemporaryDirectory() as tmp, patch.object(plot, "plot_scenarios", stage_one_panel):
            output = Path(tmp)
            previous = output / "evaluation/ns3/sndlib/quick-start-fig14b.pdf"
            previous.parent.mkdir(parents=True)
            previous.write_text("previous")
            with self.assertRaisesRegex(ValueError, "inconsistent with panels.tsv"):
                plot.publish(("sndlib",), DATA, output, "quick-start")
            self.assertEqual(previous.read_text(), "previous")
            self.assertEqual(list(output.rglob("*.pdf")), [previous])

    def test_publish_rejects_experiment_directory_symlink(self):
        with TemporaryDirectory() as tmp, patch.object(plot, "plot_scenarios") as render:
            output = Path(tmp)
            directory = output / "evaluation/ns3/sndlib"
            directory.parent.mkdir(parents=True)
            (output / "other").mkdir()
            directory.symlink_to(output / "other", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                plot.publish(("sndlib",), DATA, output, "quick-start")
            render.assert_not_called()

    def test_panel_outputs_reject_reference_mode_and_unsafe_paths(self):
        index = (plot.ROOT / "paper/panels.tsv").read_text()
        reference = "figures/evaluation/ns3/sndlib/reference-fig14b.pdf"
        with TemporaryDirectory() as tmp, patch.object(plot, "ROOT", Path(tmp)):
            output = plot.ROOT / "figures"
            manifest = plot.ROOT / "paper/panels.tsv"
            manifest.parent.mkdir()
            manifest.write_text(index)
            with self.assertRaisesRegex(ValueError, "Invalid output mode"):
                plot.panel_outputs(("sndlib",), output, "reference")
            for invalid in ("figures/evaluation/../../reference-fig14b.pdf",
                            "figures/other/ns3/sndlib/reference-fig14b.pdf",
                            "figures/evaluation/ns3/sndlib/reproduce-fig14b.pdf"):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Invalid reference path"):
                    manifest.write_text(index.replace(reference, invalid))
                    plot.panel_outputs(("sndlib",), output, "quick-start")

    def test_counter_round_trip(self):
        with TemporaryDirectory() as tmp:
            raw = Path(tmp) / "dt"
            raw.mkdir()
            for stem in ("sram_usage", "dram_usage", "total_dropped_pkt"):
                (raw / f"{stem}.csv").write_text(
                    "Sample in Buffer,start_traffic,out_reg[31:0]\n"
                    "Radix - UNSIGNED,HEX,HEX\n0,1,00000000\n1,1,00000010\n"
                )
            self.assertEqual(read_usage(raw, "sram").usage.tolist(), [0, 16 * 512])
            self.assertEqual(read_dropped(raw).dropped_bytes.tolist(), [0, 16 * 8192])
            # The standalone capture's decoded files start one sample after the raw counters.
            for memory in ("sram", "dram"):
                (raw / f"{memory}_buffer_usage.csv").write_text(
                    f"Sample in Buffer,{memory}_usage\n1,16\n"
                )
            _write_buffer_summary(raw, Path(tmp))
            for memory in ("sram", "dram"):
                self.assertEqual(read_usage(Path(tmp), memory).usage.tolist(), [0, 16 * 512])
            self.assertEqual(read_dropped(Path(tmp)).dropped_bytes.tolist(), [0, 16 * 8192])

    def test_single_capture_recomputes_both_port_windows(self):
        config = import_module("scripts.appendix.fpga-supplement.scenario-1.config")
        with TemporaryDirectory() as tmp, patch.dict(
            config.PORT_UTILIZATION_CONFIG, methods=(("dt", "DT"),), active_ports=(0,),
            overlay_window_us=0.08,
        ):
            raw = Path(tmp) / "capture/dt"
            raw.mkdir(parents=True)
            (raw.parent / ".decoder").mkdir()
            # One cell in 16 backlogged ticks, with 16 more idle ticks in the burst.
            (raw / "port.csv").write_text("Sample in Buffer,cell_tx,port_tx\n" + "".join(
                f"{i},{int(i == 0)},0\n" for i in range(32)))
            (raw / "voq_len.csv").write_text("Sample in Buffer,voq_len_0\n" + "".join(
                f"{i},{int(i < 16)}\n" for i in range(32)))
            output = Path(tmp) / "data"
            with patch("scripts.common.fpga.summarize._write_buffer_summary"):
                summarize(raw.parent, output, case="scenario-1")
            table = output / "appendix/fpga-supplement/scenario-1/port-utilization.tsv"
            summary = load_port_summary(config.PORT_UTILIZATION_CONFIG, table)
            self.assertAlmostEqual(summary["methods"]["dt"]["port_means"][0], 100)
            self.assertAlmostEqual(summary["window_average"]["methods"]["dt"]["port_means"][0], 50)
            self.assertFalse((output / "motivation/scenario-2").exists())

    def test_scenario_one_capture(self):
        for method, count in (("dt", 58), ("dt-2d2s", 0)):
            path = DATA / "motivation/scenario-1" / method
            self.assertEqual(migration_time_us(path), 35)
            drops = read_dropped(path)
            self.assertEqual(drops.loc[drops.clk == 100 * 400, "n_dropped"].item(), count)
        config = import_module("scripts.appendix.fpga-supplement.scenario-1.config")
        summary = load_port_summary(
            config.PORT_UTILIZATION_CONFIG,
            DATA / "appendix/fpga-supplement/scenario-1/port-utilization.tsv",
        )
        self.assertAlmostEqual(summary["methods"]["dt-2d2s"]["port_means"][0], 100.13911743896719)
        self.assertAlmostEqual(summary["window_average"]["methods"]["dt"]["port_means"][3], 89.60)

    def test_migration_drops_and_port_windows(self):
        path = DATA / "motivation/scenario-2"
        for method, kib in (("dt", 440), ("small_dram", 696), ("large_dram", 0)):
            drops = read_dropped(path / method)
            self.assertEqual(drops.loc[drops.clk == 300 * 400, "dropped_bytes"].item(), kib * 1024)
        summary = load_port_summary(
            PORT_UTILIZATION_CONFIG,
            DATA / "appendix/fpga-supplement/scenario-2/port-utilization.tsv",
        )
        self.assertAlmostEqual(summary["methods"]["bbm"]["port_means"][0], 99.96438193524818)
        self.assertAlmostEqual(summary["window_average"]["methods"]["bbm"]["port_means"][0], 99.952)

    def test_crosscheck_uses_native_occupancy_and_complete_rate_bins(self):
        traces = load_comparison(crosscheck_captures(DATA),
                                 DATA / "appendix/crosscheck/ns3",
                                 ("bbm", "dt"), 300, 5)
        self.assertAlmostEqual(traces["bbm"]["sram", "sw"].time_us.iloc[1], 2.31184)
        rates = traces["bbm"]["read", "sw"]
        self.assertEqual(rates.time_us.iloc[-1], 300)
        self.assertAlmostEqual(rates.value.iloc[-1], 39.3216)
        self.assertEqual(traces["dt"]["read", "sw"].value.iloc[-1], 0)

    def test_paper_and_local_hit_rate_formulas(self):
        path = DATA / "appendix/themis-sweep/sndlib"
        _, average, worst = sweep._read_backbone(path)
        self.assertAlmostEqual(average[-1], 97.85310057789621)
        self.assertAlmostEqual(worst["themis"][-1], 82.24702916816709)
        local = sweep._worst_port_hit_rates(path / "by-load/50G-90%/voq-hit-rate-summary.csv")
        self.assertAlmostEqual(local["themis"], 0.7841506129597198)

    def test_cct_only_requires_a_sweep_method(self):
        source = DATA / "evaluation/ns3/leaf-spine-ai/ai-workload-summary.csv"
        rows = ai.rows(source, set(dict(ai.METHODS)) | set(themis.METHODS))
        self.assertEqual(rows[32, "themis"]["status"], "CCT_ONLY")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.csv"
            path.write_text(source.read_text().replace(",OK\n", ",CCT_ONLY\n", 1))
            with self.assertRaisesRegex(ValueError, "status"):
                ai.rows(path, {"bbm"})


if __name__ == "__main__":
    unittest.main()
