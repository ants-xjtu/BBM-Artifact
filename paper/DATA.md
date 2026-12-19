# Data and reproducibility notes

See the [experiment and figure index](README.md) for case names, reference PDFs and plotting commands.

## Data layout

Two archives supply the [plotting data](data/).
Plotting from this checkout needs neither ZIP. The data root is `paper/data/`
for archived inputs and [`results/`](../results/) for local runs. In both trees,
`scenario-N` ranges from `scenario-1` to `scenario-4`.

| Source archive | Inputs used here | SHA-256 |
| --- | --- | --- |
| `hybrid-buffer-figure-data.zip` | All panels outside Scenario 1 | `6b370001700318ab501f8f4abf9812cc533e247e1a7709572cd348811c6d3565` |
| `motivation_1-paper-2026-12-18.zip` | Figures 3, 4, 10, 31(a) and 32 | `7bd39488437d746da03de359bf73297f562cf155f2936f232d102c0ddbd6292f` |

The second archive records each capture in `motivation_1/sources.tsv`. Run
`sha256sum -c SHA256SUMS` in the directory containing each manifest to verify
the extracted files.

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
│   ├── ablation/
│   │   └── {mawi-trace,sndlib}/bm-summary.csv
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

For Section 6.3, [run.py](../run.py) extracts four policies from each backbone
summary into `evaluation/ablation/<workload>/bm-summary.csv`.
Each table has 32 rows covering `dt`, `dt-spill`, `bbm-bandwidth-agnostic`
and `bbm` at eight loads. The [ablation plotter](../scripts/evaluation/ablation/plot.py)
uses these rows for Figure 17(a) on MAWI and Figure 17(b) on SNDlib. Both
panels share the [ablation directory](../figures/evaluation/ablation/).

The archived evaluation tables combine the main and appendix policies.
For local runs, `ns3-main` and `themis-sweep` summarize raw simulations
independently. Each group can run first. Their shared policy,
`themis-sbm-o8-i0p25`, contributes eight records per backbone workload and
four AI records. The runner can reuse those 20 simulations across groups.

| Workload | Archived evaluation rows | Local main rows | Local ablation subset | Themis sweep rows |
| --- | ---: | ---: | ---: | ---: |
| MAWI | 152 | 56 | 32 | 104 |
| SNDlib | 152 | 56 | 32 | 104 |
| Leaf-spine AI | 68 | 20 | — | 52 |

