# Paper figures and archived data

The [figure index](FIGURES.md) links to all 65 [reference PDFs](figures/). Figure 2 shows hardware specifications and serves as a reference only. The remaining 24 figures contain 64 experimental panels.

[panels.tsv](panels.tsv) maps each experimental panel to its scenario (`scenario`), plotting script (`scripts`), output filename (`rendered_pdf`), and reference PDF path (`pdf`). [plot.py](../plot.py) uses this mapping to rename each generated PDF to match the paper, for example, `fig3a.pdf`.

## Quick reproduction

After [setting up the plotting environment](../README.md#reproduce-the-ns-3-figures), run either command from the repository root.

```bash
python plot.py ns3 --data-dir paper/data --output-dir figures/paper
python plot.py sndlib --data-dir paper/data --output-dir figures/sndlib
```

The first command reproduces all 24 ns-3 panels. The second renders the eight SNDlib panels. Use `python plot.py --list` to see all scenarios and groups.

## Data layout

The [archive](data/) contains five CSV files, three for the ns-3 workloads and two for the FPGA comparison. You supply the FPGA captures. The archive (`paper/data/`) and [local results](../results/) share the following layout. All inputs for a plotting command must be under the same data root.

```text
<data-root>/
├── ns3/
│   ├── sndlib/bm-summary.csv
│   ├── mawi-trace/bm-summary.csv
│   └── leaf-spine-ai/ai-workload-summary.csv
├── fpga/
│   ├── pathological/<method>/*.csv
│   ├── differentiation/<method>/*.csv
│   ├── granularity/<method>/*.csv
│   └── reactive/<method>/*.csv
└── crosscheck/
    ├── ns3/
    │   ├── buffer-occupancy.csv
    │   └── memory-throughput.csv
    └── fpga/
        ├── bbm/*.csv
        └── dt/*.csv
```

## ns-3 summary fields

**Backbone workloads.** Each of the SNDlib and MAWI summaries contains 216 records covering 27 buffer management policies and eight loads from 20% through 90%. The plotter selects rows by `bm` and `load_percent` and reads `drop_rate`, `sram_hit_rate`, and `worst_port_hit_rate`. The `read_port_hit_summary` helper computes the last metric from per-load virtual output queue (VOQ) tables for the original Themis and the 8/0.25 variant only.

**Leaf-spine AI workload.** The 84 records cover 21 policies and four message sizes (32, 64, 128, and 256 MB) for 64-host AllToAllv groups on the `8x16x8-400g` topology. The plotter reads `avg_switch_loss_rate` and `worst_switch_loss_rate` for packet loss. For completion times, `normalize_cct` compares runs of the same message size to compute `avg_jct_over_bbm`, `max_jct_over_bbm`, and `max_jct_over_themis`.

**FPGA comparison.** The two summaries under `crosscheck/ns3/` report the last observed allocation in each 5 µs bin and the corresponding memory bandwidth in Gbps. A blank cell indicates a missing observation. A zero indicates a measured value.

## FPGA captures

For the four FPGA scenarios, put each method's captures in its own directory under `fpga/<scenario>/`. Keep the original filenames, including `port.csv`, `total_dropped_pkt.csv`, `sram_usage.csv`, `dram_usage.csv`, `dram_read_throughput.csv`, and `dram_write_throughput.csv`. Queue and flow panels can also require `voq_len.csv` and other VOQ or throughput traces. The links below lead to each scenario's plotting script.

| Scenario | Method directories |
| --- | --- |
| [pathological](../scripts/fpga/pathological/plot.py) | `bbm`, `dt`, `dt-2d2s` |
| [differentiation](../scripts/fpga/differentiation/plot.py) | `bbm`, `dt`, `small_dram`, `large_dram` |
| [granularity](../scripts/fpga/granularity/plot.py) | `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` |
| [reactive](../scripts/fpga/reactive/plot.py) | `bbm`, `dt`, `dt-2d` |

For [`crosscheck`](../scripts/crosscheck/plot.py), put the BBM and DT captures in `crosscheck/fpga/bbm/` and `crosscheck/fpga/dt/`, respectively. Each directory must contain `sram_usage.csv`, `dram_usage.csv`, `dram_read_throughput.csv`, and `dram_write_throughput.csv` covering the 300 µs comparison window.

## Reproducibility notes

The current ns-3 processing computes the Themis hit rate as `1 - DRAM dequeues / SRAM dequeues`. The archived plotting code used `SRAM dequeues / (SRAM dequeues + DRAM dequeues)`, so hit-rate panels can differ between the two versions.

The 5 µs bins in Figures 24 and 25 can produce different curves from the original event traces. The archive also notes that Figures 3(a) and 4(a) mark a migration time of 35 µs. The authors measured 29 µs when they replotted the Scenario 1 data.

Shared colors, markers, and fills are defined in [styles.py](../scripts/common/styles.py). Font and line-width settings are in [paper.mplstyle](../scripts/common/paper.mplstyle). Legend placement, panel alignment, and PDF export are handled by [plotting.py](../scripts/common/plotting.py).
