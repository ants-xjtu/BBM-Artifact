"""Check the shared plot layout and resolution of paper section modules."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.cases import CASES, FPGA, GROUPS, NS3_CASES
from scripts.layout import ABLATION, CROSSCHECK, FPGA_SECTIONS, NS3_EVALUATION, THEMIS_SWEEP
from scripts.plot.pipeline import panel_outputs, plot_inputs, plotter


class PlotLayoutTest(unittest.TestCase):
    def test_main_plots_only_require_main_tables(self):
        main = plot_inputs(GROUPS["main"], "main")
        self.assertEqual(main, [path for path in plot_inputs(CASES, "all")
                                if path.parts[0] != "appendix"])

    def test_figures_and_inputs_share_both_data_roots(self):
        self.assertEqual(len(plot_inputs(CASES, "all")), 82)
        quick, reproduce = [panel_outputs(CASES, Path("figures"), mode)
                            for mode in ("quick-start", "reproduce")]
        self.assertEqual(len(quick), 64)
        self.assertEqual({key: str(path).replace("quick-start-", "reproduce-")
                          for key, path in quick.items()},
                         {key: str(path) for key, path in reproduce.items()})
        inputs = set(plot_inputs(CASES, "all"))
        self.assertEqual(inputs, set().union(*(plot_inputs(GROUPS.get(case, (case,)), case)
                                               for case in ("ns3-main", "themis-sweep", "fpga", "crosscheck"))))

    def test_all_selected_sections_load_their_renderer(self):
        directories = [ABLATION, CROSSCHECK, THEMIS_SWEEP]
        directories.extend(section / scenario for section in FPGA_SECTIONS for scenario in FPGA)
        directories.extend(NS3_EVALUATION / workload for workload in NS3_CASES)
        for directory in directories:
            with self.subTest(directory=directory):
                renderer = plotter(directory)
                self.assertTrue(callable(renderer.render))
                self.assertEqual(Path(renderer.__file__).resolve(),
                                 Path(__file__).resolve().parent / directory / "plot.py")

    def test_auxiliary_data_cannot_be_written_to_project_figures(self):
        from scripts.experiments.fpga.measurements import port_config
        from scripts.plot.common.fpga.port_utilization import render_port_utilization

        figures = Path(__file__).resolve().parents[2] / "figures"
        with TemporaryDirectory() as temp, self.assertRaisesRegex(ValueError, "aux_dir"):
            render_port_utilization(port_config("scenario-1"), temp, temp, aux_dir=figures / "aux")


if __name__ == "__main__":
    unittest.main()
