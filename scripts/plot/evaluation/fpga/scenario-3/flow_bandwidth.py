"""Estimated per-flow DRAM write shares; only the aggregate is measured."""
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import scripts.plot.common.plotting as myplot
from .config import (
    FLOW_WRITE_BIN_US,
    FLOW_SPECS,
    FLOW_WRITE_LABEL_TIME_US,
    FLOW_WRITE_DISPLAY_START_US,
    FLOW_WRITE_DISPLAY_END_US,
    FLOW_WRITE_TIME_TICKS_US,
    WINDOW_US,
)

OUTPUT_NAME = 'granularity-bbm-flow-write-bandwidth.pdf'


def estimate_rates(activity, aggregate):
    """Scale positive queue activity to measured totals; return fallback indices."""
    activity = np.asarray(activity, dtype=float)
    aggregate = np.asarray(aggregate, dtype=float)
    if activity.ndim != 2 or aggregate.shape != (len(activity),):
        raise ValueError('unaligned activity and bandwidth')
    if not np.isfinite(activity).all() or not np.isfinite(aggregate).all() or (activity < 0).any() or (aggregate < 0).any():
        raise ValueError('activity and aggregate must be finite and nonnegative')
    totals = activity.sum(axis=1)
    available = np.flatnonzero(totals > 0)
    shares = np.divide(activity, totals[:, None], out=np.zeros_like(activity), where=totals[:, None] > 0)
    fallbacks = []
    for index in np.flatnonzero((aggregate > 0) & (totals == 0)):
        if not len(available):
            raise ValueError('writes present but no queue activity to estimate shares')
        source = int(available[np.argmin(abs(available - index))])
        shares[index] = shares[source]
        fallbacks.append({'bin': int(index), 'source_bin': source})
    rates = shares * aggregate[:, None]
    if not np.allclose(rates.sum(axis=1), aggregate, rtol=1e-12, atol=1e-12):
        raise ValueError('inferred components do not preserve aggregate writes')
    return rates, fallbacks


