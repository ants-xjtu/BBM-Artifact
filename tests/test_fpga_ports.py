"""Check Figure 31 using decoded FPGA port and queue exports."""

from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

from scripts.common.fpga import port_utilization
from scripts.common.fpga.port_utilization_data import load_port_cycle_data
from scripts.common.fpga.summarize import _capture_ports


class PortExportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        method = self.root / "dt"
        method.mkdir()
        self.throughput = method / "port_throughput.csv"
        self.config = dict(name="test", logdir=".", methods=(("dt", "DT"),),
                           active_ports=(0, 1), window_us=2, ticks_us=(0, 2),
                           capture_window="all", utilization_window="backlogged",
                           overlay_window_us={0: 2, 1: 1})
        # Two disjoint backlogged intervals, both with transmissions outside the interval.
        (method / "port.csv").write_text("Sample in Buffer,cell_tx,port_tx\n" + "".join(
            f"{i+1},{int(i % 32 < 2)},{i % 2}\n" for i in range(800)))
        (method / "voq_len.csv").write_text("Sample in Buffer,voq_len_0,voq_len_1\n" + "".join(
            f"{i+1},{int(i < 400)},{int(i >= 400)}\n" for i in range(800)))

    def test_native_port_counters_take_precedence_over_an_older_summary(self):
        (self.root / "port-utilization.tsv").write_text("stale")
        with patch.object(port_utilization.myplot, "savefig") as save:
            port_utilization.render_port_utilization(self.config, self.root, self.root)
        save.assert_called_once()

    def test_missing_throughput_uses_one_read_per_capture(self):
        with patch.object(pd, "read_csv", wraps=pd.read_csv) as read:
            data = load_port_cycle_data(self.config, self.root)
        self.assertCountEqual([call.args[0].name for call in read.call_args_list],
                              ["port.csv", "voq_len.csv"])
        self.assertEqual(data["methods"]["dt"]["cell_counts"], {0: 13, 1: 12})
        burst = data["window_average"]["methods"]["dt"]
        self.assertEqual(burst["cell_counts"], {0: 25, 1: 13})
        self.assertEqual(burst["active_sample_counts"], {0: 800, 1: 400})
        self.assertAlmostEqual(burst["port_means"][0], 50)
        self.assertAlmostEqual(burst["port_means"][1], 52)

    def test_summary_uses_each_export_once_and_keeps_backlogged_counts(self):
        # Distinct rates expose accidental use of per-cycle totals for the overlay.
        self.throughput.write_text("time,port_0,port_1\n0,20.48,81.92\n1,61.44,0\n")
        config = import_module("scripts.appendix.fpga-supplement.scenario-2.config")
        with patch.dict(config.PORT_UTILIZATION_CONFIG, self.config), \
                patch.object(pd, "read_csv", wraps=pd.read_csv) as read:
            summary = _capture_ports(self.root, "scenario-2")
        self.assertCountEqual([call.args[0].name for call in read.call_args_list],
                              ["port.csv", "voq_len.csv", "port_throughput.csv"])
        for row, backlogged, burst in zip(summary.itertuples(), (52, 48), (40, 80), strict=True):
            self.assertAlmostEqual(row.backlogged_percent, backlogged)
            self.assertAlmostEqual(row.burst_window_percent, burst)

    def test_fractional_window_uses_cycles_even_when_rates_exist(self):
        self.config["overlay_window_us"] = {0: 2, 1: 0.5}
        self.throughput.write_text("time,port_0\n0,20.48\n1,61.44\n")
        data = load_port_cycle_data(self.config, self.root)
        self.assertEqual(data["source_paths"]["dt_throughput"], self.throughput)
        burst = data["window_average"]["methods"]["dt"]
        self.assertEqual(burst["cell_counts"], {0: 20, 1: 7})
        self.assertAlmostEqual(burst["port_means"][0], 40)
        self.assertAlmostEqual(burst["port_means"][1], 56)

    def test_invalid_export_is_not_silently_ignored(self):
        for rows in ("0,1,1\n", "1,1,1\n2,1,1\n", "0,1,1\n2,1,1\n",
                     "0,1,1\n0,1,1\n", "0,-1,1\n1,1,1\n", "0,1,nan\n1,1,1\n"):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "port_throughput.csv"):
                self.throughput.write_text("time,port_0,port_1\n" + rows)
                load_port_cycle_data(self.config, self.root)
