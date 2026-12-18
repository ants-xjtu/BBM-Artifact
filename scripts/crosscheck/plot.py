"""Shared renderer for source-matched hardware/software experiment traces."""
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np
import scripts.common.plotting as myplot
from scripts.crosscheck import data as reader
from scripts.crosscheck.config import (
    CROSSCHECK_CONFIG, CROSSCHECK_METHODS, CROSSCHECK_IMPLEMENTATIONS, CROSSCHECK_METRICS,
)


def render(data_dir, output_dir, *, fpga_dir=None):
    config = CROSSCHECK_CONFIG
    window_us = config["window_us"]
    prefix = config["name"]
    data_dir, output_dir = Path(data_dir), Path(output_dir)
    fpga_dir = data_dir / "fpga" if fpga_dir is None else Path(fpga_dir)
    datasets = reader.load_comparison(
        fpga_dir, data_dir / "ns3", CROSSCHECK_METHODS, window_us, config["bin_us"])
    output_dir.mkdir(parents=True, exist_ok=True)
    styles = myplot.comparison_line_styles(('hw', 'sw'), skip_first_color=False)
    limits = {}
    for metric, _, _ in CROSSCHECK_METRICS:
        peak = max(data[(metric, impl)].value.max() for data in datasets.values() for impl, _, _ in CROSSCHECK_IMPLEMENTATIONS)
        step = 0.5 if metric in ('sram', 'dram') else 100
        limits[metric] = max(step, np.ceil(peak * 1.12 / step) * step)
    outputs = []
    # Match Evaluation's aligned exports: individual tight crops change the
    # scale of equal-width LaTeX panels when tick-label extents differ.
    panel_names = tuple(
        f'{prefix}-crosscheck-{method}-'
        + (f'{metric}-occupancy' if metric in ('sram', 'dram')
           else f'dram-{metric}-bandwidth') + '.pdf'
        for method in CROSSCHECK_METHODS
        for metric, _, _ in CROSSCHECK_METRICS
    )
    with myplot.paper_panel_context(), myplot.aligned_exports((panel_names,), fixed_canvas=False):
        for method in CROSSCHECK_METHODS:
            for metric, _, ylabel in CROSSCHECK_METRICS:
                plot = myplot.LinePlot()
                fig, ax = plot.fig, plot.ax
                for implementation, linestyle, suffix in CROSSCHECK_IMPLEMENTATIONS:
                    data = datasets[method][(metric, implementation)]
                    time, values = data.time_us.to_numpy(), data.value.to_numpy()
                    if implementation == 'hw' and metric in ('read', 'write'):
                        time, values = np.append(time, window_us), np.append(values, values[-1])
                    ax.step(time, values, where='post', color=styles[implementation]['color'],
                            linestyle=linestyle, label=method.upper() + suffix)
                ax.set(xlim=(0, window_us), ylim=(0, limits[metric]),
                       xlabel=r'Time ($\mu$s)', ylabel=ylabel)
                ax.set_xticks(config["ticks_us"])
                if config.get('compact_ticks', False):
                    if metric in ('sram', 'dram'):
                        ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
                    else:
                        ax.ticklabel_format(axis='y', style='sci', scilimits=(2, 2),
                                            useMathText=True, useOffset=False)
                ax.legend()
                suffix = f'{metric}-occupancy' if metric in ('sram', 'dram') else f'dram-{metric}-bandwidth'
                output = output_dir / f'{prefix}-crosscheck-{method}-{suffix}.pdf'
                myplot.savefig(fig, output)
                outputs.append(output)
                plt.close(fig)
    return outputs
