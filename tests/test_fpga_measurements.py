"""Check the direct FPGA script interface and result paths without using a board."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

import run
from scripts import layout
from scripts.fpga import runner


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.fpga = self.root / "fpga"
        self.scenario = self.fpga / "results/scenario-2"
        self.results = self.root / "results"
        self.comparison = self.results / "appendix/crosscheck/fpga"
        self.evaluation = self.results / "evaluation/fpga/scenario-2"
        self.supplement = self.results / "appendix/fpga-supplement/scenario-2"

    def preview(self, case):
        output = StringIO()
        argv = ["run.py", "--case", case, "--dry-run"]
        with patch.object(run, "ROOT", self.root), patch("sys.argv", argv), redirect_stdout(output):
            run.main()
        return [shlex.split(line) for line in output.getvalue().splitlines()
                if line.strip().startswith(f"bash {self.fpga}/")]

    def exports(self, command):
        self.assertEqual(command[:3], ["bash", str(self.fpga / "post-process.sh"), "-i"])
        self.assertEqual(len(command[4:]) % 4, 0)
        for i in range(4, len(command), 4):
            option, directory, flag, names = command[i:i + 4]
            self.assertEqual((option, flag), ("-o", "-f"))
            yield Path(directory), names.split(",")

    def test_all_methods_have_separate_input_and_output_paths(self):
        commands = self.preview("all")
        self.assertEqual(commands, self.preview("fpga") + self.preview("crosscheck"))
        self.assertEqual(len(commands), 34)
        inputs, outputs = set(), set()
        for capture, decode in zip(commands[::2], commands[1::2]):
            raw = Path(capture[3])
            self.assertEqual(capture[:3], ["bash", str(self.fpga / "run.sh"), "-o"])
            self.assertEqual(raw.name, "run")
            self.assertEqual(decode[3], str(raw))
            self.assertNotIn(raw, inputs)
            inputs.add(raw)
            case, method = raw.parent.parent.name, raw.parent.name
            self.assertEqual(raw, self.fpga / "results" / case / method / "run")
            image_case = "scenario-2" if case == "crosscheck" else case
            images = self.root / "bitstreams" / image_case / method / "prebuild"
            self.assertEqual(capture[4:6], ["--image-dir", str(images)])
            for directory, names in self.exports(decode):
                self.assertTrue(directory.is_relative_to(self.results))
                self.assertEqual(directory.name, method)
                self.assertNotIn("ila_raw.csv", names)
                self.assertNotIn("buffer_throughput.csv", names)
                for name in names:
                    self.assertNotIn(directory / name, outputs)
                    outputs.add(directory / name)
        for section, count in ((layout.MOTIVATION, 39), (layout.FPGA_EVALUATION, 15),
                               (layout.FPGA_SUPPLEMENT, 51), (layout.CROSSCHECK, 8)):
            self.assertEqual(sum(p.is_relative_to(self.results / section) for p in outputs), count)
        self.assertEqual(len(outputs), 113)
        main = {directory / name for decode in self.preview("main")[1::2]
                for directory, names in self.exports(decode) for name in names}
        self.assertEqual(main, {p for p in outputs if not p.is_relative_to(self.results / "appendix")})

    def test_paper_selections_use_only_the_required_probes(self):
        for case, counts in (("main", (15, 12, 18, 13)), ("fpga", (41, 30, 46, 25))):
            with self.subTest(case=case):
                commands = [args[6:] for args in self.preview(case)[::2]]
                self.assertEqual(len(commands), 15)
                for selectors in commands:
                    self.assertEqual(len(set(selectors)), len(selectors))
                for start, end, expected in zip((0, 3, 7, 12), (3, 7, 12, 15), counts):
                    self.assertEqual(sum(map(len, commands[start:end])), expected)
                self.assertEqual({p for p in commands[2] if p.startswith("voq_state_")},
                                 {"voq_state_2", "voq_state_3"})
        for capture in self.preview("crosscheck")[::2]:
            self.assertEqual(capture[6:], ["sram_usage", "dram_usage", "buffer_throughput"])

    def install_runtime(self):
        self.fpga.mkdir()
        for name in ("run.sh", "post-process.sh", "hbswitch_dbg.tcl"):
            (self.fpga / name).write_text("# stand-in")
        for method in runner.VARIANTS["scenario-2"]:
            images = self.root / "bitstreams/scenario-2" / method / "prebuild"
            images.mkdir(parents=True)
            for name in runner.PAIR:
                (images / name).write_text(method)
        self.enterContext(patch("shutil.which", return_value="/mock/vivado"))
        self.execute = self.enterContext(patch("subprocess.run", side_effect=self.native_script))
        self.enterContext(redirect_stdout(StringIO()))

    def native_script(self, command, *, cwd, check, env):
        self.assertEqual(cwd, self.fpga)
        self.assertTrue(check)
        raw = Path(command[3])
        if command[1] == str(self.fpga / "run.sh"):
            self.assertEqual(command[2], "-o")
            raw.mkdir(parents=True, exist_ok=True)
            for signal in command[6:]:
                (raw / f"{signal}.csv").write_text(signal)
        else:
            for folder, names in self.exports(command):
                folder.mkdir(parents=True, exist_ok=True)
                for name in names:
                    (folder / name).write_text("decoded")

    def collect(self, **kwargs):
        runner.run_fpga(self.root, ("scenario-2",), **kwargs)

    def test_live_rerun_and_crosscheck_leave_other_methods_untouched(self):
        self.install_runtime()
        self.collect()
        other = self.supplement / "dt/port.csv"
        other.write_text("keep")
        self.collect(crosscheck=True)
        self.collect(methods=("bbm",))
        self.assertEqual(self.execute.call_count, 14)
        self.assertEqual(other.read_text(), "keep")
        for section in layout.FPGA_SECTIONS:
            self.assertEqual(layout.fpga_directory(self.root / "results", "scenario-2", section),
                             self.results / section / "scenario-2")
        self.assertEqual(layout.crosscheck_captures(self.root / "results"),
                         {m: self.comparison / m for m in ("bbm", "dt")})
        for base in (self.fpga / "results", self.root / "results"):
            for path in base.rglob("*"):
                self.assertFalse(path.is_symlink() or path.name.startswith("."), path)
                self.assertTrue(path.is_dir() or path.suffix == ".csv", path)
        self.assertTrue(all(path.parent.name == "run" for path in self.fpga.rglob("*.csv")))
        self.assertFalse(list(self.results.rglob("run")))
        for method in ("bbm", "dt"):
            raw = self.fpga / "results/crosscheck" / method / "run"
            self.assertEqual({p.stem for p in raw.glob("*.csv")},
                             {"sram_usage", "dram_usage", "buffer_throughput"})
            self.assertEqual({p.name for p in (self.comparison / method).iterdir()},
                             {"sram_buffer_usage.csv", "dram_buffer_usage.csv",
                              "dram_read_throughput.csv", "dram_write_throughput.csv"})

    def test_main_only_preserves_supplement_and_previously_decoded_inputs(self):
        self.install_runtime()
        self.collect(methods=("bbm",))
        extra = self.supplement / "bbm/dram_voq_len.csv"
        extra.write_text("previous")
        self.collect(methods=("bbm",), scope="main")
        self.assertEqual(extra.read_text(), "previous")
        self.assertEqual((self.evaluation / "bbm/dram_voq_len.csv").read_text(), "decoded")
        self.assertFalse((self.results / "motivation").exists())

    def test_offline_crosscheck_can_read_earlier_dedicated_probes(self):
        self.install_runtime()
        for method in ("bbm", "dt"):
            raw = self.comparison / method / "run"
            raw.mkdir(parents=True)
            for probe in ("sram_usage", "dram_usage", "buffer_throughput"):
                (raw / f"{probe}.csv").write_text(probe)
        self.collect(crosscheck=True, process_only=True)
        self.assertEqual(self.execute.call_count, 2)
        self.assertTrue((self.comparison / "dt/dram_write_throughput.csv").is_file())
        self.assertFalse((self.fpga / "results").exists())

    def test_process_only_uses_raw_csv_without_images_or_board(self):
        self.install_runtime()
        self.collect(methods=("bbm",))
        (self.root / "bitstreams").rename(self.root / "offline")
        self.execute.reset_mock()
        tables = [folder / "bbm/dram_voq_len.csv" for folder in (self.evaluation, self.supplement)]
        for table in tables:
            table.unlink()
        with patch("shutil.which", side_effect=AssertionError):
            self.collect(methods=("bbm",), process_only=True)
        for table in tables:
            self.assertEqual(table.read_text(), "decoded")
        self.assertEqual(self.execute.call_count, 1)
        self.assertEqual(self.execute.call_args.args[0][1], str(self.fpga / "post-process.sh"))
        with self.assertRaises(FileNotFoundError):
            self.collect(crosscheck=True, process_only=True)
        self.assertFalse(self.comparison.exists())

    def test_cancellation_finishes_the_current_method(self):
        self.install_runtime()
        stop = Event()

        def finish(*args, **kwargs):
            stop.set()
            self.native_script(*args, **kwargs)

        self.execute.side_effect = finish
        self.collect(stop=stop)
        self.assertEqual(self.execute.call_count, 2)
        self.assertTrue((self.evaluation / "bbm/dram_voq_len.csv").is_file())
        self.assertFalse((self.scenario / "dt").exists())

    @unittest.skipUnless(shutil.which("tclsh") and (run.ROOT / "fpga/run.sh").is_file(),
                         "Requires the FPGA submodule and Tcl")
    def test_native_script_accepts_all_selectors_without_a_board(self):
        source = run.ROOT / "fpga"
        for cmd in self.preview("all")[::2]:
            result = subprocess.run(["bash", "run.sh", "--dry-run", *cmd[2:]], cwd=source,
                                    capture_output=True, text=True, check=True)
            self.assertIn(f"ILA indices ({len(cmd[6:])})", result.stdout)
            self.assertIn(cmd[3], result.stdout)
            self.assertIn(cmd[5], result.stdout)
        self.assertFalse(self.fpga.exists())

    @unittest.skipUnless(shutil.which("tclsh") and (run.ROOT / "fpga/hbswitch_dbg.tcl").is_file(),
                         "Requires the FPGA submodule and Tcl")
    def test_native_capture_checks_the_image_and_device_before_programming(self):
        test = self.root / "device.tcl"
        test.write_text("""
