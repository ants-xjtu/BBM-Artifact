"""Exercise the scenario CLI and the native FPGA script interface without hardware."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
from importlib import import_module
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from scripts.cases import FPGA
from scripts.fpga import runner
from scripts.layout import FPGA_SECTIONS, fpga_directory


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
                self.assertEqual(variant["trace_debug"], (case, method) not in {
                    ("scenario-1", "dt-2d2s"), ("scenario-4", "bbm")})
        self.assertEqual(runner.VARIANTS["scenario-3"]["route-admin"]["branch"],
                         "scenario_3_route_admin")

    def test_plans_need_no_submodules_files_or_hardware(self):
        with patch("subprocess.run") as execute:
            listing = self.cli("--list")
            for case, count in zip(FPGA, (3, 4, 5, 3)):
                self.assertIn(case, listing.splitlines())
                plan = self.cli("--case", case, "--dry-run")
                self.assertEqual(plan.count("/prebuild/hb_switch."), count)
                self.assertEqual(plan.count(f"bash {self.fpga}/run.sh"), count)
                self.assertNotIn("make all", plan)
                self.assertNotIn("ns3/", plan)
            plan = self.cli("--case", "scenario-2", "--method", "bbm", "--dry-run")
            self.assertEqual(plan.count("/prebuild/hb_switch."), 1)
            self.assertIn("scenario-2/bbm", plan)
            self.assertNotIn("scenario-2/dt", plan)
            plan = self.cli("--case", "crosscheck", "--platform", "fpga",
                            "--fpga-images", "rebuild", "--dry-run")
            self.assertEqual(plan.count("/rebuild/hb_switch."), 2)
            for method in runner.CROSSCHECK_METHODS:
                self.assertIn(f"crosscheck/{method} (rebuild)", plan)
                self.assertIn(f"bitstreams/scenario-2/{method}/rebuild/", plan)
            self.assertNotIn("scenario-2/small_dram", plan)
            self.assertIn("results/appendix/crosscheck/fpga", plan)
            plan = self.cli("--case", "all", "--dry-run")
            self.assertEqual(plan.count("+ ./run-"), 7)
            self.assertEqual(plan.count("/prebuild/hb_switch."), 17)
            self.assertEqual(plan.count(f"bash {self.fpga}/run.sh"), 17)
            self.assertEqual(plan.count(f"bash {self.fpga}/post-process.sh"), 17)
            self.assertEqual(plan.count("/.runs/crosscheck/run-<id>/"), 2)
            self.assertIn("bitstreams/scenario-3/route-admin/prebuild/", plan)
            for command in ("make all", "git checkout", ".build-"):
                self.assertNotIn(command, plan)
            plan = self.cli("--case", "all", "--process-only", "-j", "2", "--dry-run")
            self.assertEqual(plan.count("+ "), 9)
            self.assertEqual(plan.count("evaluation/ablation/summarize.py"), 2)
            self.assertNotIn("appendix/themis-sweep/summarize.py", plan)
            for scene in ("mawi-trace", "sndlib"):
                self.assertIn(f"evaluation/ns3/{scene}/bm-summary.csv", plan)
                self.assertIn(f"evaluation/ablation/{scene}/bm-summary.csv", plan)
                self.assertIn(f"appendix/themis-sweep/{scene}/bm-summary.csv", plan)
            self.assertIn("evaluation/ns3/leaf-spine-ai/ai-workload-summary.csv", plan)
            self.assertIn("appendix/themis-sweep/leaf-spine-ai/ai-workload-summary.csv", plan)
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

    @unittest.skipUnless((run.ROOT / "fpga/run.sh").is_file(), "Requires FPGA submodule")
    def test_verified_runtime_works_without_a_source_checkout(self):
        bundled = self.root / "bitstreams/runtime"
        for name in runner.RUNTIME:
            (bundled / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run.ROOT / "fpga" / name, bundled / name)
        self.assertEqual(runner.load_runtime(self.root), bundled)
        self.assertEqual(runner.load_runtime(run.ROOT), run.ROOT / "fpga")
        (bundled / "run.sh").write_text("changed")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            runner.load_runtime(self.root)

    def test_runtime_checksums_cannot_mix_releases(self):
        runner.verify_hashes(runner.LEGACY_RUNTIME, self.fpga, "runtime")
        mixed = dict(runner.LEGACY_RUNTIME)
        mixed["run.sh"] = runner.RUNTIME["run.sh"]
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            runner.verify_hashes(mixed, self.fpga, "runtime")

    @unittest.skipUnless(shutil.which("tclsh") and (run.ROOT / "fpga/hbswitch_dbg.tcl").is_file(),
                         "Requires Tcl and the FPGA submodule")
    def test_native_selectors_match_the_raw_files_for_both_capture_profiles(self):
        source = run.ROOT / "fpga"
        template = (source / "hbswitch_dbg.tcl").read_text()

        def offline_capture(work, command, *selectors):
            self.assertEqual(command, source / "run.sh")
            tcl = ["tclsh", work / "hbswitch_dbg.tcl"]
            listing = subprocess.check_output([*tcl, "--list"], text=True)
            names = {i: name.split(",")[0] for i, name in
                     (line.split(maxsplit=1) for line in listing.splitlines())}
            indices = subprocess.check_output([*tcl, "--resolve", *selectors], text=True).split()
            output = work / "results/run"
            output.mkdir(parents=True)
            for index in indices:
                (output / f"{names[index]}.csv").write_text("raw")

        for debug in (False, True):
            with self.subTest(debug=debug), patch.object(runner, "run_script", offline_capture):
                work = self.root / str(debug)
                work.mkdir()
                profile = runner.capture_script(template, debug)
                self.assertIn("Expected one XCU50 device", profile[0])
                runner.capture(source, self.root / "images", work, profile)
                raw = {p.name for p in (work / "results/run").glob("*.csv")}
                self.assertEqual(raw, set(profile[1]))
                self.assertEqual(len(raw), 50 if debug else 49)
                self.assertEqual("wbuffer_hit_cnt.csv" in raw, debug)

    @unittest.skipUnless(shutil.which("tclsh"), "Tcl interpreter unavailable")
    def test_device_guard_stops_ambiguous_or_incompatible_hardware(self):
        self.runtime()
        template = (self.root / "fpga/hbswitch_dbg.tcl").read_text()
        script, _ = runner.capture_script(template, False)
        test = self.root / "select.tcl"
        test.write_text("""
