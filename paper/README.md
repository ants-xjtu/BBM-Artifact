# Paper figures and archived data

The [figure index](FIGURES.md) links to all 65 [reference PDFs](figures/). Figure 2 shows hardware specifications and serves as a reference only. The remaining 24 figures contain 64 experimental panels.

[panels.tsv](panels.tsv) maps each experimental panel to its scenario (`scenario`), plotting script (`scripts`), output filename (`rendered_pdf`), and reference PDF path (`pdf`). [plot.py](../plot.py) uses this mapping to rename each generated PDF to match the paper, for example, `fig3a.pdf`.

## Quick reproduction

After [setting up the plotting environment](../README.md#reproduce-the-paper-figures), run this command from the repository root.

```bash
python plot.py --case all --quick-start
```

The command reads `paper/data/` and writes 64 PDFs to `figures/`. It includes the 32 FPGA panels, 24 ns-3 panels, and eight FPGA and ns-3 comparisons. Use `python plot.py --list` to see the available scenarios, or `python plot.py --case scenario-2 --quick-start` to draw just the nine Scenario 2 FPGA panels.

To plot one scenario after rerunning it, use a command such as `python plot.py --case sndlib --reproduce`. This reads `results/` and writes to `figures/`. The two modes differ only in their data root, and same-named PDFs in `figures/` are overwritten by the latest run.

## Data layout

The [archived inputs](data/) come from `hybrid-buffer-figure-data.zip`. The archive's `panels.tsv` and `panel-sources.tsv` identify the measurements for each panel. Plotting from this checkout needs neither the ZIP nor the raw experiment directories. The data root is `paper/data/` for archived inputs and [`results/`](../results/) for local runs. In both trees, `scenario-N` ranges from `scenario-1` to `scenario-4`.

The source ZIP has SHA-256 digest `6b370001700318ab501f8f4abf9812cc533e247e1a7709572cd348811c6d3565`. To verify the extracted files, run `sha256sum -c SHA256SUMS` from the extraction directory.

```text
<data-root>/
├── motivation/
│   └── scenario-N/<non-BBM method>/
├── evaluation/
│   ├── fpga/
│   │   └── scenario-N/bbm/
│   │       ├── buffer-summary.csv
│   │       ├── dram_*_throughput.csv
│   │       └── dram_voq_len.csv       # scenarios 2 and 3
│   └── ns3/
│       ├── sndlib/{across-load,by-load}/
│       ├── mawi-trace/{across-load,by-load}/
│       └── leaf-spine-ai/ai-workload-summary.csv
└── appendix/
    ├── crosscheck/ns3/
    │   ├── buffer-occupancy.csv
    │   └── memory-throughput.csv
    ├── themis-sweep/<workload>/
    └── fpga-supplement/scenario-N/
        ├── port-utilization.tsv
        └── bbm/*_voq_len.csv          # scenarios 1–3
```

The [FPGA converter](../scripts/common/fpga/summarize.py) reads the ZIP's original
`fpga-results/` and `analysis/` directories. It keeps non-BBM queue states
(`voq_state.csv`) with their motivation captures. It places the BBM queue traces
in `appendix/fpga-supplement/scenario-N/bbm/` and copies `dram_voq_len.csv` into
the evaluation directories for scenarios 2 and 3, where Figures 11 and 12 also use it.

Each workload in `appendix/themis-sweep/` contains the Themis rows from its
evaluation tables. [run.py](../run.py) extracts these rows automatically for local
runs. To regenerate the archived subsets from the repository root, run the
following command.

```bash
for workload in sndlib mawi-trace leaf-spine-ai; do
    python scripts/appendix/themis-sweep/summarize.py "paper/data/evaluation/ns3/$workload" \
        --output-dir "paper/data/appendix/themis-sweep/$workload"
done
```

## ns-3 summary fields

**Backbone workloads.** Each archived evaluation table at `evaluation/ns3/<workload>/across-load/bm-summary.csv` contains 152 records covering the 19 plotted buffer management policies and eight loads from 20% through 90%. The [SNDlib plotter](../scripts/evaluation/ns3/sndlib/plot.py) and [MAWI plotter](../scripts/evaluation/ns3/mawi-trace/plot.py) select rows by `bm` and `load_percent` and read `drop_rate`. The [Themis plotter](../scripts/appendix/themis-sweep/plot.py) also reads `sram_hit_rate` and uses `load_label` to find the matching virtual output queue (VOQ) table at `by-load/<load_label>/voq-hit-rate-summary.csv`. Sample labels include `50G-20%` for SNDlib and `20%` for MAWI.

For the original Themis and its 8/0.25 variant, the plotter sums `sram_unique_dequeue_pkts` and `dram_unique_dequeue_pkts` by output port across priorities and epochs. It computes each active port's hit rate and takes the minimum for Figures 26 and 30.

**Leaf-spine AI workload.** The 68 records in the archived evaluation table cover 17 policies and four message sizes (32, 64, 128, and 256 MB) for 64-host AllToAllv groups on the `8x16x8-400g` topology. The [AI plotter](../scripts/evaluation/ns3/leaf-spine-ai/plot.py) reads `avg_switch_loss_rate` and `worst_switch_loss_rate` for packet loss. For each message size, it divides `avg_jct_ns` and `max_jct_ns` by the matching BBM values for Figure 15. Figure 29 uses the original Themis maximum as the denominator. Its additional runs have `status=CCT_ONLY` because the archive supplies completion records for them. The five policies in Figure 16 require both switch loss fields. The shared [Themis sweep plotter](../scripts/appendix/themis-sweep/plot.py) reads the filtered workload table for Figure 29.

**FPGA and ns-3 comparisons.** `python plot.py --case crosscheck --quick-start` draws Figures 24 and 25. The plotter reads the ns-3 tables from `appendix/crosscheck/ns3/` and uses the BBM and DT captures from `evaluation/fpga/scenario-2/bbm/` and `motivation/scenario-2/dt/`. Dedicated captures under `results/appendix/crosscheck/fpga/{bbm,dt}/` take precedence for local runs. Archived ns-3 occupancy records keep the event time in microseconds and allocated bytes for each method and memory tier. The reader also accepts local tables with a column per method and tier. DRAM throughput uses duration-weighted 5 µs bins over the first 300 µs.

## FPGA captures

The archive contains 15 FPGA captures across four scenarios. Non-BBM captures are under
`paper/data/motivation/scenario-N/`, BBM captures are under
`paper/data/evaluation/fpga/scenario-N/bbm/`, and supplementary queue and port
inputs are under `paper/data/appendix/fpga-supplement/scenario-N/`. Each
`buffer-summary.csv` stores the original 400 MHz sample index and SRAM and DRAM
occupancy in 512-byte cells. For methods with drop annotations it also stores
the cumulative number of dropped 8 KiB packets. The other CSVs are included
where the panel needs them. They preserve the 1 µs throughput counters,
per-queue occupancy for active ports, and the initial queue state and subsequent
transitions. Figure 31 uses the archived percentages for backlogged intervals
and burst windows in `port-utilization.tsv`.

| Scenario | Motivation scripts (Figures 3–7) | Evaluation scripts (Figures 10–13) | Supplement scripts (Figures 31–34) | Method directories |
| --- | --- | --- | --- | --- |
| `scenario-1` | [scenario-1](../scripts/motivation/scenario-1/plot.py) | [scenario-1](../scripts/evaluation/fpga/scenario-1/plot.py) | [scenario-1](../scripts/appendix/fpga-supplement/scenario-1/plot.py) | `bbm`, `dt`, `dt-2d2s` |
| `scenario-2` | [scenario-2](../scripts/motivation/scenario-2/plot.py) | [scenario-2](../scripts/evaluation/fpga/scenario-2/plot.py) | [scenario-2](../scripts/appendix/fpga-supplement/scenario-2/plot.py) | `bbm`, `dt`, `small_dram`, `large_dram` |
| `scenario-3` | [scenario-3](../scripts/motivation/scenario-3/plot.py) | [scenario-3](../scripts/evaluation/fpga/scenario-3/plot.py) | [scenario-3](../scripts/appendix/fpga-supplement/scenario-3/plot.py) | `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` |
| `scenario-4` | [scenario-4](../scripts/motivation/scenario-4/plot.py) | [scenario-4](../scripts/evaluation/fpga/scenario-4/plot.py) | [scenario-4](../scripts/appendix/fpga-supplement/scenario-4/plot.py) | `bbm`, `dt`, `dt-2d` |

For local captures, place non-BBM files for Figures 3–7 under
`results/motivation/scenario-N/<method>/` and BBM files for Figures 10–13 under
`results/evaluation/fpga/scenario-N/bbm/`. Supplement data belongs under
`results/appendix/fpga-supplement/scenario-N/`. Supply `port-utilization.tsv` for a
scenario, or raw `port.csv` and `voq_len.csv` files for each method. Scenarios 1–3 also
need the BBM queue traces in the supplement directory.

For each section, the plotter checks `scenario-N/` first and falls back to
`case-N/` if the new directory has no measurements. If the evaluation or
supplement section has no captures, it also checks for a combined capture
under `results/motivation/scenario-N/` or `results/motivation/case-N/`.
Older paths under
`results/fpga/motivation-<n>/`, `results/fpga/<old scenario name>/`,
`results/fpga/motivation_<n>/`, and `results/fpga-results/motivation_<n>/`
remain accepted. The old scenario names are `pathological`, `differentiation`,
`granularity`, and `reactive` for scenarios 1 through 4.

To regenerate the FPGA summaries from the extracted ZIP, run the following command from the repository root. The input directory must contain the original `fpga-results/motivation_1/` through `fpga-results/motivation_4/` directories and `analysis/31a-ports.tsv` through `31d-ports.tsv`.

```bash
python -m scripts.common.fpga.summarize /path/to/extracted-archive paper/data
```

The summarizer writes the normalized FPGA trees under
`paper/data/motivation/`, `paper/data/evaluation/fpga/`, and
`paper/data/appendix/fpga-supplement/`. The archive's underscore-separated
input names remain unchanged. Shared FPGA conversion and plotting helpers now
live under `scripts/common/fpga/`.

The reader supports hexadecimal `sram_usage.csv` and `dram_usage.csv`, decimal
`*_buffer_usage.csv`, and `total_dropped_pkt.csv`. Keep the required throughput
and queue traces.

## Reproducibility notes

Selecting `--case all` keeps the two panels of Figure 14 on a shared y-axis. The upper limit is 8% above the largest plotted loss rate across MAWI and SNDlib. Plotting one workload alone uses only its own peak.

For Figures 26 and 30, the archived tables mark the paper formula with `hit_rate_definition=sram_over_total`. The plotter uses `SRAM dequeues / (SRAM dequeues + DRAM dequeues)` for those rows. Local ns-3 tables without that field retain the current formula, `1 - DRAM dequeues / SRAM dequeues`.

Shared colors, markers, and fills are defined in [styles.py](../scripts/common/styles.py). Font and line-width settings are in [paper.mplstyle](../scripts/common/paper.mplstyle). Legend placement, panel alignment, and PDF export are handled by [plotting.py](../scripts/common/plotting.py).

### Motivation panels

In `hybrid_buffer.tar`, `exp/plot-all.sh` launches `exp/plot.py` through Bazel.
That entry point passes the registry in `exp/scenarios.py` to
`exp/plotting/runner.py`. The runner calls the base renderers in
`exp/plotting/renderers.py`, which read FPGA counters through `lib/fpga.py`.
It then applies the functions registered by the scenario's `config.py`.

For Figures 3–7 in this repository, [plot.py](../plot.py) calls the selected scenario's `plot.py`.
Each scenario lists its policies and callbacks in `config.py`. The
[FPGA renderers](../scripts/common/fpga/renderers.py) read the counters, draw
the base curves, apply the matching callback, and save the panel. This workflow
requires neither the tar file nor Bazel. BBM panels still use the separate
[FPGA evaluation scripts](../scripts/evaluation/fpga/).

| Scenario | Original scenario | Customizations |
| --- | --- | --- |
| 1 | `pathological` | [Migration and SRAM saturation](../scripts/motivation/scenario-1/buffer.py) and [DRAM throughput averages](../scripts/motivation/scenario-1/bandwidth.py) |
| 2 | `differentiation` | [Drop markers](../scripts/motivation/scenario-2/buffer.py) and [three-policy comparison](../scripts/motivation/scenario-2/drop.py) |
| 3 | `granularity` | [Drop markers for each queue allocation](../scripts/motivation/scenario-3/buffer.py) |
| 4 | `reactive` | [Migration and drop markers](../scripts/motivation/scenario-4/buffer.py) |

The archived panels use the original scripts' migration labels of 35 µs in
Figures 3(a) and 4(a), and 19 µs and 4 µs in Figures 7(a) and 7(b).
For local captures, [migration.py](../scripts/motivation/migration.py) uses
the transitions in `voq_state.csv`. If that file is missing, the plotter
warns and uses the paper's annotation time. The original Scenario 1 capture
gives 29 µs from the queue states. Figure 4(a) places the annotation above
the legend to keep both labels legible. The measured read/write averages round to
324/321 Gbps in Figure 3(b) and 203/479 Gbps in Figure 4(b), which differ
from the reference PDF labels.

Figure 5 uses a 280 µs window and a 4 MB occupancy limit for all three policies.
As in the reference PDF, the peak of the large-DRAM trace in Figure 5(c)
extends above that limit. The full trace is available in the
[archived counters](data/motivation/scenario-2/large_dram/buffer-summary.csv).