The following commands rebuild the archived ablation and Themis tables from
the combined archived evaluation data. For local raw records, use
[`run.py --process-only`](README.md#saved-results).

```bash
for workload in sndlib mawi-trace; do
    python scripts/evaluation/ablation/summarize.py "paper/data/evaluation/ns3/$workload" \
        --output-dir "paper/data/evaluation/ablation/$workload"
done

for workload in sndlib mawi-trace leaf-spine-ai; do
    python scripts/appendix/themis-sweep/summarize.py "paper/data/evaluation/ns3/$workload" \
        --output-dir "paper/data/appendix/themis-sweep/$workload"
done
```

## ns-3 summary fields

**Backbone workloads.** Each archived evaluation table at `evaluation/ns3/<workload>/across-load/bm-summary.csv` contains 152 records covering the 19 plotted buffer management policies and eight loads from 20% through 90%. The [SNDlib plotter](../scripts/evaluation/ns3/sndlib/plot.py) and [MAWI plotter](../scripts/evaluation/ns3/mawi-trace/plot.py) select rows by `bm` and `load_percent` and read `drop_rate`. The [Themis plotter](../scripts/appendix/themis-sweep/plot.py) also reads `sram_hit_rate` and uses `load_label` to find the matching virtual output queue (VOQ) table at `by-load/<load_label>/voq-hit-rate-summary.csv`. Sample labels include `50G-20%` for SNDlib and `20%` for MAWI.

For the original Themis and its 8/0.25 variant, the plotter sums `sram_unique_dequeue_pkts` and `dram_unique_dequeue_pkts` by output port across priorities and epochs. It computes each active port's hit rate and takes the minimum for Figures 26 and 30.

**Leaf-spine AI workload.** The 68 records in the archived evaluation table cover 17 policies and four message sizes (32, 64, 128, and 256 MB) for 64-host AllToAllv groups on the `8x16x8-400g` topology. The [AI plotter](../scripts/evaluation/ns3/leaf-spine-ai/plot.py) reads `avg_switch_loss_rate` and `worst_switch_loss_rate` for packet loss. For each message size, it divides `avg_jct_ns` and `max_jct_ns` by the matching BBM values for Figure 15. Figure 29 uses the original Themis maximum as the denominator. Its additional runs have `status=CCT_ONLY` because the archive supplies completion records for them. The five policies in Figure 16 require both switch loss fields. The shared [Themis sweep plotter](../scripts/appendix/themis-sweep/plot.py) reads the filtered workload table for Figure 29.

**FPGA and ns-3 comparisons.** `python plot.py --case crosscheck --quick-start`
draws Figures 24 and 25. The plotter reads the ns-3 tables from
`appendix/crosscheck/ns3/` and uses the BBM and DT captures from
`evaluation/fpga/scenario-2/bbm/` and `motivation/scenario-2/dt/`.
For [local runs](README.md#compare-both-platforms), use the dedicated captures
under `results/appendix/crosscheck/fpga/{bbm,dt}/`.

The [crosscheck summarizer](../scripts/appendix/crosscheck/summarize.py)
converts the raw `star-sim-motivation-02` simulations to the archive format.
`buffer-occupancy.csv` records event time in microseconds and allocated bytes
per method and memory tier. When several events share a timestamp, the last
state wins. The reader also accepts older tables with a column per method
and tier. `memory-throughput.csv` contains 60 consecutive 5 µs bins over
the first 300 µs. Each read or write rate is weighted by the duration of
its overlap with the bin. Uncovered intervals contribute zero.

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

For local captures, `plot.py` first reads the decoded CSVs that `run.py` writes
to `fpga/results/scenario-N/<method>/`. If no decoded tables are present,
place or link one complete FPGA export per method at
`results/motivation/scenario-N/<method>/`. All three sections can share those
files. No summary conversion is needed. The following inputs cover the four
scenarios when a directory contains decoded experiment CSVs.

| Panels | Methods | CSV inputs |
| --- | --- | --- |
| 3a, 4a, 5, 6, 7 | All non-BBM methods | `sram_buffer_usage.csv` and `dram_buffer_usage.csv` |
| 5, 6, 7 | Non-BBM, scenarios 2–4 | `tm_dropped_pkts.csv` with `Sample in Buffer` and cumulative decimal `total_dropped_pkt` |
| 3a, 4a, 7 | Non-BBM, scenarios 1 and 4 | `voq_state.csv` for measured migration labels |
| 3b, 4b | Non-BBM, scenario 1 | `dram_total_throughput.csv` and `dram_write_throughput.csv` |
| 10a, 12a, 13a | BBM, scenarios 1, 3 and 4 | Both buffer usage files |
| 10b, 11b, 13b | BBM, scenarios 1, 2 and 4 | `dram_read_throughput.csv` and `dram_write_throughput.csv` |
| 11, 12b | BBM, scenarios 2 and 3 | `dram_voq_len.csv` for both scenarios, plus `dram_write_throughput.csv` for 12b |
| 31 | All methods | `port.csv`, `voq_len.csv` and optional `port_throughput.csv` |
| 32–34 | BBM, scenarios 1–3 | `sram_voq_len.csv` and `dram_voq_len.csv` |

Figure 31 uses per-cycle `cell_tx`, `port_tx` and `voq_len_i` to select
transmissions while queue i is nonempty. For each whole-microsecond burst
window it averages the exported `port_i` rates in Gbps and normalizes by 102.4
Gbps. If the rate export is absent or the window contains a partial bin, it
counts cells in the original trace. Keep aligned samples for each method and
equal capture lengths across methods.

Figures 3b and 4b use total DRAM request bandwidth minus writes. The separate
read counter measures returned data, which may arrive later. Figures 11b and
12b estimate per-flow shares from queue changes and measured aggregate writes.
For the separate crosscheck case, include both buffer usage files and both
DRAM read and write throughput files for scenario 2 BBM and DT.

Existing `buffer-summary.csv` and `port-utilization.tsv` take precedence over
the corresponding exports. Keep summaries from other runs out of the capture
directory. Split layouts may also place the BBM evaluation under
`results/evaluation/fpga/scenario-N/bbm/` and the complete supplement inputs
under `results/appendix/fpga-supplement/scenario-N/`.

For these manual imports, the plotter checks `scenario-N/` first and falls back to
`case-N/` if the new directory has no measurements. If the evaluation or
supplement section has no captures, it also checks for a combined capture
under `results/motivation/scenario-N/` or `results/motivation/case-N/`.
Older paths under
`results/fpga/motivation-<n>/`, `results/fpga/<old scenario name>/`,
`results/fpga/motivation_<n>/`, and `results/fpga-results/motivation_<n>/`
remain accepted. The old scenario names are `pathological`, `differentiation`,
`granularity`, and `reactive` for scenarios 1 through 4.

To regenerate all FPGA summaries, first process the original archive with its
`fpga-results/` and `analysis/` directories. Then refresh Scenario 1 from the
standalone package. To update only Scenario 1, run just the second command.

```bash
python -m scripts.common.fpga.summarize /path/to/extracted-archive paper/data
python -m scripts.common.fpga.summarize --case scenario-1 /path/to/motivation_1 paper/data
```

For Scenario 1, the standalone package pairs the original BBM run with the
`dt` and `dt-2d2s` runs from `motivation_1_bak/`. The raw occupancy and drop
counters start at sample zero. The decoded occupancy files omit that sample,
so the converter uses the raw counters for both DT methods. It recomputes
Figure 31(a) from the port and queue exports for all three methods.

The summarizer writes the normalized FPGA trees under
`paper/data/motivation/`, `paper/data/evaluation/fpga/`, and
`paper/data/appendix/fpga-supplement/`. The archive's underscore-separated
input names remain unchanged. Shared FPGA conversion and plotting helpers now
live under `scripts/common/fpga/`.

The reader supports hexadecimal `sram_usage.csv` and `dram_usage.csv`, decimal
`*_buffer_usage.csv`, and `total_dropped_pkt.csv`. Keep the required throughput
and queue traces.

## Reproducibility notes

Selecting `--case ns3-main`, `--case main` or `--case all` with both backbone workloads keeps the two panels of Figure 14 on a shared y-axis. The upper limit is 8% above the largest plotted loss rate across MAWI and SNDlib. Plotting one workload alone uses only its own peak.

For Figures 26 and 30, the archived tables mark the paper formula with `hit_rate_definition=sram_over_total`. The plotter uses `SRAM dequeues / (SRAM dequeues + DRAM dequeues)` for those rows. Local ns-3 tables without that field retain the current formula, `1 - DRAM dequeues / SRAM dequeues`.

Shared colors, markers, and fills are defined in [styles.py](../scripts/common/styles.py). Font and line-width settings are in [paper.mplstyle](../scripts/common/paper.mplstyle). Legend placement, panel alignment, and PDF export are handled by [plotting.py](../scripts/common/plotting.py).

### Motivation panels

For Figures 3–7 in this repository, [plot.py](../plot.py) calls the selected scenario's `plot.py`.
Each scenario lists its policies and callbacks in `config.py`. The
[FPGA renderers](../scripts/common/fpga/renderers.py) read the counters, draw
the base curves, apply the matching callback, and save the panel. BBM panels use the separate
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
warns and uses the paper's annotation time.

Both Scenario 1 DT captures give 35 µs from the queue states. Over the
first 100 µs, DT drops 58 packets and DT-2D2S drops none. The original
plotter computes read throughput as total throughput minus write throughput
in 5 µs bins. The read/write averages round to 328/328 Gbps in Figure 3(b)
and 204/479 Gbps in Figure 4(b).

The plotter uses TeX font metrics to reproduce the paper's 1.2 line spacing
in the migration callouts in Figures 3(a), 4(a) and 7. It applies the same
spacing to the two-line write label in Figure 4(b). Figure 4(a) places the
callout 0.25 MB above the SRAM occupancy at the migration time.

Figure 31(a) uses the same runs as Figures 3 and 4. The DT utilization over
the first 100 µs is 91.56%, 90.88%, 90.24% and 89.60% on ports 0–3.
The original archive used 92.16%, 90.88%, 91.52% and 91.52%. The backlogged
percentages also change slightly for both DT methods. The BBM measurements
are unchanged.

Figure 5 uses a 280 µs window and a 4 MB occupancy limit for all three policies.
As in the reference PDF, the peak of the large-DRAM trace in Figure 5(c)
extends above that limit. The full trace is available in the
[archived counters](data/motivation/scenario-2/large_dram/buffer-summary.csv).
