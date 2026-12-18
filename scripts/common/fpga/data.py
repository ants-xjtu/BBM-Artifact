"""Shared CSV readers and unit conversions for the FPGA scenarios."""

import os
from pathlib import Path

import pandas as pd


clock_frequency = 400e6
cell_size = 512
packet_size = 8 * 1024

def read_fpga_csv(logfile):
    ''' Read the csv file dumped from FPGA
    '''
    df = pd.read_csv(
        logfile,
        skiprows=[1],
        dtype={
            'Sample in Buffer': 'int64',
            'Sample in Window': 'int64',
            'TRIGGER': 'int64',
            'start_traffic': str,
            'out_reg[31:0]': str,
        }
    )
    df = df.rename(columns={
        'Sample in Buffer': 'clk',
        'out_reg[31:0]': 'out',
    })
    df['time'] = df['clk'] / clock_frequency

    df['start_traffic'] = df['start_traffic'].apply(lambda x: int(str(x), 16))
    df['out'] = df['out'].apply(lambda x: int(str(x), 16))

    return df


def _read_decimal_counter(path, counter, sample='sample'):
    """Read decoded counters without skipping the first sample as a radix row."""
    df = pd.read_csv(path, usecols=[sample, counter], dtype='int64')
    df = df.rename(columns={sample: 'clk', counter: 'out'})
    if df.empty or (df < 0).any().any() or not df.clk.diff().iloc[1:].eq(1).all():
        raise ValueError(f'Invalid counter values or nonconsecutive samples in {path}')
    df['time'] = df['clk'] / clock_frequency
    return df


def read_dropped(logdir):
    summary = Path(logdir) / 'buffer-summary.csv'
    if summary.is_file():
        df = _read_decimal_counter(summary, 'dropped_packets')
    else:
        df = read_fpga_csv(Path(logdir) / 'total_dropped_pkt.csv')
    df = df.rename(columns={
        'out': 'n_dropped',
    })
    df['n_dropped_cells'] = df['n_dropped'] * packet_size / cell_size
    df['dropped_bytes'] = df['n_dropped'] * packet_size
    return df


def read_usage(logdir, memory):
    directory = Path(logdir)
    summary = directory / 'buffer-summary.csv'
    decoded = directory / f'{memory}_buffer_usage.csv'
    if summary.is_file():
        df = _read_decimal_counter(summary, f'{memory}_cells')
    elif decoded.is_file():
        # BBM in scenarios 1 and 4 already exports decimal cells.
        df = _read_decimal_counter(decoded, f'{memory}_usage', 'Sample in Buffer')
    else:
        df = read_fpga_csv(directory / f'{memory}_usage.csv')
    df['usage'] = df['out'] * cell_size
    return df


def read_dram_usage(logdir):
    return read_usage(logdir, 'dram')


def read_sram_usage(logdir):
    return read_usage(logdir, 'sram')


def read_dram_throughput(logfile):
    df = pd.read_csv(logfile)
    df['throughput'] = df['throughput_gbps'] * 1e9
    df['time'] = df['time'] / 1e6
    # average throughput per 5us
    df_avg = df.groupby(df.index // 5).mean()
    return df_avg


def read_dram_read_throughput(logdir):
    logfile = os.path.join(logdir, 'dram_read_throughput.csv')
    df = read_dram_throughput(logfile)
    return df

def read_dram_write_throughput(logdir):
    logfile = os.path.join(logdir, 'dram_write_throughput.csv')
    df = read_dram_throughput(logfile)
    return df

def read_dram_total_throughput(logdir):
    logfile = os.path.join(logdir, 'dram_total_throughput.csv')
    df = read_dram_throughput(logfile)
    return df


def read_queue_occupancy(path, memory, ports, window_us):
    """Read decoded per-queue cell counters without dropping any data rows."""
    import numpy as np
    df = pd.read_csv(path)
    samples = df['Sample in Buffer'].to_numpy()
    if not len(samples) or not np.all(np.diff(samples) == 1):
        raise ValueError('Queue samples must be consecutive')
    time_us = samples / clock_frequency * 1e6
    if time_us[-1] < window_us:
        raise ValueError('Queue capture does not cover the requested window')
    columns = [f'{memory}_voq_len_{port}' for port in ports]
    cells = df[columns].to_numpy(dtype=float)
    if not np.isfinite(cells).all() or (cells < 0).any():
        raise ValueError('Queue occupancy must be finite and nonnegative')
    result = pd.DataFrame({'time_us': time_us})
    for port, column in zip(ports, columns):
        result[f'port_{port}_kib'] = df[column] * cell_size / 1024
    return result.loc[result.time_us <= window_us].reset_index(drop=True)
