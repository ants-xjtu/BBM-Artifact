"""Read the FPGA capture and the two ns-3 motivation summary tables."""
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.fpga.common import data as fpga


def checked(time, values):
    data = pd.DataFrame({'time_us': np.asarray(time, dtype=float),
                         'value': np.asarray(values, dtype=float)})
    if data.empty or not np.isfinite(data.to_numpy()).all():
        raise ValueError('empty or nonfinite source trace')
    if (data.value < 0).any() or (data.time_us.diff().dropna() < 0).any():
        raise ValueError('negative values or unordered timestamps')
    # Events at the same timestamp retain the last recorded allocation state.
    return data.drop_duplicates('time_us', keep='last').reset_index(drop=True)


def hardware_occupancy(directory, memory):
    reader = {'sram': fpga.read_sram_usage, 'dram': fpga.read_dram_usage}[memory]
    raw = reader(directory)
    return checked(raw.time * 1e6, raw.usage / 1_000_000)


def window_occupancy(data, end_us):
    """Clip event states, preserving their zero-order hold, never interpolating."""
    before = data.loc[data.time_us <= 0]
    inside = data.loc[(data.time_us > 0) & (data.time_us < end_us)]
    if data.time_us.iloc[-1] < end_us:
        raise ValueError('occupancy source ends before comparison window')
    # Buffer allocation begins empty; pre-first-event state is zero.
    first = 0.0 if before.empty else float(before.value.iloc[-1])
    prior_end = data.loc[data.time_us <= end_us]
    last = first if prior_end.empty else float(prior_end.value.iloc[-1])
    return pd.concat([pd.DataFrame({'time_us': [0.0], 'value': [first]}), inside,
                      pd.DataFrame({'time_us': [end_us], 'value': [last]})], ignore_index=True)


def hardware_intervals(path):
    raw = pd.read_csv(path)
    if not np.allclose(raw.throughput_gbps, raw.completed_ops * 4096 / 1000):
        raise ValueError(f'completed-transfer counter mismatch: {path}')
    return raw.time.to_numpy(float), raw.time.to_numpy(float) + 1, raw.throughput_gbps.to_numpy(float)


def bin_bandwidth(intervals, end_us, bin_us):
    """Duration-weighted rates; sparse no-transfer gaps contribute zero.

    Integrates recorded rate intervals. No point interpolation or smoothing.
    """
    start, end, rate = (np.asarray(a, dtype=float) for a in intervals)
    if not len(start) or not all(np.isfinite(a).all() for a in (start, end, rate)):
        raise ValueError('empty or nonfinite bandwidth trace')
    if (end <= start).any() or (rate < 0).any() or (start[1:] < end[:-1] - 1e-6).any():
        raise ValueError('invalid or overlapping bandwidth intervals')
    if end[-1] < end_us:
        raise ValueError('bandwidth source ends before comparison window')
    edges = np.arange(0, end_us + bin_us / 2, bin_us)
    if not np.isclose(edges[-1], end_us):
        raise ValueError('comparison window must contain whole bins')
    values = []
    for left, right in zip(edges[:-1], edges[1:]):
        overlap = np.maximum(0, np.minimum(end, right) - np.maximum(start, left))
        values.append(float(np.dot(overlap, rate) / (right-left)))
    return pd.DataFrame({'time_us': edges[:-1], 'value': values})


def summary_series(table, column, window_us, unit=1, *, bin_us=0):
    """Plot only observed bins. Blank fields in the ns-3 CSV are not zeros."""
    if column not in table or 'time_us' not in table:
        raise ValueError(f"ns-3 motivation summary requires time_us and {column}")
    time = table.time_us
    if not np.isfinite(time).all() or (time < 0).any() or (time.diff().dropna() <= 0).any():
        raise ValueError(f"invalid timestamps for {column}")
    # A bin starting at the right edge is outside the plotted interval.
    data = table.loc[time < window_us, ['time_us', column]].rename(columns={column: 'value'})
    valid = data.value.dropna()
    if valid.empty or not np.isfinite(valid).all() or (valid < 0).any():
        raise ValueError(f"missing or invalid ns-3 summary values for {column}")
    data['value'] /= unit
    # The last bandwidth sample starts a bin that extends to the right edge.
    if time.iloc[-1] + bin_us >= window_us:
        data.loc[len(data)] = [window_us, data.value.iloc[-1]]
    return data


def software_occupancy(table, method, memory, window_us):
    """Keep native paper events and support the wide, binned local summaries."""
    if 'allocated_bytes' not in table:
        return summary_series(table, f'{method}_{memory}_allocated_bytes', window_us, unit=1_000_000)
    if not {'method', 'memory', 'time_us'} <= set(table.columns):
        raise ValueError('incomplete ns-3 occupancy event table')
    events = table.loc[(table.method == method) & (table.memory == memory)]
    data = checked(events.time_us, events.allocated_bytes)
    data['value'] /= 1_000_000
    return window_occupancy(data, window_us)


def load_comparison(fpga_dir, ns3_dir, methods, window_us, bin_us):
    summary = Path(ns3_dir)
    occupancy = pd.read_csv(summary / 'buffer-occupancy.csv')
    bandwidth = pd.read_csv(summary / 'memory-throughput.csv')
    datasets = {}
    for method in methods:
        hardware = Path(fpga_dir) / method
        result = {}
        for memory in ('sram', 'dram'):
            result[memory, 'sw'] = software_occupancy(occupancy, method, memory, window_us)
            result[memory, 'hw'] = window_occupancy(hardware_occupancy(hardware, memory), window_us)
        for operation in ('read', 'write'):
            result[operation, 'sw'] = summary_series(
                bandwidth, f'{method}_dram_{operation}_gbps', window_us, bin_us=bin_us)
            path = hardware / f'dram_{operation}_throughput.csv'
            result[operation, 'hw'] = bin_bandwidth(hardware_intervals(path), window_us, bin_us)
        datasets[method] = result
    return datasets
