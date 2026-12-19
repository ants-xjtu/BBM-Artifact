"""Check the native motivation-02 tool against the artifact's plotting interface."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from scripts import layout
from scripts.appendix.crosscheck import data
from scripts.appendix.crosscheck.config import CROSSCHECK_CONFIG, CROSSCHECK_METHODS


TOOL = run.ROOT / "ns3/examples/hybrid-buffer/tools/summarize_motivation_crosscheck.py"


@unittest.skipUnless(TOOL.is_file(), "requires the native ns-3 crosscheck tool")
class CrosscheckSummaryTests(unittest.TestCase):
    def test_process_only_publishes_both_plot_inputs(self):
        with TemporaryDirectory() as tmp:
            raw = Path(tmp) / run.MOTIVATION
            results = Path(tmp) / "results"
            for method in CROSSCHECK_METHODS:
                root = raw / method
                for memory in ("sram", "dram"):
                    path = root / memory / f"{memory}-buffer-usage-star-sim-test-05-{method}.csv"
                    path.parent.mkdir(parents=True)
                    path.write_text(f"time,allocated_{memory}_bytes\n2.25e-6,128\n")
                rate = root / "dram" / f"dram-throughput-star-sim-test-05-{method}.csv"
                rate.write_text("start,end,read_rate,write_rate\n4e-6,6e-6,1e10,2e10\n")

            argv = ["run.py", "--case", "crosscheck", "--platform", "ns3", "--process-only"]
            with patch("sys.argv", argv), patch.object(run, "RESULTS", results), \
                    patch.object(run.ns3, "raw_root", return_value=raw), \
                    patch.object(run.ns3, "simulate") as simulate, \
                    patch.object(run.runner, "run_fpga") as run_fpga:
                run.main()
            simulate.assert_not_called()
            run_fpga.assert_not_called()

            output = results / layout.CROSSCHECK / "ns3"
            self.assertEqual({p.name for p in output.iterdir()},
                             {"buffer-occupancy.csv", "memory-throughput.csv"})
            window, step = CROSSCHECK_CONFIG["window_us"], CROSSCHECK_CONFIG["bin_us"]
            datasets = data.load_comparison(layout.crosscheck_captures(run.ROOT / "paper/data"),
                                            output, CROSSCHECK_METHODS, window, step)
            for method in CROSSCHECK_METHODS:
                series = datasets[method]
                for memory in ("sram", "dram"):
                    self.assertEqual(series[memory, "sw"].time_us.tolist(), [0, 2.25, window])
                for op, value in (("read", 2), ("write", 4)):
                    rates = series[op, "sw"]
                    self.assertEqual(rates.time_us.tolist(), list(range(0, window + 1, step)))
                    self.assertEqual(rates.value.tolist()[:3], [value, value, 0])


if __name__ == "__main__":
    unittest.main()
