# Experiments and paper figures

After [setup](../README.md#setup), run commands from the repository root.
Click a figure number for the reference PDF or a measurement name for the plotting script.
Use the first column as `--case` with [run.py](../run.py) and [plot.py](../plot.py).

```bash
python plot.py --case scenario-1 --quick-start  # Redraw one FPGA scenario
python plot.py --case all --quick-start         # Redraw all 64 panels
```

[Run experiments](#experiment-groups) · [Check results](#reproduction-notes) · [Find the data](#data-and-saved-results)

## FPGA scenarios

| `--case` | Motivation | BBM evaluation | Appendix |
| --- | --- | --- | --- |
| `scenario-1` | [DT vs. two queues with DRAM access](../scripts/motivation/scenario-1/plot.py)<br>[3(a)](../figures/motivation/scenario-1/reference-fig03a.pdf) · [3(b)](../figures/motivation/scenario-1/reference-fig03b.pdf) · [4(a)](../figures/motivation/scenario-1/reference-fig04a.pdf) · [4(b)](../figures/motivation/scenario-1/reference-fig04b.pdf) | [Occupancy and bandwidth](../scripts/evaluation/fpga/scenario-1/plot.py)<br>[10(a)](../figures/evaluation/fpga/scenario-1/reference-fig10a.pdf) · [10(b)](../figures/evaluation/fpga/scenario-1/reference-fig10b.pdf) | [Port utilization and queue occupancy](../scripts/appendix/fpga-supplement/scenario-1/plot.py)<br>[31(a)](../figures/appendix/fpga-supplement/scenario-1/reference-fig31a.pdf) · [32(a)](../figures/appendix/fpga-supplement/scenario-1/reference-fig32a.pdf) · [32(b)](../figures/appendix/fpga-supplement/scenario-1/reference-fig32b.pdf) |
| `scenario-2` | [Traffic placement and drops](../scripts/motivation/scenario-2/plot.py)<br>[5(a)](../figures/motivation/scenario-2/reference-fig05a.pdf) · [5(b)](../figures/motivation/scenario-2/reference-fig05b.pdf) · [5(c)](../figures/motivation/scenario-2/reference-fig05c.pdf) · [5(d)](../figures/motivation/scenario-2/reference-fig05d.pdf) | [Per-queue occupancy and writes](../scripts/evaluation/fpga/scenario-2/plot.py)<br>[11(a)](../figures/evaluation/fpga/scenario-2/reference-fig11a.pdf) · [11(b)](../figures/evaluation/fpga/scenario-2/reference-fig11b.pdf) | [Port utilization and flow occupancy](../scripts/appendix/fpga-supplement/scenario-2/plot.py)<br>[31(b)](../figures/appendix/fpga-supplement/scenario-2/reference-fig31b.pdf) · [33(a)](../figures/appendix/fpga-supplement/scenario-2/reference-fig33a.pdf) · [33(b)](../figures/appendix/fpga-supplement/scenario-2/reference-fig33b.pdf) |
| `scenario-3` | [Bandwidth allocation](../scripts/motivation/scenario-3/plot.py)<br>[6(a)](../figures/motivation/scenario-3/reference-fig06a.pdf) · [6(b)](../figures/motivation/scenario-3/reference-fig06b.pdf) · [6(c)](../figures/motivation/scenario-3/reference-fig06c.pdf) · [6(d)](../figures/motivation/scenario-3/reference-fig06d.pdf) | [Occupancy and per-flow writes](../scripts/evaluation/fpga/scenario-3/plot.py)<br>[12(a)](../figures/evaluation/fpga/scenario-3/reference-fig12a.pdf) · [12(b)](../figures/evaluation/fpga/scenario-3/reference-fig12b.pdf) | [Port utilization and queue occupancy](../scripts/appendix/fpga-supplement/scenario-3/plot.py)<br>[31(c)](../figures/appendix/fpga-supplement/scenario-3/reference-fig31c.pdf) · [34(a)](../figures/appendix/fpga-supplement/scenario-3/reference-fig34a.pdf) · [34(b)](../figures/appendix/fpga-supplement/scenario-3/reference-fig34b.pdf) |
| `scenario-4` | [Passive vs. active DRAM](../scripts/motivation/scenario-4/plot.py)<br>[7(a)](../figures/motivation/scenario-4/reference-fig07a.pdf) · [7(b)](../figures/motivation/scenario-4/reference-fig07b.pdf) | [Occupancy and bandwidth](../scripts/evaluation/fpga/scenario-4/plot.py)<br>[13(a)](../figures/evaluation/fpga/scenario-4/reference-fig13a.pdf) · [13(b)](../figures/evaluation/fpga/scenario-4/reference-fig13b.pdf) | [Port utilization](../scripts/appendix/fpga-supplement/scenario-4/plot.py)<br>[31(d)](../figures/appendix/fpga-supplement/scenario-4/reference-fig31d.pdf) |

## ns-3 workloads

| `--case` | Main evaluation | Ablation | Themis sweep |
| --- | --- | --- | --- |
| `mawi-trace` | [Packet loss](../scripts/evaluation/ns3/mawi-trace/plot.py)<br>[14(a)](../figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf) | [Component effects](../scripts/evaluation/ablation/plot.py)<br>[17(a)](../figures/evaluation/ablation/reference-fig17a.pdf) | [Hit rate and loss](../scripts/appendix/themis-sweep/plot.py)<br>[26(b)](../figures/appendix/themis-sweep/mawi-trace/reference-fig26b.pdf) · [28(a)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28a.pdf) · [28(b)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28b.pdf) · [28(c)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28c.pdf) · [28(d)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28d.pdf) · [30(b)](../figures/appendix/themis-sweep/mawi-trace/reference-fig30b.pdf) |
| `sndlib` | [Packet loss](../scripts/evaluation/ns3/sndlib/plot.py)<br>[14(b)](../figures/evaluation/ns3/sndlib/reference-fig14b.pdf) | [Component effects](../scripts/evaluation/ablation/plot.py)<br>[17(b)](../figures/evaluation/ablation/reference-fig17b.pdf) | [Hit rate and loss](../scripts/appendix/themis-sweep/plot.py)<br>[26(a)](../figures/appendix/themis-sweep/sndlib/reference-fig26a.pdf) · [27(a)](../figures/appendix/themis-sweep/sndlib/reference-fig27a.pdf) · [27(b)](../figures/appendix/themis-sweep/sndlib/reference-fig27b.pdf) · [27(c)](../figures/appendix/themis-sweep/sndlib/reference-fig27c.pdf) · [27(d)](../figures/appendix/themis-sweep/sndlib/reference-fig27d.pdf) · [30(a)](../figures/appendix/themis-sweep/sndlib/reference-fig30a.pdf) |
| `leaf-spine-ai` | [AllToAllv completion time and loss](../scripts/evaluation/ns3/leaf-spine-ai/plot.py)<br>[15(a)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig15a.pdf) · [15(b)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig15b.pdf) · [16(a)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig16a.pdf) · [16(b)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig16b.pdf) | — | [Maximum completion time](../scripts/appendix/themis-sweep/plot.py)<br>[29(a)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29a.pdf) · [29(b)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29b.pdf) · [29(c)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29c.pdf) · [29(d)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29d.pdf) |

A workload name selects both the main evaluation and the sweep. To plot either
part separately, specify the group and workload.

```bash
python plot.py --case ns3-main --workload sndlib --quick-start      # 14(b), 17(b)
python plot.py --case themis-sweep --workload sndlib --quick-start  # 26(a), 27, 30(a)
```

## FPGA and ns-3 comparison

| `--case` | Scenario 2 with BBM | Scenario 2 with DT |
| --- | --- | --- |
| `crosscheck` | [Occupancy and bandwidth](../scripts/appendix/crosscheck/plot.py)<br>[24(a)](../figures/appendix/crosscheck/reference-fig24a.pdf) · [24(b)](../figures/appendix/crosscheck/reference-fig24b.pdf) · [24(c)](../figures/appendix/crosscheck/reference-fig24c.pdf) · [24(d)](../figures/appendix/crosscheck/reference-fig24d.pdf) | [Occupancy and bandwidth](../scripts/appendix/crosscheck/plot.py)<br>[25(a)](../figures/appendix/crosscheck/reference-fig25a.pdf) · [25(b)](../figures/appendix/crosscheck/reference-fig25b.pdf) · [25(c)](../figures/appendix/crosscheck/reference-fig25c.pdf) · [25(d)](../figures/appendix/crosscheck/reference-fig25d.pdf) |

Panels (a) and (b) show SRAM and DRAM occupancy. Panels (c) and (d) show
DRAM read and write bandwidth. The archive uses Scenario 2 captures. A new
`crosscheck` run collects its own FPGA measurements for BBM and DT.

## Experiment groups

After [setup](../README.md#rerun-the-experiments), choose a row and run its
commands from left to right. For locally built bitstreams, add `--fpga-images rebuild`
to the `run.py` commands that use the FPGA.

| Paper figures | Run and process | Plot local results | PDFs |
| --- | --- | --- | ---: |
| Main paper (3–7, 10–17) | `python run.py --case main` | `python plot.py --case main --reproduce` | 30 |
| Main ns-3 workloads and ablation (14–17) | `python run.py --case ns3-main` | `python plot.py --case ns3-main --reproduce` | 8 |
| Themis sweep (26–30) | `python run.py --case themis-sweep` | `python plot.py --case themis-sweep --reproduce` | 16 |
| FPGA scenarios (3–7, 10–13, 31–34) | `python run.py --case fpga` | `python plot.py --case fpga --reproduce` | 32 |
| FPGA and ns-3 comparison (24–25) | `python run.py --case crosscheck` | `python plot.py --case crosscheck --reproduce` | 8 |
| Main paper and appendix | `python run.py --case all` | `python plot.py --case all --reproduce` | 64 |

To plot archived data, skip `run.py` and replace `--reproduce` with `--quick-start`.
Use `python plot.py --list` to list all cases.

### AI workload

After [building ns-3](../README.md#1-build-ns-3), run the AI workload for
Figures 15 and 16. It generates its own traffic and needs no FPGA.

```bash
python run.py --case ns3-main --workload leaf-spine-ai
python plot.py --case ns3-main --workload leaf-spine-ai --reproduce
```

Expect four PDFs under [figures/evaluation/ns3/leaf-spine-ai/](../figures/evaluation/ns3/leaf-spine-ai/).

### Run options

A fresh full run includes 374 ns-3 simulations and 148 FPGA captures, six of them
for the comparison. The two platforms run in parallel by default.

- Preview a run with `--dry-run`. Use `--serial-platforms` to run the groups sequentially.
- Limit ns-3 concurrency with `-j 8` (default 24). FPGA methods run one at a time.
- Repeat a command to resume. Add `--force` to repeat completed measurements.

To run the comparison one platform at a time, collect both sets of measurements before plotting.

```bash
python run.py --case crosscheck --platform ns3
python run.py --case crosscheck --platform fpga
python plot.py --case crosscheck --reproduce
```

## Reproduction notes

Compare `quick-start-fig*.pdf` (archived data) or `reproduce-fig*.pdf` (local results)
with the matching `reference-fig*.pdf` in the same [figure directory](../figures/).

**Figure 14.** Plot both workloads together with `--case ns3-main` to match
the shared y-axis. BBM had no packet loss through 80% load. The table shows
packet loss at 90% load.

| Workload | BBM | DT-Hybrid | Themis (8/0.25) | Occamy-Hybrid | LQD-Hybrid |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MAWI](data/evaluation/ns3/mawi-trace/across-load/bm-summary.csv) | 0.9666% | 15.4412% | 22.0693% | 12.7601% | 11.7214% |
| [SNDlib](data/evaluation/ns3/sndlib/across-load/bm-summary.csv) | 2.4534% | 17.8882% | 17.7224% | 12.2610% | 10.7582% |

**Figure 17.** At 90% load, adding parallelism, proactive migration and bandwidth
efficiency to DT reduced packet loss at each step.

| Workload | DT | + Parallelism | + Proactive migration | Full BBM |
| --- | ---: | ---: | ---: | ---: |
| [MAWI](data/evaluation/ablation/mawi-trace/bm-summary.csv) | 15.4412% | 5.4213% | 4.0642% | 0.9666% |
| [SNDlib](data/evaluation/ablation/sndlib/bm-summary.csv) | 17.8882% | 7.7209% | 6.1808% | 2.4534% |

The 18 December 2026 backbone rerun matched all 112 distinct loss values in
Figures 14 and 17 using ns-3 `619c09ba8` and Ramulator `4433a403` with a four-cycle
HBM read-to-write delay.

**Known differences**

- **Figures 24–25.** The comparison uses a 19-cycle HBM read-to-write delay. The paper used 30 cycles, which can change occupancy and bandwidth.
- **Figures 26 and 30.** All 4,096 counter pairs matched in the rerun. For SRAM and DRAM dequeue counts `S` and `D`, the archive uses `S/(S+D)` while local summaries use `1-D/S`.
- **Figures 27 and 28, panels (a), (c) and (d).** The rerun matched 281 of 304 backbone loss values. All 23 differences involved Themis swap-out 16 and swap-in 0.125, 0.25 or 0.5. Historical SNDlib runs used a different HBM profile. Historical MAWI timing remains unverified.
- **Figure 31(a).** Updated Scenario 1 captures changed the DT port utilization in the first 100 µs to [91.56%, 90.88%, 90.24% and 89.60%](data/appendix/fpga-supplement/scenario-1/port-utilization.tsv). BBM values are unchanged.

## Data and saved results

`--quick-start` reads [data/](data/) directly. The original ZIP files are optional.
`--reproduce` reads local summaries in `results/` and decoded FPGA captures in
`fpga/results/scenario-N/<method>/`.

| Figures | Archived inputs |
| --- | --- |
| 3–7, 10–13 | [Baseline captures](data/motivation/) and [BBM captures](data/evaluation/fpga/) |
| 14–17 | [ns-3 summaries](data/evaluation/ns3/) and [ablation tables](data/evaluation/ablation/) |
| 24–25 | [ns-3 occupancy and throughput](data/appendix/crosscheck/ns3/) and Scenario 2 [BBM](data/evaluation/fpga/scenario-2/bbm/) and [DT](data/motivation/scenario-2/dt/) captures |
| 26–30 | [Themis sweep summaries and per-load counters](data/appendix/themis-sweep/) |
| 31–34 | [Port utilization and queue occupancy](data/appendix/fpga-supplement/) |

To reprocess a complete set of raw records in `ns3/results/` and `fpga/results/`
without running simulations or accessing the board, run these commands.

```bash
python run.py --case all --process-only
python plot.py --case all --reproduce
```

<details>
<summary>Read the ns-3 tables</summary>

The archived evaluation tables combine the main and sweep policies. Local runs
summarize the groups separately and reuse 20 common simulations.

| Workload | Archived evaluation rows | Local main rows | Local ablation subset | Themis sweep rows |
| --- | ---: | ---: | ---: | ---: |
| MAWI | 152 | 56 | 32 | 104 |
| SNDlib | 152 | 56 | 32 | 104 |
| Leaf-spine AI | 68 | 20 | — | 52 |

- For backbone loss, multiply `drop_rate` in `across-load/bm-summary.csv` by 100. The [ablation tables](data/evaluation/ablation/) contain four policies at eight loads. Figures 26 and 30 use `by-load/<load_label>/voq-hit-rate-summary.csv` to find the lowest active port hit rate.
- For the [AI workload](data/evaluation/ns3/leaf-spine-ai/ai-workload-summary.csv), Figure 15 normalizes completion times to BBM at each message size. Figure 29 uses Original Themis. Figure 16 uses `avg_switch_loss_rate` and `worst_switch_loss_rate`.
- For the [comparison](data/appendix/crosscheck/ns3/), `buffer-occupancy.csv` reports bytes by memory tier and `memory-throughput.csv` covers the first 300 µs in 5 µs bins.

</details>

<details>
<summary>Import decoded FPGA captures</summary>

If `fpga/results/scenario-N/` has no decoded tables, put one export per method
in `results/motivation/scenario-N/<method>/`. Keep sample counts aligned across
methods. Existing `buffer-summary.csv` and `port-utilization.tsv` take precedence
over the corresponding exports.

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

For Figures 24 and 25, place the BBM and DT exports in
`results/appendix/crosscheck/fpga/{bbm,dt}/`. Each needs both buffer usage
files and both DRAM read and write throughput files.

</details>

<details>
<summary>Verify the source archives and rebuild summaries</summary>

| Source archive | Inputs used here | SHA-256 |
| --- | --- | --- |
| `hybrid-buffer-figure-data.zip` | All panels outside Scenario 1 | `6b370001700318ab501f8f4abf9812cc533e247e1a7709572cd348811c6d3565` |
| `motivation_1-paper-2026-12-18.zip` | Figures 3, 4, 10, 31(a) and 32 | `7bd39488437d746da03de359bf73297f562cf155f2936f232d102c0ddbd6292f` |

Run `sha256sum -c SHA256SUMS` beside each extracted manifest. The following
commands replace the corresponding tables under `paper/data/`. Convert the
main FPGA archive first, then refresh Scenario 1 from the separate package.

```bash
python -m scripts.common.fpga.summarize /path/to/extracted-archive paper/data
python -m scripts.common.fpga.summarize --case scenario-1 /path/to/motivation_1 paper/data

for workload in sndlib mawi-trace; do
    python scripts/evaluation/ablation/summarize.py "paper/data/evaluation/ns3/$workload" \
        --output-dir "paper/data/evaluation/ablation/$workload"
done
for workload in sndlib mawi-trace leaf-spine-ai; do
    python scripts/appendix/themis-sweep/summarize.py "paper/data/evaluation/ns3/$workload" \
        --output-dir "paper/data/appendix/themis-sweep/$workload"
done
```

</details>
