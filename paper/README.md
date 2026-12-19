# Experiments and paper figures

Find your figure below. Click the number to open the reference PDF or the
measurement name to open the plotting script. Use the first column as the
`--case` argument to `run.py` and `plot.py`.

To redraw Scenario 1 from the archive, run `python plot.py --case scenario-1 --quick-start`
after [setup](../README.md#setup).
For new measurements, follow the [full reproduction guide](../README.md#rerun-the-experiments).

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

A workload name selects both the main results and the sweep. To redraw only
Figures 14(b) and 17(b), use the first command below. The second draws the
six SNDlib appendix panels.

```bash
python plot.py --case ns3-main --workload sndlib --quick-start
python plot.py --case themis-sweep --workload sndlib --quick-start
```

## FPGA and ns-3 comparison

| `--case` | Scenario 2 with BBM | Scenario 2 with DT |
| --- | --- | --- |
| `crosscheck` | [Occupancy and bandwidth](../scripts/appendix/crosscheck/plot.py)<br>[24(a)](../figures/appendix/crosscheck/reference-fig24a.pdf) · [24(b)](../figures/appendix/crosscheck/reference-fig24b.pdf) · [24(c)](../figures/appendix/crosscheck/reference-fig24c.pdf) · [24(d)](../figures/appendix/crosscheck/reference-fig24d.pdf) | [Occupancy and bandwidth](../scripts/appendix/crosscheck/plot.py)<br>[25(a)](../figures/appendix/crosscheck/reference-fig25a.pdf) · [25(b)](../figures/appendix/crosscheck/reference-fig25b.pdf) · [25(c)](../figures/appendix/crosscheck/reference-fig25c.pdf) · [25(d)](../figures/appendix/crosscheck/reference-fig25d.pdf) |

Use `--case crosscheck` for these plots. The `scenario-2` case covers only FPGA
measurements. Panels (a) and (b) show SRAM and DRAM occupancy. Panels (c) and (d)
show DRAM read and write bandwidth.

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

For archived data, skip the run command and replace `--reproduce` with `--quick-start`.
For example, `python plot.py --case main --quick-start` redraws the main paper.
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

A fresh full run covers 374 ns-3 simulations, 142 FPGA captures for the four
scenarios and six independent captures for the comparison.

- Use `--dry-run` to preview the selected experiments.
- Use `-j 8` to limit ns-3 to eight parallel jobs (default 24). FPGA methods run one at a time.
- Use `--serial-platforms` to run experiment groups sequentially.
- Repeat the command to resume. The runner reuses completed results unless you add `--force`.

## Reproduction notes

Generated PDFs appear next to each reference. For Figure 14(b), the
[SNDlib directory](../figures/evaluation/ns3/sndlib/) contains the following
files after both plotting modes have run.

```text
reference-fig14b.pdf    Paper original
quick-start-fig14b.pdf  Archived data
reproduce-fig14b.pdf    Local results
```

- **Figure 14.** Plot both workloads together with `--case ns3-main` or `--case all` to match the shared y-axis in the paper.
- **Figures 24 and 25.** The pinned simulator uses a 19-cycle HBM read-to-write delay for this comparison. The archive used 30 cycles, so occupancy and bandwidth can differ.
- **Figures 26–28 and 30.** See the [ns-3 reproduction results](NS3-REPRODUCTION.md) for differences in hit-rate definitions and Themis timing.
- **Figure 31(a).** The [updated Scenario 1 captures](DATA.md#motivation-panels) give slightly different DT port utilization values.

### Compare both platforms

To run the comparison one platform at a time, use the commands below.
The simulation generates its own traffic. The FPGA run loads the BBM and DT
designs in turn. Plotting requires both sets of measurements.

```bash
python run.py --case crosscheck --platform ns3
python run.py --case crosscheck --platform fpga
python plot.py --case crosscheck --reproduce
```

### Saved results

To reprocess a complete set of raw records in `ns3/results/` and `fpga/results/`
without running simulations or accessing the board, use the following commands.
See the [data guide](DATA.md) for file formats and manual imports.

```bash
python run.py --case all --process-only &&
python plot.py --case all --reproduce
```