proc get_hw_targets {} {return [lindex $::argv 0]}
proc open_hw_target {target} {}
proc get_hw_devices {} {return [lindex $::argv 1]}
proc get_property {name device} {return [lindex $::argv 2]}
""" + script)
        for targets, devices, part, valid in (
            ("one", "dev", "xcu50", True),
            ("one two", "dev", "xcu50", False),
            ("one", "a b", "xcu50", False),
            ("one", "dev", "xcvu9p", False),
        ):
            with self.subTest(targets=targets, devices=devices, part=part):
                proc = subprocess.run(["tclsh", test, targets, devices, part], capture_output=True)
                self.assertEqual(proc.returncode == 0, valid, proc.stderr)

    def test_incompatible_capture_map_stops_before_programming(self):
        self.images()
        self.runtime()
        tcl = self.root / "fpga/hbswitch_dbg.tcl"
        tcl.write_text(tcl.read_text().replace('set map(51) "probe_51"', ""))
        with patch("subprocess.run") as execute:
            self.assertIn("Incomplete ILA probe map", self.cli("--case", "scenario-1", status=1))
            execute.assert_not_called()

    def runtime(self):
        # Stand in for both native shell scripts. The capture stage checks which
        # pair was selected and follows the debug flag in its private Tcl copy.
        runtime = self.fpga
        for name in runner.RUNTIME:
            path = runtime / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# fixture\n")
        (runtime / "hbswitch_dbg.tcl").write_text(
            "open_hw_target [lindex [get_hw_target] 0]\nset trace_debug true\n" +
            "".join(f'set map({i}) "probe_{i}"\n' for i in range(3, 53)))
        (runtime / "run.sh").write_text("""set -e
