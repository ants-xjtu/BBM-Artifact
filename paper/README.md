# Paper figures and archived data

The [figure index](FIGURES.md) links to all 65 [reference PDFs](figures/). Figure 2 shows hardware specifications and serves as a reference only. The remaining 24 figures contain 64 experimental panels.

[panels.tsv](panels.tsv) maps each experimental panel to its scenario (`scenario`), plotting script (`scripts`), output filename (`rendered_pdf`), and reference PDF path (`pdf`). [plot.py](../plot.py) uses this mapping to rename each generated PDF to match the paper, for example, `fig3a.pdf`.

## Quick reproduction

After [setting up the plotting environment](../README.md#reproduce-the-paper-figures), run this command from the repository root.

```bash
python plot.py --case all --quick-start
```

The command reads `paper/data/` and writes 64 PDFs to `figures/`. It includes the 32 FPGA panels, 24 ns-3 panels, and eight FPGA and ns-3 comparisons. Use `python plot.py --list` to see the available cases, or `python plot.py --case motivation-2 --quick-start` to draw just the nine Scenario 2 FPGA panels.

To plot one case after rerunning it, use a command such as `python plot.py --case sndlib --reproduce`. This reads `results/` and writes to `figures/`. The two modes differ only in their data root, and same-named PDFs in `figures/` are overwritten by the latest run.

## Data layout

The [archived inputs](data/) come from `hybrid-buffer-figure-data.zip`. The archive's `panels.tsv` and `panel-sources.tsv` identify the measurements for each panel. Plotting from this checkout needs neither the ZIP nor the raw experiment directories. Local runs use the same scenario names under [results](../results/).

The source ZIP has SHA-256 digest `6b370001700318ab501f8f4abf9812cc533e247e1a7709572cd348811c6d3565`. To verify the extracted files, run `sha256sum -c SHA256SUMS` from the extraction directory.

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
│   ├── motivation-1/
│   ├── motivation-2/
│   ├── motivation-3/
│   └── motivation-4/         # same layout for all four cases
│       ├── port-utilization.tsv
│       └── <method>/
│           ├── buffer-summary.csv
│           ├── dram_*_throughput.csv
│           ├── *_voq_len.csv
│           └── voq_state.csv
└── crosscheck/
    └── ns3/
        ├── buffer-occupancy.csv
        └── memory-throughput.csv
```

## ns-3 summary fields

**Backbone workloads.** Each archived `across-load/bm-summary.csv` contains 152 records covering the 19 plotted buffer management policies and eight loads from 20% through 90%. The [backbone plotter](../scripts/ns3/backbone/plot.py) selects rows by `bm` and `load_percent` and reads `drop_rate` and `sram_hit_rate`. It uses `load_label` to find the matching virtual output queue (VOQ) table, for example `50G-20%` for SNDlib and `20%` for MAWI.

For the original Themis and its 8/0.25 variant, the plotter sums `sram_unique_dequeue_pkts` and `dram_unique_dequeue_pkts` by output port across priorities and epochs. It computes each active port's hit rate and takes the minimum for Figures 26 and 30.

**Leaf-spine AI workload.** The 68 archived records cover 17 policies and four message sizes (32, 64, 128, and 256 MB) for 64-host AllToAllv groups on the `8x16x8-400g` topology. The [AI plotter](../scripts/ns3/leaf_spine_ai/plot.py) reads `avg_switch_loss_rate` and `worst_switch_loss_rate` for packet loss. For each message size, it divides `avg_jct_ns` and `max_jct_ns` by the matching BBM values for Figure 15. Figure 29 uses the original Themis maximum as the denominator. Its additional runs have `status=CCT_ONLY` because the archive supplies completion records for them. The five policies in Figure 16 require both switch loss fields.

**FPGA and ns-3 comparisons.** `python plot.py --case crosscheck --quick-start` draws Figures 24 and 25. The plotter reuses the shared FPGA `motivation-2/{bbm,dt}` inputs from `paper/data/fpga/`. Archived ns-3 occupancy records keep the event time in microseconds and allocated bytes for each method and memory tier. The reader also accepts local tables with a column per method and tier. DRAM throughput uses duration-weighted 5 µs bins over the first 300 µs.

## FPGA captures

The archive has 15 method directories grouped under the canonical `fpga/motivation-1/` through `fpga/motivation-4/` directories. Each `buffer-summary.csv` stores the original 400 MHz sample index and SRAM and DRAM occupancy in 512-byte cells. For methods with drop annotations it also stores the cumulative number of dropped 8 KiB packets. The other CSVs are included where the panel needs them. They preserve the 1 µs throughput counters, per-queue occupancy for active ports, and the initial queue state and subsequent transitions. Figure 31 uses the archived percentages for backlogged intervals and burst windows in `port-utilization.tsv`.

| Data directory | Existing plotting module | Method directories |
| --- | --- | --- |
| `motivation-1` | [pathological](../scripts/fpga/pathological/plot.py) | `bbm`, `dt`, `dt-2d2s` |
| `motivation-2` | [differentiation](../scripts/fpga/differentiation/plot.py) | `bbm`, `dt`, `small_dram`, `large_dram` |
| `motivation-3` | [granularity](../scripts/fpga/granularity/plot.py) | `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` |
| `motivation-4` | [reactive](../scripts/fpga/reactive/plot.py) | `bbm`, `dt`, `dt-2d` |

To regenerate the FPGA summaries from the extracted ZIP, run the following command from the repository root. The input directory must contain the original `fpga-results/motivation_1/` through `fpga-results/motivation_4/` directories and `analysis/31a-ports.tsv` through `31d-ports.tsv`.

```bash
python -m scripts.fpga.summarize /path/to/extracted-archive paper/data/fpga
```

The summarizer writes canonical `paper/data/fpga/motivation-1/` through `paper/data/fpga/motivation-4/` directories. Existing plotting modules under `scripts/fpga/{pathological,differentiation,granularity,reactive}/` and the ZIP's original underscore-separated input names remain unchanged.

For local captures, supply the original per-method files under the canonical `results/fpga/motivation-<n>/` directory. For compatibility, the reader checks the legacy `results/fpga/<old scenario name>/`, then `results/fpga/motivation_<n>/`, and then `results/fpga-results/motivation_<n>/`. The old scenario names are `pathological`, `differentiation`, `granularity`, and `reactive` for motivations 1 through 4. The reader supports hexadecimal `sram_usage.csv` and `dram_usage.csv`, decimal `*_buffer_usage.csv`, and `total_dropped_pkt.csv`. Keep the required throughput and queue traces. Without `port-utilization.tsv`, Figure 31 reads `port.csv` and `voq_len.csv` for each method. Dedicated captures in `results/crosscheck/fpga/{bbm,dt}/` take precedence over the shared `results/fpga/motivation-2/{bbm,dt}/` data for comparisons.

## Reproducibility notes

Selecting `--case all` keeps the two panels of Figure 14 on a shared y-axis. The upper limit is 8% above the largest plotted loss rate across MAWI and SNDlib. Plotting one workload alone uses only its own peak.

For Figures 26 and 30, the archived tables mark the paper formula with `hit_rate_definition=sram_over_total`. The plotter uses `SRAM dequeues / (SRAM dequeues + DRAM dequeues)` for those rows. Local ns-3 tables without that field retain the current formula, `1 - DRAM dequeues / SRAM dequeues`.

The current scripts and captures reproduce the same FPGA plots from summaries and from raw inputs. Figures 3–7 can differ from the reference PDFs in ticks and annotations. The Scenario 1 queue transitions give a migration time of 29 µs in Figures 3(a) and 4(a), while the reference labels show 35 µs. The measured read/write averages round to 324/321 Gbps in Figure 3(b) and 203/479 Gbps in Figure 4(b).

Shared colors, markers, and fills are defined in [styles.py](../scripts/common/styles.py). Font and line-width settings are in [paper.mplstyle](../scripts/common/paper.mplstyle). Legend placement, panel alignment, and PDF export are handled by [plotting.py](../scripts/common/plotting.py).
