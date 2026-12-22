# Experiments and paper figures

The first column gives the `--case` value for [run.py](../run.py) and [plot.py](../plot.py).
Figure numbers link to reference PDFs. Descriptions link to plotting scripts.

## FPGA scenarios

| `--case` | Motivation | BBM evaluation | Appendix |
| --- | --- | --- | --- |
| `scenario-1` | [DT vs. two queues with DRAM access](../scripts/plot/motivation/scenario-1/plot.py)<br>[3(a)](../figures/motivation/scenario-1/reference-fig03a.pdf) · [3(b)](../figures/motivation/scenario-1/reference-fig03b.pdf) · [4(a)](../figures/motivation/scenario-1/reference-fig04a.pdf) · [4(b)](../figures/motivation/scenario-1/reference-fig04b.pdf) | [Occupancy and bandwidth](../scripts/plot/evaluation/fpga/scenario-1/plot.py)<br>[10(a)](../figures/evaluation/fpga/scenario-1/reference-fig10a.pdf) · [10(b)](../figures/evaluation/fpga/scenario-1/reference-fig10b.pdf) | [Port utilization and queue occupancy](../scripts/plot/appendix/fpga-supplement/scenario-1/plot.py)<br>[31(a)](../figures/appendix/fpga-supplement/scenario-1/reference-fig31a.pdf) · [32(a)](../figures/appendix/fpga-supplement/scenario-1/reference-fig32a.pdf) · [32(b)](../figures/appendix/fpga-supplement/scenario-1/reference-fig32b.pdf) |
| `scenario-2` | [Traffic placement and drops](../scripts/plot/motivation/scenario-2/plot.py)<br>[5(a)](../figures/motivation/scenario-2/reference-fig05a.pdf) · [5(b)](../figures/motivation/scenario-2/reference-fig05b.pdf) · [5(c)](../figures/motivation/scenario-2/reference-fig05c.pdf) · [5(d)](../figures/motivation/scenario-2/reference-fig05d.pdf) | [Per-queue occupancy and writes](../scripts/plot/evaluation/fpga/scenario-2/plot.py)<br>[11(a)](../figures/evaluation/fpga/scenario-2/reference-fig11a.pdf) · [11(b)](../figures/evaluation/fpga/scenario-2/reference-fig11b.pdf) | [Port utilization and flow occupancy](../scripts/plot/appendix/fpga-supplement/scenario-2/plot.py)<br>[31(b)](../figures/appendix/fpga-supplement/scenario-2/reference-fig31b.pdf) · [33(a)](../figures/appendix/fpga-supplement/scenario-2/reference-fig33a.pdf) · [33(b)](../figures/appendix/fpga-supplement/scenario-2/reference-fig33b.pdf) |
| `scenario-3` | [Bandwidth allocation](../scripts/plot/motivation/scenario-3/plot.py)<br>[6(a)](../figures/motivation/scenario-3/reference-fig06a.pdf) · [6(b)](../figures/motivation/scenario-3/reference-fig06b.pdf) · [6(c)](../figures/motivation/scenario-3/reference-fig06c.pdf) · [6(d)](../figures/motivation/scenario-3/reference-fig06d.pdf) | [Occupancy and per-flow writes](../scripts/plot/evaluation/fpga/scenario-3/plot.py)<br>[12(a)](../figures/evaluation/fpga/scenario-3/reference-fig12a.pdf) · [12(b)](../figures/evaluation/fpga/scenario-3/reference-fig12b.pdf) | [Port utilization and queue occupancy](../scripts/plot/appendix/fpga-supplement/scenario-3/plot.py)<br>[31(c)](../figures/appendix/fpga-supplement/scenario-3/reference-fig31c.pdf) · [34(a)](../figures/appendix/fpga-supplement/scenario-3/reference-fig34a.pdf) · [34(b)](../figures/appendix/fpga-supplement/scenario-3/reference-fig34b.pdf) |
| `scenario-4` | [Passive vs. active DRAM](../scripts/plot/motivation/scenario-4/plot.py)<br>[7(a)](../figures/motivation/scenario-4/reference-fig07a.pdf) · [7(b)](../figures/motivation/scenario-4/reference-fig07b.pdf) | [Occupancy and bandwidth](../scripts/plot/evaluation/fpga/scenario-4/plot.py)<br>[13(a)](../figures/evaluation/fpga/scenario-4/reference-fig13a.pdf) · [13(b)](../figures/evaluation/fpga/scenario-4/reference-fig13b.pdf) | [Port utilization](../scripts/plot/appendix/fpga-supplement/scenario-4/plot.py)<br>[31(d)](../figures/appendix/fpga-supplement/scenario-4/reference-fig31d.pdf) |

## ns-3 workloads