lassign $argv script targets devices part
set argv {6}
set env(FPGA_TOP_IMAGE_DIR) [pwd]
set env(FPGA_TOP_CAPTURE_DIR) [file join [pwd] run]
proc open_hw_manager {} {}
proc connect_hw_server args {}
proc get_hw_targets {} {return $::targets}
proc open_hw_target {target} {}
proc get_hw_devices {} {return $::devices}
proc get_property {name device} {return $::part}
proc current_hw_device {device} {
    if {$::FPGA_TOP_BITSTREAM_FILE ne [file join [pwd] hb_switch.bit]} {error "wrong image"}
    if {$::FPGA_TOP_PROBES_FILE ne [file join [pwd] hb_switch.ltx]} {error "wrong probes"}
    exit 0
}
source $script
""")
        for targets, devices, part, valid in (
            ("one", "dev", "xcu50", True),
            ("one two", "dev", "xcu50", False),
            ("one", "a b", "xcu50", False),
            ("one", "dev", "xcvu9p", False),
        ):
            with self.subTest(targets=targets, devices=devices, part=part):
                result = subprocess.run(["tclsh", test, run.ROOT / "fpga/hbswitch_dbg.tcl",
                                         targets, devices, part], cwd=self.root, capture_output=True)
                self.assertEqual(result.returncode == 0, valid, result.stderr)


if __name__ == "__main__":
    unittest.main()
