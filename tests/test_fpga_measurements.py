"""Check FPGA signal selection and incremental captures without a board."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from scripts.fpga import runner


COMPARISON = {"sram_usage", "dram_usage", "buffer_throughput"}


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.fpga = self.root / "fpga"

    def preview(self, case):
        output = StringIO()
        argv = ["run.py", "--case", case, "--dry-run"]
        with patch.object(run, "ROOT", self.root), patch("sys.argv", argv), redirect_stdout(output):
            run.main()
        return [shlex.split(line)[2:] for line in output.getvalue().splitlines()
                if line.strip().startswith(f"bash {self.fpga}/run.sh")]

    def test_paper_selections_use_only_the_required_probes(self):
        for case, counts in (("main", (15, 12, 18, 13)), ("fpga", (41, 30, 46, 25)),
                             ("all", (41, 33, 46, 25))):
            with self.subTest(case=case):
                commands = self.preview(case)
                self.assertEqual(len(commands), 15)
                for selectors in commands:
                    self.assertEqual(len(set(selectors)), len(selectors))
                for start, end, expected in zip((0, 3, 7, 12), (3, 7, 12, 15), counts):
                    self.assertEqual(sum(map(len, commands[start:end])), expected)
                self.assertEqual({p for p in commands[2] if p.startswith("voq_state_")},
                                 {"voq_state_2", "voq_state_3"})
        self.assertEqual(list(map(set, self.preview("crosscheck"))), [COMPARISON, COMPARISON])
        self.assertEqual(set(self.preview("main")[3]),
                         {"dram_voq_len_0", "dram_voq_len_1", "buffer_throughput"})

    def install_runtime(self):
        for name in runner.RUNTIME:
            path = self.fpga / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# fixture\n")
        (self.fpga / "hbswitch_dbg.tcl").write_text(
            "proc capture_indices {} {}\nopen_hw_target [lindex [get_hw_targets] 0]\n")
        for method in runner.VARIANTS["scenario-2"]:
            images = self.root / "bitstreams/scenario-2" / method / "prebuild"
            images.mkdir(parents=True)
            for name in runner.PAIR:
                (images / name).write_text(method)
        self.enterContext(patch("shutil.which", return_value="/mock/vivado"))
        self.enterContext(patch("scripts.common.fpga.port_utilization_data.load_port_cycle_data"))
        self.enterContext(patch.object(runner, "validate_comparison"))
        self.enterContext(patch.object(runner, "run_script", self.native_script))

    def native_script(self, work, command, *args):
        output = (work / "results").resolve()
        raw = output / "run"
        if command.name == "run.sh":
            self.assertTrue(args, "empty selectors capture all 50 probes")
            self.assertNotIn(output.name, self.captures)
            self.captures[output.name] = set(args)
            raw.mkdir(exist_ok=True)
            # Native capture replaces the raw directory contents before returning.
            for old in raw.glob("*.csv"):
                old.unlink()
            for signal in args:
                (raw / f"{signal}.csv").write_text(signal)
            return
        self.assertEqual(command.name, "post-process.sh")
        # The native decoder skips metrics missing from the selected probes.
        signals = {p.stem for p in raw.glob("*.csv")}
        tables = {"ila_raw"}
        for memory in ("sram", "dram"):
            if f"{memory}_usage" in signals:
                tables.add(f"{memory}_buffer_usage")
        for queue in ("voq_len", "sram_voq_len", "dram_voq_len"):
            if f"{queue}_0" in signals:
                tables.add(queue)
        if "buffer_throughput" in signals:
            tables.update(f"dram_{op}_throughput" for op in ("read", "write", "total"))
        if "total_dropped_pkt" in signals:
            tables.add("tm_dropped_pkts")
        if {"port_tx", "cell_tx"} <= signals:
            tables.add("port")
        for name in tables:
            (output / f"{name}.csv").write_text("decoded")

    def collect(self, **kwargs):
        self.captures = {}
        with redirect_stdout(StringIO()):
            runner.run_fpga(self.root, ("scenario-2",), **kwargs)
        return self.captures

    def test_comparison_then_scenario_reuses_shared_probes(self):
        self.install_runtime()
        pair = {"bbm": COMPARISON, "dt": COMPARISON}
        self.assertEqual(self.collect(crosscheck=True), pair)
        scenario = self.fpga / "results/scenario-2"
        self.assertFalse(scenario.exists())
        added = self.collect()
        self.assertEqual(sum(map(len, added.values())), 27)
        for method in pair:
            self.assertTrue(added[method].isdisjoint(COMPARISON))
            for name in COMPARISON:
                self.assertTrue((scenario / method / "run" / f"{name}.csv").is_file())
        self.assertFalse(self.collect(scope="all"))
        self.assertFalse(self.collect(crosscheck=True, process_only=True))
        self.assertEqual(self.collect(crosscheck=True, force=True), pair)
        self.assertFalse(self.collect(scope="all"))

    def test_scenario_then_comparison_only_needs_three_more_probes(self):
        self.install_runtime()
        self.assertEqual(sum(map(len, self.collect().values())), 30)
        self.assertEqual(self.collect(crosscheck=True),
                         {"bbm": {"sram_usage", "dram_usage"}, "dt": {"buffer_throughput"}})
        self.assertFalse(self.collect(crosscheck=True))
        self.assertFalse(self.collect(scope="all"))

    def test_only_the_missing_raw_probe_requires_hardware(self):
        self.install_runtime()
        self.collect()
        bbm = self.fpga / "results/scenario-2/bbm"
        (bbm / "run/voq_len_1.csv").unlink()
        self.assertEqual(self.collect(), {"bbm": {"voq_len_1"}})
        (bbm / "port.csv").unlink()
        self.assertFalse(self.collect())
        self.assertTrue((bbm / "port.csv").is_file())

    def test_interrupted_upgrade_retains_unfinished_methods_main_probes(self):
        self.install_runtime()
        main = self.collect(scope="main")
        scenario = self.fpga / "results/scenario-2"
        previous = scenario.resolve(strict=True)

        def interrupt(work, command, *args):
            if command.name == "run.sh" and (work / "results").resolve().name == "dt":
                raise OSError("board disconnected")
            self.native_script(work, command, *args)

        with patch.object(runner, "run_script", interrupt), self.assertRaisesRegex(OSError, "disconnected"):
            self.collect()
        self.assertEqual(scenario.resolve(), previous)
        retry = self.collect()
        self.assertEqual(set(retry), {"dt", "small_dram", "large_dram"})
        for method, probes in retry.items():
            self.assertTrue(probes.isdisjoint(main[method]))
        self.assertEqual(sum(map(len, retry.values())), 12)

    def test_offline_narrowing_preserves_unmarked_full_raw_data(self):
        self.install_runtime()
        self.collect(scope="all")
        scenario = self.fpga / "results/scenario-2"
        for method in runner.VARIANTS["scenario-2"]:
            (scenario / method / ".capture.json").unlink()
        self.assertFalse(self.collect(crosscheck=True, process_only=True))
        self.assertFalse(self.collect(scope="all", process_only=True))
        self.assertFalse(list(scenario.glob("*/.capture.json")))

    def test_main_then_supplement_keeps_the_original_signals(self):
        self.install_runtime()
        main = self.collect(scope="main")
        self.assertEqual(sum(map(len, main.values())), 12)
        published = (self.fpga / "results/scenario-2").resolve(strict=True)
        with self.assertRaises((FileNotFoundError, ValueError)):
            self.collect(process_only=True)
        self.assertEqual((self.fpga / "results/scenario-2").resolve(), published)
        added = self.collect()
        self.assertEqual(sum(map(len, added.values())), 18)
        for method, names in main.items():
            self.assertTrue(names.isdisjoint(added[method]))
        self.assertFalse(self.collect(scope="main"))
        self.assertFalse(self.collect(process_only=True))


if __name__ == "__main__":
    unittest.main()
