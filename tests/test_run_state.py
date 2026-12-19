"""Per-point restart tests using small native-format files and no simulations."""

from contextlib import redirect_stderr
import hashlib
import io
import json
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

    def test_signature_ignores_batch_shape_but_tracks_actual_inputs(self):
        def signature(*args, load=20):
            return state.signature(self.ns3, "mawi-trace", "bbm", load, args)

        first = signature("--parallel", "1", "--baseline-bm", "bbm", "--start-load-percent", "20")
        self.assertEqual(first, signature("--parallel=9", "--baseline-bm", "bbm dt", "--start-load-percent", "10"))
        self.assertNotEqual(first, signature("--pkt-size", "996"))
        self.assertNotEqual(first, signature(load=30))
        traces = self.example / state.BACKBONE / "traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us"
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

    def test_sndlib_content_cache_tracks_all_720_epochs_and_converter(self):
        epochs = self.example / "sndlib/directed-brain-1hour-over-375day"
        path = write(epochs / "demandMatrix_1min_20120930-2300_brain.xml", "last")
        before = state.sndlib_matrix_id(self.ns3)
        write(epochs / "demandMatrix_1min_20121001-0000_brain.xml", "next")
        self.assertEqual(before, state.sndlib_matrix_id(self.ns3))
        write(path, "updated")
        after = state.sndlib_matrix_id(self.ns3)
        self.assertNotEqual(before, after)
        write(self.example / "tools/convert-sndlib-xml-to-backbone-matrix.py", "# update")
        self.assertNotEqual(after, state.sndlib_matrix_id(self.ns3))

    def backbone(self, directory, name):
        write(directory / f"tm-stats-{name}.csv",
              "time,sram_buffered_bytes,dram_buffered_bytes,total_dropped_pkts\n1,2,3,4\n")
        write(directory / "stats" / f"voq-stats-{name}.csv",
              "time,port,priority,sram_unique_dequeue_pkts,dram_unique_dequeue_pkts\n1,1,7,1,0\n")
        return write(directory / "flow-monitor" / f"flow-monitor-{name}.xml",
                     '<FlowMonitor><FlowStats><Flow txPackets="1" rxPackets="1"/>'
                     '</FlowStats></FlowMonitor>\n')

    def test_mawi_checks_native_manifest_and_truncated_flow_monitor(self):
        run = self.ns3 / "bbm/20%"
        xml = self.backbone(run, "star-sim-backbone-trace")
        manifest = dict(schema=1, bm="bbm", load_percent=20.0, target_gbps=10,
                        command=["sim", "--bm=bbm"], binary_sha256="a", topology_sha256="b",
                        trace_dir="/traces/20%", trace_sha256="c")
        encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        manifest.update(completed_at="2026-12-10", signature=hashlib.sha256(encoded).hexdigest())
        marker = write(run / "run-complete.json", json.dumps(manifest))
        self.assertTrue(state.valid_outputs(run, "mawi-trace"))
        write(marker, json.dumps(dict(manifest, trace_sha256="changed")))
        self.assertFalse(state.valid_outputs(run, "mawi-trace"))
        write(marker, json.dumps(manifest))
        write(xml, xml.read_text()[:-10])
        self.assertFalse(state.valid_outputs(run, "mawi-trace"))

    def test_sndlib_requires_status_and_matching_input_matrix(self):
        run = self.ns3 / "bbm/50G-20%"
        self.backbone(run, "star-sim-backbone-matrix-random-brain-50G-20pct-bbm")
        matrix = write(run / "input-matrix.txt", "num_ports 128\n")
        digest = hashlib.sha256(matrix.read_bytes()).hexdigest()
        write(run / "reproducibility-config.txt", "case_id=bbm\nsimulator_bm=bbm\n"
              f"aggregate_epoch_count=720\nmatrix_file_sha256={digest}\n")
        status = write(run / "case.status", "FAILED\n")
        self.assertFalse(state.valid_outputs(run, "sndlib"))
        write(status, "OK\n")
        self.assertTrue(state.valid_outputs(run, "sndlib"))
        write(matrix, "changed\n")
        self.assertFalse(state.valid_outputs(run, "sndlib"))

    @unittest.skipUnless(Path("ns3/examples/hybrid-buffer/tools/summarize_leaf_spine_ai_workload.py").is_file(),
                         "requires the native ns-3 workload reader")
    def test_ai_requires_two_complete_groups_and_all_switches(self):
        run = self.ns3 / "8x16x8-400g/alltoallv-leaf-balanced64-skew08-msg32mb/bbm"
        write(run / "reproducibility-config.txt", "case_id=bbm\nleaf_bm=bbm\nspine_bm=bbm\n")
        switches = write(run / "switch-summary-test.csv", "role,index,arrived_pkts,dropped_pkts\n" +
                         "".join(f"{role},{i},10,1\n" for role, count in (("spine", 8), ("leaf", 16))
                                 for i in range(count)))
        write(run / "ai-flows-test.csv", "round,group_id,src_server_id,dst_server_id,size_bytes\n" +
              "".join(f"1,{g},{i},{j},12\n" for g in (0, 1)
                      for i in range(64) for j in range(64) if i != j))
        jcts = write(run / "ai-jct-test.csv",
                     "round,group_id,start_time_ns,completion_time_ns,jct_ns,workload_type\n"
                     "1,0,0,1,1,AllToAllV\n1,1,0,2,2,AllToAllV\n")
        self.assertTrue(state.valid_outputs(run, "leaf-spine-ai"))
        with redirect_stderr(io.StringIO()):
            complete = jcts.read_text()
            write(jcts, complete.rsplit("\n", 2)[0] + "\n")
            self.assertFalse(state.valid_outputs(run, "leaf-spine-ai"))
            write(jcts, complete)
            switches.unlink()
            self.assertFalse(state.valid_outputs(run, "leaf-spine-ai"))

    @unittest.skipUnless(Path("ns3/examples/hybrid-buffer/tools/summarize_motivation_crosscheck.py").is_file(),
                         "requires the native ns-3 crosscheck reader")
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
        self.assertTrue(state.valid_outputs(run, state.MOTIVATION))
        self.assertFalse(state.reusable(run, "first", state.MOTIVATION))
        state.record(run, "first", state.MOTIVATION)
        self.assertTrue(state.reusable(run, "first", state.MOTIVATION))
        self.assertFalse(state.reusable(run, "second", state.MOTIVATION))
        with patch.object(Path, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                state.record(run, "second", state.MOTIVATION)
        self.assertTrue(state.reusable(run, "first", state.MOTIVATION))
        self.assertEqual({p.name for p in run.iterdir()}, {"sram", "dram", state.MARKER})
        write(rates, rates.read_text() + "1e-6,2e-6,1,2\n")
        self.assertFalse(state.reusable(run, "first", state.MOTIVATION))
        write(run / state.MARKER, "{")
        self.assertFalse(state.reusable(run, "first", state.MOTIVATION))
        write(run / "run.log", "simulation started")
        self.assertFalse(state.valid_outputs(run, state.MOTIVATION))
