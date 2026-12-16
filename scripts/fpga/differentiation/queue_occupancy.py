"""Scenario 2 per-flow SRAM/DRAM occupancy from native FPGA queue counters."""
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt

import scripts.common.plotting as myplot
from scripts.fpga.common.data import read_queue_occupancy
from scripts.fpga.differentiation.config import SCENARIO

WINDOW_US = SCENARIO.max_time_us


@myplot.paper_panel
def _render(data, port, output, preview=None):
    styles = myplot.comparison_line_styles(('sram', 'dram'))
    plot = myplot.LinePlot()
    peak = 0
    for memory in ('sram', 'dram'):
        trace = data[memory]
        values = trace[f'port_{port}_kib'] * 1024 / 1000
        peak = max(peak, float(values.max()))
        plot.plot(trace.time_us, values, label=memory.upper(), **styles[memory])
    plot.ax.set_xlabel(r'Time ($\mu$s)')
    plot.ax.set_ylabel('Occupancy (KB)')
    plot.ax.set_xlim(0, WINDOW_US)
    plot.ax.set_xticks(range(0, int(WINDOW_US) + 1, 50))
    plot.ax.set_ylim(0, max(1, peak) * 1.5)
    myplot.comparison_legend(plot.ax, fit_inside=True)
    myplot.savefig(plot.fig, output, fixed_canvas=True)
    if preview is not None:
        myplot.savefig(plot.fig, preview, fixed_canvas=True)
    plt.close(plot.fig)


def render_paper_figures(data_dir, output_dir, aux_dir=None):
    output_dir = Path(output_dir)
    aux = Path(aux_dir) if aux_dir is not None else None
    if aux is not None:
        for forbidden in (output_dir.resolve(), Path('figures').resolve()):
            if aux.resolve() == forbidden or forbidden in aux.resolve().parents:
                raise ValueError('Auxiliary directory must be outside publication outputs')
        aux.mkdir(parents=True, exist_ok=True)
    sources = {m: Path(data_dir) / 'bbm' / f'{m}_voq_len.csv'
               for m in ('sram', 'dram')}
    data = {m: read_queue_occupancy(p, m, (0, 1), WINDOW_US)
            for m, p in sources.items()}
    if not data['sram'].time_us.equals(data['dram'].time_us):
        raise ValueError('SRAM and DRAM queue samples must align')
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    for port in (0, 1):
        stem = f'differentiation-bbm-queue-{port + 1}-memory-occupancy'
        output = output_dir / f'{stem}.pdf'
        _render(data, port, output, aux / f'{stem}.png' if aux else None)
        outputs.append(output)
    if aux is not None:
        for memory, trace in data.items():
            trace.to_csv(aux / f'{memory}-queue-data-kib.csv', index=False)
        record = {'sources': [{'path': str(p.resolve()),
                  'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in sources.values()],
                  'conversion': 'KB = cells * 512 / 1000; auxiliary CSV stores KiB',
                  'window_us': [0, WINDOW_US], 'processing': 'All native samples; no interpolation or smoothing'}
        (aux / 'provenance.json').write_text(json.dumps(record, indent=2) + '\n')
    return outputs