test "$BASH_SOURCE" = "$TEST_FPGA_ROOT/run.sh"
[[ "$PWD" = "$TEST_FPGA_ROOT/results/"* ]]
test scripts -ef "$TEST_FPGA_ROOT/scripts"
test -L results
method=$(basename "$(readlink -f results)")
test "$(cat fpga/hb_switch.bit)" = "$method"
cmp fpga/hb_switch.bit fpga/hb_switch.ltx
mkdir -p results/run
end=51
if grep -q 'set trace_debug true' hbswitch_dbg.tcl; then end=52; fi
if [[ "$FAIL_METHOD" = "$method" ]]; then end=5; fi
for ((i=3; i<=end; i++)); do echo raw > "results/run/probe_$i.csv"; done
""")
        (runtime / "post-process.sh").write_text("""set -e
[[ "$PWD" = "$TEST_FPGA_ROOT/results/"* ]]
if [[ -f "$TEST_FPGA_ROOT/post-process.sh" ]]; then
    test "$BASH_SOURCE" = "$TEST_FPGA_ROOT/post-process.sh"
    test scripts -ef "$TEST_FPGA_ROOT/scripts"
fi
test "$1" = -o
test "$2" -ef results
test -s results/run/probe_51.csv
mkdir -p "$2"
cd "$2"
for name in ila_raw voq_state sram_buffer_usage dram_buffer_usage tm_dropped_pkts \
            sram_voq_len dram_voq_len dram_total_throughput dram_write_throughput dram_read_throughput
