"""Per-point restart tests using small native-format files and no simulations."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.execution import state


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="ascii")
    return path


class RunStateTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ns3 = Path(temp.name)
        self.example = self.ns3 / "examples/hybrid-buffer"
        self.archive = self.example / state.BACKBONE / "workload-archive"

    def test_signature_ignores_batch_shape_but_tracks_actual_inputs(self):
        def signature(*args, load=20):
            return state.signature(self.ns3, "mawi-trace", "bbm", load, args)

        first = signature("--parallel", "1", "--baseline-bm", "bbm", "--start-load-percent", "20")
        self.assertEqual(first, signature("--parallel=9", "--baseline-bm", "bbm dt", "--start-load-percent", "10"))
        self.assertNotEqual(first, signature("--pkt-size", "996"))
        self.assertNotEqual(first, signature(load=30))
        variant = "50G-400us-400us/prefix-ecmp-8way-timeslice-400us"
        traces = self.archive / "mawi-trace" / variant
        write(self.example / state.BACKBONE / "traces" / variant / "20%/trace-00.csv", "unused")
        write(traces / "30%/trace-00.csv", "other")
        self.assertEqual(first, signature())
        for path in (traces / "20%/trace-00.csv", self.ns3 / "run-star-sim-backbone-pcap-trace.sh",
                     self.example / state.BACKBONE / "scenarios/topologyBackBoneStar128x50G.yaml",
                     self.example / state.BACKBONE / "scenarios/hbmStar32Ch.yaml",
                     self.example / state.BACKBONE / "star-sim-backbone-trace.cc",
                     self.ns3 / "build/examples/hybrid-buffer/ns3.37-star-sim-backbone-trace-optimized"):
            with self.subTest(path=path):
                previous = signature()
                write(path, "original").chmod(0o755)
                self.assertNotEqual(previous, signature())
                previous = signature()
                write(path, "changed")
                self.assertNotEqual(previous, signature())
        with patch.dict(os.environ, NS_GLOBAL_VALUE="RngRun=42"):
            changed = signature()
        self.assertNotEqual(changed, signature())

    def test_sndlib_signature_tracks_only_the_selected_precomputed_matrix(self):
        def signature():
            return state.signature(self.ns3, "sndlib", "bbm", 20, ())

        inputs = self.archive / "sndlib"
        path = write(inputs / "50G-20%/matrix.txt", "original")
        before = signature()
        write(inputs / "50G-30%/matrix.txt", "other")
        epochs = self.example / "sndlib/directed-brain-1hour-over-375day"
        write(epochs / "demandMatrix_1min_20120901-0000_brain.xml", "unused")
        write(self.example / "tools/convert-sndlib-xml-to-backbone-matrix.py", "# update")
        self.assertEqual(before, signature())
        write(path, "updated")
        self.assertNotEqual(before, signature())

    def test_shared_inputs_are_scanned_once_per_batch_and_backbone_load(self):
        for kind, loads in (("sndlib", 2), ("leaf-spine-ai", 1), ("mawi-trace", 2)):
            with self.subTest(kind=kind), patch.object(state, "_inputs", wraps=state._inputs) as scan:
                inputs = {}
                for method in ("bbm", "dt"):
                    for point in (20, 30):
                        state.signature(self.ns3, kind, method, point, (), input_cache=inputs)
                self.assertEqual(scan.call_count, loads)
                state.signature(self.ns3, kind, "bbm", 20, (), input_cache={})
                self.assertEqual(scan.call_count, loads + 1)

    def backbone(self, directory, name):
        write(directory / f"tm-stats-{name}.csv", "counters")
        write(directory / "stats" / f"voq-stats-{name}.csv", "queues")
        return write(directory / "flow-monitor" / f"flow-monitor-{name}.xml", "flows")

    def test_mawi_requires_native_completion_and_tracks_changed_results(self):
        run = self.ns3 / "bbm/20%"
        xml = self.backbone(run, "star-sim-backbone-trace")
        with self.assertRaises(ValueError):
            state.record(run, "first", "mawi-trace")
        marker = write(run / "run-complete.json", "{}")
        state.record(run, "first", "mawi-trace")
        self.assertTrue(state.reusable(run, "first", "mawi-trace"))
        write(marker, '{"completed_at":"updated"}')
        self.assertFalse(state.reusable(run, "first", "mawi-trace"))
        state.record(run, "second", "mawi-trace")
        write(xml, "")
        self.assertFalse(state.reusable(run, "second", "mawi-trace"))
        with self.assertRaises(ValueError):
            state.record(run, "third", "mawi-trace")

    def test_sndlib_requires_success_and_tracks_matrix_changes(self):
        run = self.ns3 / "bbm/50G-20%"
        self.backbone(run, "star-sim-backbone-matrix-random-brain-50G-20pct-bbm")
        matrix = write(run / "input-matrix.txt", "num_ports 128")
        write(run / "reproducibility-config.txt", "case_id=bbm")
        status = write(run / "case.status", "FAILED")
        with self.assertRaises(ValueError):
            state.record(run, "first", "sndlib")
        write(status, "OK")
        state.record(run, "first", "sndlib")
        self.assertTrue(state.reusable(run, "first", "sndlib"))
        write(matrix, "changed")
        self.assertFalse(state.reusable(run, "first", "sndlib"))

    def test_ai_tracks_finished_runs_without_parsing_or_resummarizing_tables(self):
        run = self.ns3 / "8x16x8-400g/alltoallv-leaf-balanced64-skew08-msg32mb/bbm"
        write(run / "reproducibility-config.txt", "case_id=bbm")
        log = write(run / "run.log", "Simulation Done at sim time: 1 ms")
        for prefix in ("ai-flows", "ai-jct", "switch-summary"):
            write(run / f"{prefix}-test.csv", "measurements")
        with self.assertRaises(ValueError):
            state.record(run, "first", "leaf-spine-ai")
        write(log, "[Tracker] All rounds completed.\nSimulation Done at sim time: 1 ms")
        state.record(run, "first", "leaf-spine-ai")
        with patch.object(Path, "open", autospec=True, side_effect=Path.open) as opened:
            self.assertTrue(state.reusable(run, "first", "leaf-spine-ai"))
            self.assertEqual([c.args[0] for c in opened.call_args_list], [run / state.MARKER])
        extra = write(run / "ai-jct-other.csv", "other job")
        self.assertFalse(state.reusable(run, "first", "leaf-spine-ai"))
        extra.unlink()
        (run / "switch-summary-test.csv").unlink()
        self.assertFalse(state.reusable(run, "first", "leaf-spine-ai"))

    def test_record_requires_valid_outputs_and_rejects_stale_or_failed_updates(self):
        run = self.ns3 / "bbm"
        for memory in ("sram", "dram"):
            write(run / memory / f"{memory}-buffer-usage-star-sim-test-05-bbm.csv",
                  f"time,allocated_{memory}_bytes\n1e-6,16\n")
        with self.assertRaises(ValueError):
            state.record(run, "first", state.MOTIVATION)
        self.assertFalse((run / state.MARKER).exists())
        rates = write(run / "dram/dram-throughput-star-sim-test-05-bbm.csv",
                      "start,end,read_rate,write_rate\n0,1e-6,1,2\n")
        write(run / "run.log", "Simulation Done at sim time: 1 ms")
        self.assertFalse(state.reusable(run, "first", state.MOTIVATION))
        state.record(run, "first", state.MOTIVATION)
        self.assertTrue(state.reusable(run, "first", state.MOTIVATION))
        self.assertFalse(state.reusable(run, "second", state.MOTIVATION))
        with patch.object(Path, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                state.record(run, "second", state.MOTIVATION)
        self.assertTrue(state.reusable(run, "first", state.MOTIVATION))
        self.assertEqual({p.name for p in run.iterdir()}, {"sram", "dram", "run.log", state.MARKER})
        write(rates, rates.read_text() + "1e-6,2e-6,1,2\n")
        self.assertFalse(state.reusable(run, "first", state.MOTIVATION))
        write(run / state.MARKER, "{")
        self.assertFalse(state.reusable(run, "first", state.MOTIVATION))
        write(run / "run.log", "simulation started")
        with self.assertRaises(ValueError):
            state.record(run, "third", state.MOTIVATION)
