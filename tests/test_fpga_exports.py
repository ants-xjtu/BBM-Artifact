"""Exercise the decoded FPGA experiment layout without raw ILA or summary files."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import matplotlib.pyplot as plt
import pandas as pd

import plot
from scripts.common import plotting
from scripts.common.fpga.data import read_dropped, read_usage
from scripts.common.fpga.renderers import render_bandwidth
from scripts.common.fpga.summarize import _write_buffer_summary
from scripts.layout import MOTIVATION


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dt = self.root / "dt"
        self.dt.mkdir()
        for tier in ("sram", "dram"):
            (self.dt / f"{tier}_buffer_usage.csv").write_text(
                f"Sample in Buffer,{tier}_usage\n1,0\n2,16\n3,32\n"
            )
        (self.dt / "tm_dropped_pkts.csv").write_text(
            "Sample in Buffer,total_dropped_pkt\n1,0\n2,10\n3,10\n"
        )
        (self.dt / "dropped_pkts.csv").write_text(
            "Sample in Buffer,dropped_pkt_0,dropped_pkt_1\n1,0,0\n2,1,2\n3,1,2\n"
        )

    def test_tm_total_is_decimal_and_preserves_first_sample(self):
        dropped = read_dropped(self.dt)
        self.assertEqual(dropped.clk.tolist(), [1, 2, 3])
        self.assertEqual(dropped.n_dropped.tolist(), [0, 10, 10])
        _write_buffer_summary(self.dt, self.root)
        self.assertEqual(read_dropped(self.root).dropped_bytes.tolist(), [0, 81920, 81920])

    def test_native_counters_take_precedence_over_an_older_summary(self):
        (self.dt / "buffer-summary.csv").write_text("stale")
        self.assertEqual(read_dropped(self.dt).n_dropped.tolist(), [0, 10, 10])
        for memory in ("sram", "dram"):
            self.assertEqual(read_usage(self.dt, memory).out.tolist(), [0, 16, 32])

    def test_scenario_exports_allow_only_unused_counters_to_be_absent(self):
        (self.dt / "tm_dropped_pkts.csv").unlink()
        _write_buffer_summary(self.dt, self.root, case="scenario-1")
        table = pd.read_csv(self.root / "buffer-summary.csv")
        self.assertEqual(list(table), ["sample", "sram_cells", "dram_cells"])
        with self.assertRaises(FileNotFoundError):
            _write_buffer_summary(self.dt, self.root, case="scenario-2")
        bbm = self.root / "bbm"
        bbm.mkdir()
        _write_buffer_summary(bbm, bbm, case="scenario-2")
        self.assertFalse((bbm / "buffer-summary.csv").exists())
        with self.assertRaises(FileNotFoundError):
            _write_buffer_summary(bbm, bbm, case="scenario-3")

    def test_mixed_capture_preserves_sample_zero_in_archive(self):
        for stem in ("sram_usage", "dram_usage", "total_dropped_pkt"):
            (self.dt / f"{stem}.csv").write_text(
                "Sample in Buffer,start_traffic,out_reg[31:0]\nRadix - UNSIGNED,HEX,HEX\n"
                "0,1,00000000\n1,1,00000000\n2,1,0000000a\n3,1,0000000a\n"
            )
        self.assertEqual(read_dropped(self.dt).clk.tolist(), [1, 2, 3])
        _write_buffer_summary(self.dt, self.root)
        self.assertEqual(read_dropped(self.root).clk.tolist(), [0, 1, 2, 3])

    def test_fig5_shares_drop_counters(self):
        module = plot.plotter(MOTIVATION / "scenario-2")
        for bm in ("small_dram", "large_dram"):
            (self.root / bm).symlink_to(self.dt, target_is_directory=True)
        with patch.object(plotting, "savefig") as save, patch.object(pd, "read_csv", wraps=pd.read_csv) as read:
            module.render(self.root, self.root)
        self.assertEqual(save.call_count, 4)
        paths = [Path(call.args[0]) for call in read.call_args_list]
        self.assertEqual(len(paths), 9)
        self.assertEqual(len(set(paths)), 9)
        comparison = save.call_args_list[-1].args[0].axes[0]
        self.assertEqual(comparison.lines[0].get_ydata().tolist(), [0, 80, 80])

    def test_fig3_request_based_rate_only_needs_total_and_write(self):
        config = plot.plotter(MOTIVATION / "scenario-1").config
        for name, value in (("total", 200), ("write", 80)):
            (self.dt / f"dram_{name}_throughput.csv").write_text(
                "time,throughput_gbps\n" + "".join(f"{i},{value}\n" for i in range(10))
            )
        chart, trace = render_bandwidth(config.SCENARIO, self.dt)
        self.addCleanup(plt.close, chart.fig)
        self.assertEqual(trace["time_us"].tolist(), [2, 7])
        self.assertEqual(trace["read_gbps"].tolist(), [120, 120])

    def test_missing_global_drops_never_falls_back_to_per_queue_sum(self):
        (self.dt / "tm_dropped_pkts.csv").unlink()
        with self.assertRaises(FileNotFoundError):
            read_dropped(self.dt)
