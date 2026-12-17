# Paper figures and archived data

The [figure index](FIGURES.md) links to all 65 [reference PDFs](figures/). Figure 2 shows hardware specifications and serves as a reference only. The remaining 24 figures contain 64 experimental panels.

[panels.tsv](panels.tsv) maps each experimental panel to its scenario (`scenario`), plotting script (`scripts`), output filename (`rendered_pdf`), and reference PDF path (`pdf`). [plot.py](../plot.py) uses this mapping to rename each generated PDF to match the paper, for example, `fig3a.pdf`.

## Quick reproduction

After [setting up the plotting environment](../README.md#reproduce-the-ns-3-figures), run this command from the repository root.

```bash
python plot.py --case all --quick-start
```

The command reads archived summaries from `paper/data/` and writes to `figures/paper/`. The supplied archive has no FPGA captures, so it writes 24 ns-3 panels. With captures for all four FPGA cases, it writes 56 panels. Use `python plot.py --list` to see the available cases.

To plot one case after rerunning it, use a command such as `python plot.py --case sndlib --reproduce`. This reads `results/` and writes to `figures/`.

## Data layout

The [archive](data/) includes the native ns-3 summary tables needed by the plotters. You supply the FPGA captures. The same paths work under `paper/data/` and [local results](../results/). Local runs also produce auxiliary tables that the plotters ignore. Keep all inputs for a plotting command under the same data root.

```text
<data-root>/
├── ns3/
│   ├── sndlib/
│   │   ├── across-load/bm-summary.csv
│   │   └── by-load/<load_label>/voq-hit-rate-summary.csv
│   ├── mawi-trace/
│   │   ├── across-load/bm-summary.csv
│   │   └── by-load/<load_label>/voq-hit-rate-summary.csv
│   └── leaf-spine-ai/ai-workload-summary.csv
├── fpga/
│   ├── pathological/<method>/*.csv
│   ├── differentiation/<method>/*.csv
│   ├── granularity/<method>/*.csv
│   └── reactive/<method>/*.csv
└── crosscheck/              # Archived inputs for Figures 24 and 25
    ├── ns3/
    │   ├── buffer-occupancy.csv
    │   └── memory-throughput.csv
    └── fpga/
        ├── bbm/*.csv
        └── dt/*.csv
```

## ns-3 summary fields

**Backbone workloads.** Each `across-load/bm-summary.csv` contains 216 records covering 27 buffer management policies and eight loads from 20% through 90%. The [backbone plotter](../scripts/ns3/backbone/plot.py) selects rows by `bm` and `load_percent` and reads `drop_rate` and `sram_hit_rate`. It uses `load_label` to find the matching virtual output queue (VOQ) table, for example `50G-20%` for SNDlib and `20%` for MAWI.

For the original Themis and its 8/0.25 variant, the plotter sums `sram_unique_dequeue_pkts` and `dram_unique_dequeue_pkts` by output port across priorities and epochs. It computes each active port's hit rate and takes the minimum for Figures 26 and 30.

**Leaf-spine AI workload.** The 84 records cover 21 policies and four message sizes (32, 64, 128, and 256 MB) for 64-host AllToAllv groups on the `8x16x8-400g` topology. The [AI plotter](../scripts/ns3/leaf_spine_ai/plot.py) reads `avg_switch_loss_rate` and `worst_switch_loss_rate` for packet loss. For each message size, it divides `avg_jct_ns` and `max_jct_ns` by the matching BBM values for Figure 15. Figure 29 uses the original Themis maximum as the denominator.

The archived `crosscheck/` tables support Figures 24 and 25. They are retained as reference data and are not selected by the current command-line cases.

## FPGA captures

For the four FPGA scenarios, put each method's captures in its own directory under `fpga/<scenario>/`. Keep the original filenames, including `port.csv`, `total_dropped_pkt.csv`, `sram_usage.csv`, `dram_usage.csv`, `dram_read_throughput.csv`, and `dram_write_throughput.csv`. Queue and flow panels can also require `voq_len.csv` and other VOQ or throughput traces. The `motivation-*` CLI names map to these existing capture directories.

| Scenario | Method directories |
| --- | --- |
| `motivation-1` → [pathological](../scripts/fpga/pathological/plot.py) | `bbm`, `dt`, `dt-2d2s` |
| `motivation-2` → [differentiation](../scripts/fpga/differentiation/plot.py) | `bbm`, `dt`, `small_dram`, `large_dram` |
| `motivation-3` → [granularity](../scripts/fpga/granularity/plot.py) | `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` |
| `motivation-4` → [reactive](../scripts/fpga/reactive/plot.py) | `bbm`, `dt`, `dt-2d` |

An explicit `motivation-*` case requires the corresponding captures. `--case all` reports and skips FPGA cases with no capture files. Incomplete captures can still cause an error.

## Reproducibility notes

The archived backbone summaries differ from the data shown in the reference PDFs. Selecting `--case all` keeps the two panels of Figure 14 on a shared y-axis. The upper limit is 8% above the largest plotted loss rate across MAWI and SNDlib. Plotting one workload alone uses only its own peak.

The current ns-3 processing computes the Themis hit rate as `1 - DRAM dequeues / SRAM dequeues`. The archived plotting code used `SRAM dequeues / (SRAM dequeues + DRAM dequeues)`, so hit-rate panels can differ between the two versions.

The archived 5 µs bins in Figures 24 and 25 can produce different curves from the original event traces. The archive also notes that Figures 3(a) and 4(a) mark a migration time of 35 µs. The authors measured 29 µs when they replotted the Scenario 1 data.

Shared colors, markers, and fills are defined in [styles.py](../scripts/common/styles.py). Font and line-width settings are in [paper.mplstyle](../scripts/common/paper.mplstyle). Legend placement, panel alignment, and PDF export are handled by [plotting.py](../scripts/common/plotting.py).