do echo decoded > "$name.csv"; done
echo 'Sample in Buffer,cell_tx,port_tx' > port.csv
echo 'Sample in Buffer,voq_len_0,voq_len_1,voq_len_2,voq_len_3' > voq_len.csv
samples=40000
if [[ "$PWD" = */scenario-2/* || "$PWD" = */crosscheck/* ]]; then
    samples=120001
    for memory in sram dram; do
        echo "Sample in Buffer,${memory}_usage" > "${memory}_buffer_usage.csv"
        awk 'BEGIN {for (i=0; i<=120000; i++) print i ",1"}' >> "${memory}_buffer_usage.csv"
    done
    for op in read write; do
        echo "time,completed_ops,throughput_gbps" > "dram_${op}_throughput.csv"
        awk 'BEGIN {for (i=0; i<300; i++) print i ",1,4.096"}' >> "dram_${op}_throughput.csv"
    done
fi
awk -v n="$samples" 'BEGIN {for (i=1; i<=n; i++) print i ",1,0"}' >> port.csv
awk -v n="$samples" 'BEGIN {for (i=1; i<=n; i++) print i ",1,1,1,1"}' >> voq_len.csv
""")
        self.enterContext(patch.dict(runner.RUNTIME, {
            name: hashlib.sha256((runtime / name).read_bytes()).hexdigest() for name in runner.RUNTIME
        }))
        self.enterContext(patch.dict(os.environ, TEST_FPGA_ROOT=str(runtime)))
        self.enterContext(patch.object(shutil, "which", return_value="/mock/vivado"))

    def disable_runtime(self):
        for name in ("run.sh", "post-process.sh", "hbswitch_dbg.tcl", "scripts"):
            (self.fpga / name).rename(self.root / f"unused-{name}")

    def test_process_only_reuses_raw_captures_without_hardware_or_images(self):
        self.images()
        self.runtime()
        self.cli("--case", "scenario-1")
        original = self.scenario.resolve(strict=True)
        stale = original / "bbm/ila_raw.csv"
        stale.write_text("stale")
        self.disable_runtime()
        (self.root / "bitstreams").rename(self.root / "unused-bitstreams")
        with patch.object(shutil, "which", return_value=None), \
                patch.object(runner, "capture", side_effect=AssertionError):
            self.cli("--case", "scenario-1", "--process-only")
            first = self.scenario.resolve(strict=True)
            self.assertNotEqual(first, original)
            self.cli("--case", "scenario-1", "--process-only")
            self.assertNotEqual(self.scenario.resolve(strict=True), first)
        self.assertEqual(stale.read_text(), "stale")
        for method in runner.VARIANTS["scenario-1"]:
            raw = Path(method) / "run/probe_51.csv"
            self.assertTrue((self.scenario / raw).samefile(original / raw))
            self.assertEqual((self.scenario / method / "ila_raw.csv").read_text(), "decoded\n")

    def test_process_only_requires_a_published_run(self):
        with patch("subprocess.run") as execute:
            error = self.cli("--case", "scenario-2", "--process-only", status=1)
            self.assertIn("No saved FPGA run", error)
            self.assertIn("fpga/results/scenario-2", error)
            execute.assert_not_called()
        self.assertFalse(self.results.exists())

    def test_process_only_reads_legacy_raw_captures_without_changing_old_results(self):
        self.runtime()
        legacy = self.results / "fpga-runs/scenario-1/run-previous"
        template = (self.fpga / "hbswitch_dbg.tcl").read_text()
        for method, variant in runner.VARIANTS["scenario-1"].items():
            saved = legacy / method
            raw = saved / "results/run"
            raw.mkdir(parents=True)
            for name in runner.RUNTIME:
                (saved / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.fpga / name, saved / name)
            script, probes = runner.capture_script(template, variant["trace_debug"])
            (saved / "hbswitch_dbg.tcl").write_text(script)
            for name in probes:
                (raw / name).write_text("raw\n")
        current = legacy.parent / "current"
        current.symlink_to(legacy.name)
        self.disable_runtime()
        self.cli("--case", "scenario-1", "--process-only")
        self.assertEqual(current.resolve(), legacy)
        self.assertEqual(set(legacy.parent.iterdir()), {current, legacy})
        for method in runner.VARIANTS["scenario-1"]:
            self.assertTrue((legacy / method / "results/run/probe_51.csv").is_file())
            self.assertTrue((self.scenario / method / "run/probe_51.csv").is_file())
            self.assertTrue((self.scenario / method / "port.csv").is_file())

    def test_failed_reprocessing_preserves_published_results(self):
        self.images()
        self.runtime()
        self.cli("--case", "scenario-1")
        original = self.scenario.resolve(strict=True)
        (original / "dt/run/probe_51.csv").unlink()
        error = self.cli("--case", "scenario-1", "--process-only", status=1)
        self.assertIn("dt/run/probe_51.csv", error)
        self.assertEqual(self.scenario.resolve(), original)
        self.disable_runtime()
        (original / ".decoder/post-process.sh").write_text("exit 1")
        with patch("subprocess.run") as execute:
            error = self.cli("--case", "scenario-1", "--process-only", status=1)
            self.assertIn("decoder checksum mismatch", error)
            execute.assert_not_called()
        self.assertEqual(self.scenario.resolve(), original)
        self.assertTrue((self.scenario / "dt/port.csv").is_file())

    def test_full_scenario_and_failed_rerun_keep_consistent_results(self):
        self.images()
        self.runtime()
        standalone = self.fpga / "results/run/untouched.csv"
        standalone.parent.mkdir(parents=True)
        standalone.write_text("manual")
        self.cli("--case", "scenario-1")
        original = self.scenario.resolve(strict=True)
        self.assertEqual(original.parent, self.fpga / "results/.runs/scenario-1")
        self.assertFalse(self.results.exists())
        for section in FPGA_SECTIONS:
            self.assertEqual(fpga_directory(self.results, "scenario-1", section), self.scenario)
        for method, count in (("bbm", 50), ("dt", 50), ("dt-2d2s", 49)):
            self.assertEqual(len(list((self.scenario / method / "run").glob("*.csv"))), count)
            self.assertTrue((self.scenario / method / "port.csv").is_file())
            for name in runner.RUNTIME:
                self.assertFalse((self.scenario / method / name).exists())
        with patch.dict(os.environ, FAIL_METHOD="dt"):
            error = self.cli("--case", "scenario-1", "--force", status=1)
            self.assertIn("dt/run/probe_6.csv", error)
        self.assertEqual(self.scenario.resolve(), original)
        self.cli("--case", "scenario-1", "--force")
        self.assertNotEqual(self.scenario.resolve(), original)
        self.assertTrue((original / "bbm/port.csv").is_file())
        self.assertEqual(standalone.read_text(), "manual")
        self.assertFalse(self.results.exists())
        self.assertFalse(list(original.parent.glob("run-*/.work-*")))

    def test_old_build_capture_can_be_reprocessed_but_needs_prebuilt_recapture(self):
        self.images()
        self.runtime()
        self.cli("--case", "scenario-1")
        record = self.scenario / "bbm/.capture.json"
        metadata = json.loads(record.read_text())
        self.assertEqual(metadata["mode"], "prebuilt")
        metadata["mode"] = "build"
        record.write_text(json.dumps(metadata))
        with patch.object(runner, "capture", wraps=runner.capture) as capture:
            self.cli("--case", "scenario-1", "--process-only")
            capture.assert_not_called()
            self.assertEqual(json.loads(record.read_text())["mode"], "build")
            self.cli("--case", "scenario-1")
            capture.assert_called_once()
            self.assertEqual(capture.call_args.args[1], self.root / "bitstreams/scenario-1/bbm/prebuild")
            self.assertEqual(json.loads(record.read_text())["mode"], "prebuilt")

    def test_image_selection_keeps_reviewer_and_local_captures_separate(self):
        self.images()
        self.runtime()
        args = ("--case", "scenario-1", "--method", "bbm")
        local = (*args, "--fpga-images", "rebuild")
        images = self.root / "bitstreams/scenario-1/bbm"
        record = self.fpga / "results/.runs/scenario-1/.available/bbm/.capture.json"
        with patch.object(runner, "capture", wraps=runner.capture) as capture:
            self.cli(*args)
            self.assertEqual(capture.call_args.args[1], images / "prebuild")
            metadata = json.loads(record.read_text())
            self.assertEqual(metadata.pop("image_source"), "prebuild")
            # A capture saved before the split still works with the reviewer pair.
            record.write_text(json.dumps(metadata))
            self.cli(*args)
            self.assertIn("bbm/rebuild/hb_switch.bit", self.cli(*local, status=1))
            self.assertEqual(capture.call_count, 1)

            self.images(source="rebuild")
            self.cli(*local)
            self.assertEqual(capture.call_args.args[1], images / "rebuild")
            self.cli(*local)
            self.cli(*args, "--process-only")
            self.assertEqual(capture.call_count, 2)
            self.assertEqual(json.loads(record.read_text())["image_source"], "rebuild")
            self.cli(*args)
            self.assertEqual(capture.call_count, 3)
            self.assertEqual(capture.call_args.args[1], images / "prebuild")

    def test_interrupted_initial_capture_resumes_with_missing_methods(self):
        self.images()
        self.runtime()
        with patch.dict(os.environ, FAIL_METHOD="dt"), self.assertRaises(FileNotFoundError):
            runner.run_fpga(self.root, ("scenario-1",))
        self.assertFalse(self.scenario.exists())
        partial = (self.fpga / "results/.runs/scenario-1/.available").resolve(strict=True)
        self.assertTrue((partial / "bbm/.capture.json").is_file())
        self.assertFalse((partial / "dt/.capture.json").exists())
        with patch.object(runner, "capture", wraps=runner.capture) as capture:
            runner.run_fpga(self.root, ("scenario-1",))
            self.assertEqual(capture.call_count, 2)
        self.assertTrue((self.scenario / "bbm/port.csv").samefile(partial / "bbm/port.csv"))
        self.assertTrue((self.scenario / "dt/run/probe_52.csv").is_file())

    def test_method_cache_collects_only_missing_or_changed_firmware(self):
        self.images()
        self.runtime()

        def collect(*methods, **kwargs):
            runner.run_fpga(self.root, ("scenario-1",), methods=methods or None, **kwargs)

        with patch.object(runner, "capture", wraps=runner.capture) as capture:
            collect("bbm")
            self.assertFalse(self.scenario.exists())
            partial = (self.fpga / "results/.runs/scenario-1/.available").resolve(strict=True)
            self.assertTrue((partial / "bbm/port.csv").is_file())
            self.assertFalse((partial / "dt").exists())
            collect("bbm")
            self.assertEqual(capture.call_count, 1)
            with patch.object(shutil, "which", return_value=None):
                self.cli("--case", "scenario-1", "--method", "bbm", "--process-only")
            refreshed = (partial.parent / ".available").resolve(strict=True)
            self.assertTrue((refreshed / "bbm/run/probe_51.csv").samefile(partial / "bbm/run/probe_51.csv"))
            self.assertFalse(self.scenario.exists())
            collect("dt")
            self.assertFalse(self.scenario.exists())
            collect("dt-2d2s")
            self.assertEqual(capture.call_count, 3)
            self.assertTrue((self.scenario / "bbm/port.csv").samefile(refreshed / "bbm/port.csv"))
            published = self.scenario.resolve(strict=True)
            with patch.object(shutil, "which", return_value=None):
                collect()
            self.assertEqual(self.scenario.resolve(strict=True), published)
            self.assertEqual(capture.call_count, 3)
            collect("dt", force=True)
            self.assertEqual(capture.call_count, 4)
            self.assertFalse((self.scenario / "dt/port.csv").samefile(published / "dt/port.csv"))
            self.assertTrue((self.scenario / "bbm/port.csv").samefile(published / "bbm/port.csv"))
            (self.scenario / "bbm/run/probe_52.csv").unlink()
            collect()
            self.assertEqual(capture.call_count, 5)
            with patch.dict(runner.VARIANTS["scenario-1"]["dt"], commit="a" * 40):
                collect()
            self.assertEqual(capture.call_count, 6)
            (self.root / "bitstreams/scenario-1/bbm/prebuild/hb_switch.ltx").write_text("wrong probes")
            self.assertIn("bbm/prebuild/hb_switch.", self.cli("--case", "scenario-1", "--dry-run"))

    def test_crosscheck_measures_only_the_pair_in_an_independent_history(self):
        self.images("scenario-2")
        self.runtime()
        directory = self.results / "appendix/crosscheck/fpga"
        for method in runner.CROSSCHECK_METHODS:
            (directory / method).mkdir(parents=True)
            (directory / method / ".gitkeep").touch()
        scenario = self.fpga / "results/scenario-2"

        def collect(**kwargs):
            runner.run_fpga(self.root, ("scenario-2",), **kwargs)

        with patch.object(runner, "capture", wraps=runner.capture) as capture:
            collect(crosscheck=True)
            self.assertEqual(capture.call_count, 2)
            self.assertFalse(scenario.exists())
            original = (directory / ".current").resolve(strict=True)
            self.assertEqual(original.parent, self.fpga / "results/.runs/crosscheck")
            self.assertFalse((self.fpga / "results/.runs/scenario-2").exists())
            for method in runner.CROSSCHECK_METHODS:
                record = json.loads((original / method / ".capture.json").read_text())
                self.assertEqual(record["case"], "crosscheck")
                self.assertTrue((directory / method / ".gitkeep").is_file())
                for name in runner.COMPARISON:
                    self.assertTrue((directory / method / name).samefile(original / method / name))
            collect(crosscheck=True)
            self.assertEqual(capture.call_count, 2)
            with patch.dict(os.environ, FAIL_METHOD="dt"), self.assertRaises(FileNotFoundError):
                collect(crosscheck=True, force=True)
            self.assertEqual((directory / ".current").resolve(strict=True), original)
            capture.reset_mock()
            collect()
            self.assertEqual(capture.call_count, 4)
            self.assertEqual((directory / ".current").resolve(strict=True), original)
            for method in runner.CROSSCHECK_METHODS:
                for name in ("run/probe_51.csv", *runner.COMPARISON):
                    self.assertFalse((scenario / method / name).samefile(original / method / name))
            published = scenario.resolve(strict=True)
            with patch.object(shutil, "which", return_value=None):
                collect(crosscheck=True, process_only=True)
            self.assertEqual(capture.call_count, 4)
            refreshed = (directory / ".current").resolve(strict=True)
            self.assertNotEqual(refreshed, original)
            self.assertTrue((refreshed / "bbm/run/probe_51.csv").samefile(original / "bbm/run/probe_51.csv"))
            self.assertEqual(scenario.resolve(strict=True), published)

    def test_crosscheck_replaces_old_scenario_links_only_after_an_independent_capture(self):
        self.images("scenario-2")
        self.runtime()
        self.cli("--case", "scenario-2")
        scenario = self.fpga / "results/scenario-2"
        published = scenario.resolve(strict=True)
        directory = self.results / "appendix/crosscheck/fpga"
        # Emulate the original publisher, whose .current pointed into Scenario 2.
        for method in runner.CROSSCHECK_METHODS:
            (directory / method).mkdir(parents=True)
            for name in runner.COMPARISON:
                (directory / method / name).symlink_to(Path("../.current") / method / name)
        runner.switch_link(directory / ".current", published)
        args = ("--case", "crosscheck", "--platform", "fpga")
        with patch.object(runner, "capture", wraps=runner.capture) as capture:
            error = self.cli(*args, "--process-only", status=1)
            self.assertIn("No saved FPGA run", error)
            self.assertIn("Run --case crosscheck", error)
            capture.assert_not_called()
            self.assertEqual((directory / ".current").resolve(strict=True), published)
            self.cli(*args)
            self.assertEqual(capture.call_count, 2)
            self.cli("--case", "scenario-2")
            self.assertEqual(capture.call_count, 2)
        self.assertEqual(scenario.resolve(strict=True), published)
        self.assertEqual((published.parent / ".available").resolve(strict=True), published)
        comparison = (directory / ".current").resolve(strict=True)
        self.assertEqual(comparison.parent, self.fpga / "results/.runs/crosscheck")
        for method in runner.CROSSCHECK_METHODS:
            for name in runner.COMPARISON:
                self.assertTrue((directory / method / name).samefile(comparison / method / name))
                self.assertFalse((directory / method / name).samefile(published / method / name))

    def test_crosscheck_never_overwrites_manual_inputs(self):
        directory = self.results / "appendix/crosscheck/fpga"
        (directory / "bbm").mkdir(parents=True)
        manual = directory / "bbm/sram_buffer_usage.csv"
        manual.write_text("manual")
        with patch.object(runner, "capture", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "manual FPGA comparison"):
                runner.run_fpga(self.root, ("scenario-2",), crosscheck=True)
            with self.assertRaisesRegex(ValueError, "manual FPGA comparison"):
                runner.run_fpga(self.root, ("scenario-2",), crosscheck=True, force=True)
            self.assertEqual(manual.read_text(), "manual")
            with patch.object(runner, "validate_comparison") as validate:
                runner.run_fpga(self.root, ("scenario-2",), crosscheck=True)
                validate.assert_called_once_with(directory)
        self.assertEqual(manual.read_text(), "manual")

    def test_manual_results_are_protected(self):
        self.images()
        self.runtime()
        self.scenario.mkdir(parents=True)
        other = self.root / "manual"
        other.mkdir()
        (self.scenario / "dt").symlink_to(other)
        with patch.object(runner, "capture") as capture:
            self.assertIn("existing FPGA capture", self.cli("--case", "scenario-1", status=1))
            capture.assert_not_called()
        self.assertEqual((self.scenario / "dt").resolve(), other)
        self.assertFalse(list(other.iterdir()))

    def test_foreign_scenario_link_is_not_replaced(self):
        self.images()
        self.runtime()
        other = self.root / "run-manual"
        other.mkdir()
        self.scenario.parent.mkdir(parents=True)
        self.scenario.symlink_to(other, target_is_directory=True)
        with patch("subprocess.run") as execute:
            error = self.cli("--case", "scenario-1", status=1)
            self.assertIn("Unexpected FPGA run link", error)
            execute.assert_not_called()
        self.assertEqual(self.scenario.resolve(), other)
        self.assertFalse(list(other.iterdir()))


if __name__ == "__main__":
    unittest.main()