| `--case` | Main evaluation | Ablation | Themis sweep |
| --- | --- | --- | --- |
| `mawi-trace` | [Packet loss](../scripts/plot/evaluation/ns3/mawi-trace/plot.py)<br>[14(a)](../figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf) | [Component effects](../scripts/plot/evaluation/ablation/plot.py)<br>[17(a)](../figures/evaluation/ablation/reference-fig17a.pdf) | [Hit rate and loss](../scripts/plot/appendix/themis-sweep/plot.py)<br>[26(b)](../figures/appendix/themis-sweep/mawi-trace/reference-fig26b.pdf) · [28(a)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28a.pdf) · [28(b)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28b.pdf) · [28(c)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28c.pdf) · [28(d)](../figures/appendix/themis-sweep/mawi-trace/reference-fig28d.pdf) · [30(b)](../figures/appendix/themis-sweep/mawi-trace/reference-fig30b.pdf) |
| `sndlib` | [Packet loss](../scripts/plot/evaluation/ns3/sndlib/plot.py)<br>[14(b)](../figures/evaluation/ns3/sndlib/reference-fig14b.pdf) | [Component effects](../scripts/plot/evaluation/ablation/plot.py)<br>[17(b)](../figures/evaluation/ablation/reference-fig17b.pdf) | [Hit rate and loss](../scripts/plot/appendix/themis-sweep/plot.py)<br>[26(a)](../figures/appendix/themis-sweep/sndlib/reference-fig26a.pdf) · [27(a)](../figures/appendix/themis-sweep/sndlib/reference-fig27a.pdf) · [27(b)](../figures/appendix/themis-sweep/sndlib/reference-fig27b.pdf) · [27(c)](../figures/appendix/themis-sweep/sndlib/reference-fig27c.pdf) · [27(d)](../figures/appendix/themis-sweep/sndlib/reference-fig27d.pdf) · [30(a)](../figures/appendix/themis-sweep/sndlib/reference-fig30a.pdf) |
| `leaf-spine-ai` | [AllToAllv completion time and loss](../scripts/plot/evaluation/ns3/leaf-spine-ai/plot.py)<br>[15(a)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig15a.pdf) · [15(b)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig15b.pdf) · [16(a)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig16a.pdf) · [16(b)](../figures/evaluation/ns3/leaf-spine-ai/reference-fig16b.pdf) | — | [Maximum completion time](../scripts/plot/appendix/themis-sweep/plot.py)<br>[29(a)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29a.pdf) · [29(b)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29b.pdf) · [29(c)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29c.pdf) · [29(d)](../figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29d.pdf) |

## FPGA and ns-3 comparison

| `--case` | Scenario 2 with BBM | Scenario 2 with DT |
| --- | --- | --- |
| `crosscheck` | [Occupancy and bandwidth](../scripts/plot/appendix/crosscheck/plot.py)<br>[24(a)](../figures/appendix/crosscheck/reference-fig24a.pdf) · [24(b)](../figures/appendix/crosscheck/reference-fig24b.pdf) · [24(c)](../figures/appendix/crosscheck/reference-fig24c.pdf) · [24(d)](../figures/appendix/crosscheck/reference-fig24d.pdf) | [Occupancy and bandwidth](../scripts/plot/appendix/crosscheck/plot.py)<br>[25(a)](../figures/appendix/crosscheck/reference-fig25a.pdf) · [25(b)](../figures/appendix/crosscheck/reference-fig25b.pdf) · [25(c)](../figures/appendix/crosscheck/reference-fig25c.pdf) · [25(d)](../figures/appendix/crosscheck/reference-fig25d.pdf) |

## Experiment groups

| `--case` | Experiments | Paper figures |
| --- | --- | --- |
| `main` | Main paper | 3–7, 10–17 |
| `fpga` | All four FPGA scenarios | 3–7, 10–13, 31–34 |
| `ns3-main` | ns-3 evaluation and ablation | 14–17 |
| `themis-sweep` | Themis sweep across all workloads | 26–30 |
| `all` | Main paper and appendix | 3–7, 10–17, 24–34 |

## Reference data

[`paper/data/`](data/) follows the [output layout of `run.py`](../README.md#4-plot-and-verify-the-results).
Both modes read the same 82 plot tables relative to `paper/data/` for
`--quick-start` or `results/` for `--reproduce`. Each section and scenario
reads its own files. A missing table stops the selected plots, even if a
different section contains the same measurements.

- MAWI and SNDlib each have one `bm-summary.csv` per section. The ablation
  tables are copies of the main tables. The Themis sweep includes
  `worst_port_sram_hit_rate` computed from the original per-port counters.
  For Figures 26 and 30, the paper counts SRAM and DRAM dequeues separately
  and uses `SRAM / (SRAM + DRAM)`. The current simulator includes DRAM
  dequeues in the Themis SRAM counter and uses `1 - DRAM / SRAM`.
- FPGA buffer occupancy and drop counters use separate CSVs per method.
  Scenario 1 also retains the two baselines' read throughput and drop counts.
  The archived `voq_state.csv` files record the initial state and transitions.
- Figure 31 reads one `port-utilization.tsv` per scenario in both modes.
  A local run computes this table from decoded port and queue traces during
  post-processing. The archive retains only the utilization percentages,
  which cannot recover the per-cycle traces. Figure 31(a) uses the same
  DT captures as Figures 3 and 4,
  so its port utilization differs slightly from the reference PDF.
- Figures 24 and 25 read [their own FPGA tables](data/appendix/crosscheck/fpga/).
  The archived tables come from Scenario 2. A new run captures BBM and DT
  independently for this comparison.