def load_estimates(data_dir):
    source = Path(data_dir) / 'bbm'
    paths = [source / 'dram_voq_len.csv', source / 'dram_write_throughput.csv']
    queues = pd.read_csv(paths[0])
    time = queues['Sample in Buffer'].to_numpy(dtype=float) / 400.0
    cells = queues[[f'dram_voq_len_{q}' for q, _ in FLOW_SPECS]].to_numpy(dtype=float)
    if not np.isfinite(time).all() or not np.isfinite(cells).all() or (cells < 0).any() or (np.diff(time) <= 0).any():
        raise ValueError('invalid queue counters or timestamps')
    if time[0] > .0025 or time[-1] < WINDOW_US:
        raise ValueError('queue trace does not cover the plotting window')
    writes = pd.read_csv(paths[1])
    writes = writes.loc[writes.time.ge(0) & writes.time.lt(WINDOW_US)]
    if not np.array_equal(writes.time.to_numpy(), np.arange(int(WINDOW_US))):
        raise ValueError('write counters must cover contiguous 1-us bins')
    values = writes[['completed_ops', 'throughput_gbps']].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or not np.allclose(values[:, 1], values[:, 0] * 4096 / 1000):
        raise ValueError('aggregate rate disagrees with completed-transfer counts')
    starts = np.arange(0, WINDOW_US, FLOW_WRITE_BIN_US)
    positive = np.maximum(np.diff(cells, axis=0), 0)
    activity = np.array([positive[(time[1:] >= t) & (time[1:] < t + FLOW_WRITE_BIN_US)].sum(axis=0) for t in starts])
    aggregate = np.array([writes.loc[writes.time.ge(t) & writes.time.lt(t + FLOW_WRITE_BIN_US), 'throughput_gbps'].mean() for t in starts])
    rates, fallbacks = estimate_rates(activity, aggregate)
    active = np.flatnonzero(aggregate > 0)
    if not len(active):
        raise ValueError('no measured writes in plotting window')
    interval = [FLOW_WRITE_DISPLAY_START_US, FLOW_WRITE_DISPLAY_END_US]
    selected = (starts >= interval[0]) & (starts < interval[1])
    means = rates[selected].mean(axis=0)
    record = {
        'metric': 'Estimated per-flow DRAM write bandwidth; aggregate measured',
        'window_us': [0, WINDOW_US], 'display_window_us': interval,
        'display_bin_us': FLOW_WRITE_BIN_US,
        'mean_window_us': interval, 'mean_gbps': dict(zip((label for _, label in FLOW_SPECS), means.tolist())),
        'method': 'Normalize positive queue-length increments within each bin and multiply by measured aggregate DRAM write rate.',
        'fallback_rule': 'Nearest nonzero-activity bin; ties choose earlier bin.',
        'fallback_bins': fallbacks,
        'limitations': 'Simultaneous reads/writes and queue-to-memory timing can bias shares; per-flow rates are not directly measured.',
        'sources': [{'path': str(p.resolve()), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
    }
    frame = pd.DataFrame({'time_us': starts, 'measured_total_gbps': aggregate})
    for i, (q, _) in enumerate(FLOW_SPECS):
        frame[f'estimated_flow_{q}_gbps'] = rates[:, i]
    return frame, record


@myplot.paper_panel
def render_bandwidth(data_dir, output_dir, aux_dir=None):
    data, record = load_estimates(data_dir)
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if aux_dir is not None:
        aux_dir = Path(aux_dir).resolve()
        for publication in (output_dir, Path('figures').resolve()):
            if aux_dir == publication or publication in aux_dir.parents:
                raise ValueError('auxiliary outputs must be outside figures and output directory')
        aux_dir.mkdir(parents=True, exist_ok=True)
    styles = myplot.comparison_line_styles(tuple(q for q, _ in FLOW_SPECS))
    rates = data[[f'estimated_flow_{q}_gbps' for q, _ in FLOW_SPECS]].to_numpy().T
    displayed = data.time_us.ge(FLOW_WRITE_DISPLAY_START_US) & data.time_us.lt(FLOW_WRITE_DISPLAY_END_US)
    time = np.append(data.time_us[displayed], FLOW_WRITE_DISPLAY_END_US)
    visible_rates = rates[:, displayed]
    plotted = np.column_stack((visible_rates, visible_rates[:, -1]))
    plot = myplot.StackPlot()
    plot.plot(time, *plotted, labels=[label for _, label in FLOW_SPECS],
              colors=[styles[q]['color'] for q, _ in FLOW_SPECS], step='post', alpha=1)
    for line in plot.ax.lines:
        line.set_drawstyle('steps-post')
    plot.ax.set_xlim(FLOW_WRITE_DISPLAY_START_US, FLOW_WRITE_DISPLAY_END_US)
    plot.ax.set_xticks(FLOW_WRITE_TIME_TICKS_US)
    visible = data.time_us.ge(FLOW_WRITE_DISPLAY_START_US) & data.time_us.lt(FLOW_WRITE_DISPLAY_END_US)
    plot.ax.set_ylim(0, np.ceil(data.loc[visible, "measured_total_gbps"].max() * 1.75 / 100) * 100)
    plot.ax.set_xlabel(r'Time ($\mu$s)')
    plot.ax.set_ylabel('Throughput (Gbps)')
    # Place mean labels inside their corresponding stacked flow areas.
    index = int(FLOW_WRITE_LABEL_TIME_US // FLOW_WRITE_BIN_US)
    bottom = 0.0
    for i, (_, label) in enumerate(FLOW_SPECS):
        plot.ax.text(FLOW_WRITE_LABEL_TIME_US,
                     bottom + rates[i, index] / 2,
                     r'$\sim\!$' + f'{record["mean_gbps"][label]:.0f}' + ' Gbps',
                     ha='center', va='center', color='white',
                     fontsize=myplot.TESTBED_ANNOTATION_FONT_SIZE)
        bottom += rates[i, index]
    plot.ax.legend()
    output = output_dir / OUTPUT_NAME
    myplot.savefig(plot.fig, output, fixed_canvas=True)
    if aux_dir is not None:
        myplot.savefig(plot.fig, aux_dir / (Path(OUTPUT_NAME).stem + '.png'), fixed_canvas=True)
        data.to_csv(aux_dir / 'inferred-flow-write.csv', index=False)
        (aux_dir / 'provenance.json').write_text(json.dumps(record, indent=2) + '\n')
    plt.close(plot.fig)
    return output
