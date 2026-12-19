"""Exercise the scenario CLI and the native FPGA script interface without hardware."""

from contextlib import redirect_stderr, redirect_stdout
from importlib import import_module
from io import StringIO
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from scripts.cases import FPGA
from scripts.fpga import runner


class RunnerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.results = self.root / "results"
        self.fpga = self.root / "fpga"
        self.scenario = self.fpga / "results/scenario-1"

    def cli(self, *args, status=0):
        output = StringIO()
        with patch.object(run, "ROOT", self.root), patch("sys.argv", ["run.py", *args]), \
                redirect_stdout(output), redirect_stderr(output):
            try:
                run.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, status, output.getvalue())
        return output.getvalue()

    def test_catalog_matches_plots_and_bitstream_directories(self):
        self.assertEqual(tuple(runner.VARIANTS), tuple(FPGA))
        for case, methods in runner.VARIANTS.items():
            config = import_module(f"scripts.appendix.fpga-supplement.{case}.config")
            self.assertEqual(list(methods), [m for m, _ in config.PORT_UTILIZATION_CONFIG["methods"]])
            for method, variant in methods.items():
                for source in ("prebuild", "rebuild"):
                    self.assertTrue((run.ROOT / "bitstreams" / case / method / source).is_dir())
                self.assertRegex(variant["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(runner.VARIANTS["scenario-3"]["route-admin"]["branch"],
                         "scenario_3_route_admin")

    def test_plans_need_no_submodules_files_or_hardware(self):
        with patch("subprocess.run") as execute:
            listing = self.cli("--list")
            for case, count in zip(FPGA, (3, 4, 5, 3)):
                self.assertIn(case, listing.splitlines())
                plan = self.cli("--case", case, "--dry-run")
                self.assertEqual(plan.count("--image-dir "), count)
                self.assertEqual(plan.count(f"bash {self.fpga}/run.sh"), count)
                self.assertNotIn("make all", plan)
                self.assertNotIn("ns3/", plan)
            plan = self.cli("--case", "scenario-2", "--method", "bbm", "--dry-run")
            self.assertEqual(plan.count("--image-dir "), 1)
            self.assertIn("scenario-2/bbm", plan)
            self.assertNotIn("scenario-2/dt", plan)
            plan = self.cli("--case", "crosscheck", "--platform", "fpga",
                            "--fpga-images", "rebuild", "--dry-run")
            self.assertEqual(plan.count("--image-dir "), 2)
            for method in runner.CROSSCHECK_METHODS:
                self.assertIn(f"fpga/results/crosscheck/{method}/run", plan)
                self.assertIn(f"results/appendix/crosscheck/fpga/{method} -f", plan)
                self.assertIn(f"bitstreams/scenario-2/{method}/rebuild ", plan)
            self.assertNotIn("scenario-2/small_dram", plan)
            self.assertIn("results/appendix/crosscheck/fpga", plan)
            plan = self.cli("--case", "all", "--dry-run")
            self.assertEqual(plan.count("+ ./run-"), 7)
            self.assertEqual(plan.count("--image-dir "), 17)
            self.assertEqual(plan.count(f"bash {self.fpga}/run.sh"), 17)
            self.assertEqual(plan.count(f"bash {self.fpga}/post-process.sh"), 17)
            self.assertNotIn(".runs", plan)
            self.assertIn("bitstreams/scenario-3/route-admin/prebuild ", plan)
            for command in ("make all", "git checkout", ".build-"):
                self.assertNotIn(command, plan)
            plan = self.cli("--case", "all", "--process-only", "-j", "2", "--dry-run")
            self.assertEqual(plan.count("+ "), 7)
            self.assertNotIn("evaluation/ablation/summarize.py", plan)
            for scene in ("mawi-trace", "sndlib"):
                self.assertIn(f"Copy {run.RESULTS}/evaluation/ns3/{scene}/bm-summary.csv -> "
                              f"{run.RESULTS}/evaluation/ablation/{scene}/bm-summary.csv", plan)
            self.assertNotIn("appendix/themis-sweep/summarize.py", plan)
            self.assertNotIn(".stage-", plan)
            self.assertEqual(plan.count("--summary-only"), 4)
            for section in ("evaluation/ns3", "appendix/themis-sweep"):
                for scene in ("mawi-trace", "sndlib"):
                    self.assertIn(f"--output-dir {run.RESULTS}/{section}/{scene}", plan)
            for section in ("evaluation/ns3", "appendix/themis-sweep"):
                self.assertIn(f"--output-dir {run.RESULTS}/{section}/leaf-spine-ai", plan)
            self.assertIn("--workers 2", plan)
            self.assertEqual(plan.count(f"bash {self.fpga}/post-process.sh"), 17)
            self.assertIn("fpga/results/scenario-4/dt-2d/run", plan)
            for command in ("./run-", "make all", "git checkout", "bitstreams/", f"bash {self.fpga}/run.sh"):
                self.assertNotIn(command, plan)
            execute.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_ns3_job_limit_is_forwarded_unchanged(self):
        for options, limit in [((), 24), (("-j", "8"), 8), (("--jobs", "1"), 1)]:
            with self.subTest(options=options):
                tokens = self.cli("--case", "all", "--dry-run", *options).split()
                # Main and sweep each run two backbone workloads and one AI workload.
                # Crosscheck adds a single motivation command with only two methods.
                for flag, count in (("--parallel", 8), ("--matrix-prepare-parallel", 2),
                                    ("--max-parallel", 3), ("--workers", 2)):
                    values = [tokens[i + 1] for i, token in enumerate(tokens) if token == flag]
                    self.assertEqual(values, [str(limit)] * count, flag)

    def test_invalid_selections(self):
        for args in (("--case", "scenario-1", "--method", "unknown"),
                     ("--case", "fpga", "--fpga-images", "unknown"),
                     ("--case", "ns3-main", "--fpga-images", "rebuild"),
                     ("--case", "fpga", "--process-only", "--fpga-images", "rebuild"),
                     ("--case", "all", "-j", "0"),
                     ("--case", "scenario-3", "-j", "3")):
            with self.subTest(args=args):
                self.cli(*args, "--dry-run", status=2)

    def test_bitstream_option_is_removed(self):
        self.assertNotIn("--bitstream", self.cli("--help"))
        for mode in ("prebuilt", "build"):
            with self.subTest(mode=mode):
                error = self.cli("--case", "fpga", "--bitstream", mode, "--dry-run", status=2)
                self.assertIn("unrecognized arguments: --bitstream", error)

    def images(self, case="scenario-1", source="prebuild"):
        for method in runner.VARIANTS[case]:
            folder = self.root / "bitstreams" / case / method / source
            folder.mkdir(parents=True)
            for name in runner.PAIR:
                (folder / name).write_text(method)

    def test_preflight_checks_last_pair_before_first_capture(self):
        self.images()
        self.images(source="rebuild")
        (self.root / "bitstreams/scenario-1/dt-2d2s/prebuild/hb_switch.ltx").write_bytes(b"")
        with patch("subprocess.run") as execute:
            error = self.cli("--case", "scenario-1", status=1)
            self.assertIn("dt-2d2s/prebuild/hb_switch.ltx", error)
            execute.assert_not_called()
        self.assertFalse(self.results.exists())
        self.assertFalse((self.fpga / "results").exists())

    def test_linked_or_manual_output_is_not_overwritten(self):
        self.images()
        folder = self.results / "evaluation/fpga/scenario-1/bbm"
        folder.mkdir(parents=True)
        other = self.root / "other"
        other.mkdir()
        (self.scenario / "bbm").mkdir(parents=True)
        for link in (self.scenario / "bbm/run", folder / "sram_buffer_usage.csv"):
            link.symlink_to(other)
            with self.subTest(link=link), patch("subprocess.run") as execute:
                error = self.cli("--case", "scenario-1", status=1)
                self.assertIn(str(link), error)
                execute.assert_not_called()
            link.unlink()
        manual = folder / "sram_buffer_usage.csv"
        manual.write_text("manual")
        with patch("subprocess.run") as execute:
            self.assertIn(str(folder), self.cli("--case", "scenario-1", status=1))
            execute.assert_not_called()
        self.assertEqual(manual.read_text(), "manual")

    @unittest.skipUnless((run.ROOT / "fpga/run.sh").is_file(), "Requires FPGA submodule")
    def test_verified_runtime_works_without_a_source_checkout(self):
        bundled = self.root / "bitstreams/runtime"
        manifest = run.ROOT / "scripts/fpga/runtime.sha256"
        for line in manifest.read_text().splitlines():
            _, name = line.split()
            (bundled / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run.ROOT / "fpga" / name, bundled / name)
        self.assertEqual(runner.runtime_directory(self.root, False), bundled)
        self.assertEqual(runner.runtime_directory(run.ROOT, False), run.ROOT / "fpga")
        (bundled / "run.sh").write_text("changed")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            runner.runtime_directory(self.root, False)


if __name__ == "__main__":
    unittest.main()
