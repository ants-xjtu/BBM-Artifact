"""Check FPGA signal selection and incremental captures without a board."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

import run
from scripts.fpga import runner


COMPARISON = {"sram_usage", "dram_usage", "buffer_throughput"}
COMPARISON_PAIR = {"bbm": COMPARISON, "dt": COMPARISON}


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.fpga = self.root / "fpga"
        self.scenario = self.fpga / "results/scenario-2"
        self.comparison = self.root / "results/appendix/crosscheck/fpga/.current"

    def preview(self, case):
        output = StringIO()
        argv = ["run.py", "--case", case, "--dry-run"]
        with patch.object(run, "ROOT", self.root), patch("sys.argv", argv), redirect_stdout(output):
            run.main()
        return [shlex.split(line)[2:] for line in output.getvalue().splitlines()
                if line.strip().startswith(f"bash {self.fpga}/run.sh")]

    def test_paper_selections_use_only_the_required_probes(self):
        for case, counts in (("main", (15, 12, 18, 13)), ("fpga", (41, 30, 46, 25))):
            with self.subTest(case=case):
                commands = self.preview(case)
                self.assertEqual(len(commands), 15)
                for selectors in commands:
                    self.assertEqual(len(set(selectors)), len(selectors))
                for start, end, expected in zip((0, 3, 7, 12), (3, 7, 12, 15), counts):
                    self.assertEqual(sum(map(len, commands[start:end])), expected)
                self.assertEqual({p for p in commands[2] if p.startswith("voq_state_")},
                                 {"voq_state_2", "voq_state_3"})
        comparison = self.preview("crosscheck")
        self.assertEqual(list(map(set, comparison)), [COMPARISON, COMPARISON])
        self.assertEqual(self.preview("all"), self.preview("fpga") + comparison)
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

    def test_comparison_then_scenario_captures_each_experiment_independently(self):
        self.install_runtime()
        self.assertEqual(self.collect(crosscheck=True), COMPARISON_PAIR)
        history = self.fpga / "results/.runs/crosscheck"
        original = self.comparison.resolve(strict=True)
        self.assertEqual(original.parent, history)
        self.assertEqual((history / ".available").resolve(strict=True), original)
        self.assertFalse(self.scenario.exists())
        with self.assertRaises(FileNotFoundError):
            self.collect(process_only=True)
        self.assertEqual(sum(map(len, self.collect().values())), 30)
        self.assertEqual(self.comparison.resolve(strict=True), original)
        for probe in ("bbm/run/buffer_throughput.csv", "dt/run/sram_usage.csv", "dt/run/dram_usage.csv"):
            self.assertFalse((self.scenario / probe).samefile(original / probe))
        self.assertFalse(self.collect())
        self.assertFalse(self.collect(crosscheck=True))

    def test_scenario_then_comparison_keeps_reprocessing_and_force_isolated(self):
        self.install_runtime()
        self.assertEqual(sum(map(len, self.collect().values())), 30)
        scenario = self.scenario.resolve(strict=True)
        with self.assertRaises(FileNotFoundError):
            self.collect(crosscheck=True, process_only=True)
        self.assertEqual(self.collect(crosscheck=True), COMPARISON_PAIR)
        comparison = self.comparison.resolve(strict=True)
        self.assertFalse(self.collect(crosscheck=True, process_only=True))
        self.assertNotEqual(self.comparison.resolve(strict=True), comparison)
        self.assertEqual(self.collect(crosscheck=True, force=True), COMPARISON_PAIR)
        self.assertEqual(self.scenario.resolve(strict=True), scenario)
        self.assertFalse(self.collect())
        comparison = self.comparison.resolve(strict=True)
        self.assertEqual(sum(map(len, self.collect(force=True).values())), 30)
        self.assertEqual(self.comparison.resolve(strict=True), comparison)
        self.assertFalse(self.collect(crosscheck=True))

    def test_comparison_repairs_its_own_probes_even_if_scenario_has_them(self):
        self.install_runtime()
        self.collect()
        self.collect(crosscheck=True)
        (self.comparison / "dt/run/sram_usage.csv").unlink()
        with self.assertRaises(FileNotFoundError):
            self.collect(crosscheck=True, process_only=True)
        self.assertEqual(self.collect(crosscheck=True), {"dt": {"sram_usage"}})
        self.assertFalse(self.collect())

    def test_ns3_failure_finishes_active_fpga_method_and_stops_before_dt(self):
        self.install_runtime()
        stop = Event()

        def finish_bbm(work, command, *args):
            if command.name == "run.sh":
                stop.set()
            self.native_script(work, command, *args)

        with patch.object(runner, "run_script", finish_bbm):
            self.assertEqual(self.collect(crosscheck=True, stop=stop), {"bbm": COMPARISON})
        self.assertFalse(self.comparison.is_symlink())
        saved = self.fpga / "results/.runs/crosscheck/.available/bbm"
        self.assertTrue((saved / ".capture.json").is_file())
        self.assertEqual(self.collect(crosscheck=True), {"dt": COMPARISON})
        self.assertTrue(self.comparison.is_symlink())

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
        self.collect()
        for method in runner.VARIANTS["scenario-2"]:
            (self.scenario / method / ".capture.json").unlink()
        self.assertFalse(self.collect(scope="main", process_only=True))
        self.assertFalse(self.collect(process_only=True))
        self.assertFalse(list(self.scenario.glob("*/.capture.json")))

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
