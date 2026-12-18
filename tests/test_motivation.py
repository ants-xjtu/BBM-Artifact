"""Regression checks for the four motivation scenarios and local capture timing."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from matplotlib.offsetbox import AnnotationBbox

import plot
from scripts.common import plotting
from scripts.layout import MOTIVATION, fpga_path
from scripts.motivation.migration import migration_point


def _texts(axis):
    return [text.get_text() for text in axis.texts]


def _migration_label(axis):
    callout, = (artist for artist in axis.artists if isinstance(artist, AnnotationBbox))
    box = callout.offsetbox
    return [line.get_text() for line in box.get_children()], box.sep


class MotivationPlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Inspect the artists from the real renderers without writing PDFs."""
        cls.axes = {}

        def capture(figure, output):
            cls.axes[output.name] = figure.axes[0]

        with (
            TemporaryDirectory() as output,
            patch.object(plotting, "savefig", side_effect=capture),
            plotting.paper_panel_context(),
        ):
            for case in plot.FPGA:
                path = fpga_path(MOTIVATION, case)
                plot.plotter(path).render(plot.ROOT / "paper/data" / path, Path(output))

    def test_motivation_panels_exclude_bbm(self):
        self.assertEqual(len(self.axes), 14)
        self.assertFalse(any("-bbm.pdf" in name for name in self.axes))

    def test_scenario_one_migration_and_bandwidth_averages(self):
        for bm, read, write in (("dt", 328, 328), ("dt-2d2s", 204, 479)):
            buffer = self.axes[f"buffer-occupancy-pathological-{bm}.pdf"]
            lines, gap = _migration_label(buffer)
            self.assertEqual(lines[0], r"$t=35\mu$s:")
            self.assertAlmostEqual(gap, 3.04414, places=5)
            axis = self.axes[f"dram-throughput-pathological-{bm}.pdf"]
            self.assertEqual(axis.get_ylim(), (0, 800))
            texts = _texts(axis)
            self.assertIn("Attainable Max Bandwidth", texts)
            self.assertIn(rf"Read: $\sim${read}Gbps", texts)
            if bm == "dt":
                self.assertIn(rf"Write: $\sim${write}Gbps", texts)
            else:
                self.assertIn(rf"$\sim${write}Gbps", texts)

    def test_scenario_one_two_queue_annotations(self):
        occupancy = self.axes["buffer-occupancy-pathological-dt-2d2s.pdf"]
        callout, = (artist for artist in occupancy.artists if isinstance(artist, AnnotationBbox))
        # The trace reaches 1.57470703125 MB at 35 microseconds.
        self.assertEqual(callout.xybox, (43, 1.57470703125 + 0.25))

        throughput = self.axes["dram-throughput-pathological-dt-2d2s.pdf"]
        value = next(text for text in throughput.texts if text.get_text() == r"$\sim$479Gbps")
        heading = next(text for text in throughput.texts if text.get_text() == "Write:")
        self.assertEqual(heading.xy, value.get_position())
        self.assertEqual(heading.anncoords, "offset points")
        self.assertEqual(heading.xyann[0], 0)
        self.assertAlmostEqual(heading.xyann[1], 24.57604, places=5)

    def test_scenario_two_window_and_drop_comparison(self):
        for bm in ("dt", "small_dram", "large_dram"):
            axis = self.axes[f"buffer-occupancy-differentiation-{bm}.pdf"]
            self.assertEqual(axis.get_xlim(), (0, 280))
            self.assertEqual(axis.get_ylim(), (0, 4))
        comparison = self.axes["packet-drop-comparison-differentiation.pdf"]
        self.assertEqual(comparison.get_xlim(), (0, 280))
        self.assertEqual(comparison.get_ylim(), (-5, 800))
        self.assertEqual([line.get_label() for line in comparison.lines], ["BM1", "BM2", "BM3"])

    def test_scenario_three_points_two_queue_drops_at_first_marker(self):
        axis = self.axes["buffer-occupancy-granularity-dt-2d1s.pdf"]
        annotation = next(text for text in axis.texts if text.get_text() == "Packet Drops")
        marker = next(line for line in axis.lines if line.get_marker() == "x")
        self.assertEqual(annotation.xy[0], marker.get_xdata()[0])
        self.assertAlmostEqual(annotation.xy[1], marker.get_ydata()[0] + 0.1)
        self.assertEqual(annotation.get_position(), (0.35, 0.6))
        self.assertEqual(annotation.get_ha(), "right")
        route_admin = self.axes["buffer-occupancy-granularity-route-admin.pdf"]
        self.assertNotIn("Packet Drops", _texts(route_admin))

    def test_scenario_four_migration_times_and_axes(self):
        for bm, left, time in (("dt", -30, 19), ("dt-2d", -40, 4)):
            axis = self.axes[f"buffer-occupancy-reactive-{bm}.pdf"]
            self.assertEqual(axis.get_xlim(), (left, 160))
            self.assertEqual(axis.get_ylim(), (0, 3))
            lines, gap = _migration_label(axis)
            self.assertEqual(lines, [rf"$t={time}\mu$s:", "Migrate"])
            # Extra separation in points measured from the two Figure 7 PDFs.
            self.assertAlmostEqual(gap, 3.04414, places=5)

    def test_local_queue_states_override_reference_time(self):
        with TemporaryDirectory() as tmp:
            data = {"bm_logdir": Path(tmp), "sram_time_us": [0, 100], "sram_usage_mb": [0, 1]}
            with self.assertWarnsRegex(UserWarning, "voq_state.csv"):
                self.assertEqual(migration_point(data, 35)[0], 35)
            (Path(tmp) / "voq_state.csv").write_text(
                "Sample in Buffer,voq_state_0\n0,0\n10000,1\n"
            )
            self.assertEqual(migration_point(data, 35), (25, 0.25))


if __name__ == "__main__":
    unittest.main()
