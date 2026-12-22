"""Shared export orchestration for per-queue memory occupancy panels."""
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt

from scripts.plot.common.fpga.data import read_queue_occupancy
import scripts.plot.common.plotting as myplot


@myplot.paper_panel
def render_queue_panel(data, memory, config, output, preview=None):
    fig, ax = plt.subplots()
    ports = config['ports']
    styles = myplot.comparison_line_styles(tuple(str(p) for p in ports), skip_first_color=config.get("skip_first_color", False))
    for port in ports:
        ax.plot(data.time_us, data[f'port_{port}_kib'] * 1024 / 1000,
                color=styles[str(port)]['color'], linestyle='-',
                label=f'Flow {port + 1}')
    ax.set_xlabel(r'Time ($\mu$s)')
    ax.set_ylabel('Occupancy (KB)')
    ax.set_xlim(0, config['window_us'])
    ax.set_xticks(config['ticks_us'])
    peak = data.drop(columns='time_us').max().max() * 1024 / 1000
    ax.set_ylim(0, max(1, peak) * 1.5)
    myplot.comparison_legend(ax, fit_inside=True)
    myplot.savefig(fig, output, fixed_canvas=True)
    if preview is not None:
        myplot.savefig(fig, preview, fixed_canvas=True, dpi=150)
    plt.close(fig)


def render_memory_queue_figures(config, data_dir, output_dir, aux_dir=None):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    aux = Path(aux_dir) if aux_dir is not None else None
    if aux is not None:
        for forbidden in (output_dir.resolve(), Path('figures').resolve()):
            if aux.resolve() == forbidden or forbidden in aux.resolve().parents:
                raise ValueError('Auxiliary outputs must be outside figures/output directory')
        aux.mkdir(parents=True, exist_ok=True)
    outputs = []
    previous_time = None
    for memory in ('sram', 'dram'):
        source = Path(data_dir) / config['logdir'] / f'{memory}_voq_len.csv'
        data = read_queue_occupancy(source, memory, config['ports'], config['window_us'])
        if previous_time is not None and not data.time_us.equals(previous_time):
            raise ValueError('SRAM and DRAM samples must align')
        previous_time = data.time_us
        stem = f"{config['name']}-bbm-per-queue-{memory}"
        output = output_dir / (stem + '.pdf')
        render_queue_panel(data, memory, config, output,
                           aux / (stem + '.png') if aux is not None else None)
        if aux is not None:
            data.to_csv(aux / (stem + '-data.csv'), index=False)
            record = {'source': str(source.resolve()),
                      'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                      'config': config, 'flow_to_port': {str(p+1): p for p in config['ports']},
                      'conversion': 'time_us = Sample in Buffer / 400; KiB = cells * 512 / 1024',
                      'plot_unit': 'KB (1000 bytes); plotted values = exported KiB * 1024 / 1000',
                      'samples': len(data), 'sampling': 'Every captured sample, no smoothing or interpolation'}
            (aux / (stem + '-provenance.json')).write_text(json.dumps(record, indent=2)+'\n')
        outputs.append(output)
    return outputs
