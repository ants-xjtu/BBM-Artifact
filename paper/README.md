# Experiments and paper figures

After [setup](../README.md#quick-start), run `python plot.py --case scenario-1 --quick-start`
from the repository root. Replace `scenario-1` with any case or [group](#experiment-groups) below.

Click a **figure number** for its reference PDF or a **measurement name** for its
plotting script. Generated PDFs sit beside each reference with `quick-start-`
(archived data) or `reproduce-` (local results) in place of `reference-`.

## FPGA scenarios

| `--case` | Motivation | BBM evaluation | Appendix |
| --- | --- | --- | --- |
| `scenario-1` | [DT vs. two queues with DRAM access](../scripts/motivation/scenario-1/plot.py)<br>[3(a)](../figures/motivation/scenario-1/reference-fig03a.pdf) · [3(b)](../figures/motivation/scenario-1/reference-fig03b.pdf) · [4(a)](../figures/motivation/scenario-1/reference-fig04a.pdf) · [4(b)](../figures/motivation/scenario-1/reference-fig04b.pdf) | [Occupancy and bandwidth](../scripts/evaluation/fpga/scenario-1/plot.py)<br>[10(a)](../figures/evaluation/fpga/scenario-1/reference-fig10a.pdf) · [10(b)](../figures/evaluation/fpga/scenario-1/reference-fig10b.pdf) | [Port utilization and queue occupancy](../scripts/appendix/fpga-supplement/scenario-1/plot.py)<br>[31(a)](../figures/appendix/fpga-supplement/scenario-1/reference-fig31a.pdf) · [32(a)](../figures/appendix/fpga-supplement/scenario-1/reference-fig32a.pdf) · [32(b)](../figures/appendix/fpga-supplement/scenario-1/reference-fig32b.pdf) |
| `scenario-2` | [Traffic placement and drops](../scripts/motivation/scenario-2/plot.py)<br>[5(a)](../figures/motivation/scenario-2/reference-fig05a.pdf) · [5(b)](../figures/motivation/scenario-2/reference-fig05b.pdf) · [5(c)](../figures/motivation/scenario-2/reference-fig05c.pdf) · [5(d)](../figures/motivation/scenario-2/reference-fig05d.pdf) | [Per-queue occupancy and writes](../scripts/evaluation/fpga/scenario-2/plot.py)<br>[11(a)](../figures/evaluation/fpga/scenario-2/reference-fig11a.pdf) · [11(b)](../figures/evaluation/fpga/scenario-2/reference-fig11b.pdf) | [Port utilization and flow occupancy](../scripts/appendix/fpga-supplement/scenario-2/plot.py)<br>[31(b)](../figures/appendix/fpga-supplement/scenario-2/reference-fig31b.pdf) · [33(a)](../figures/appendix/fpga-supplement/scenario-2/reference-fig33a.pdf) · [33(b)](../figures/appendix/fpga-supplement/scenario-2/reference-fig33b.pdf) |
| `scenario-3` | [Bandwidth allocation](../scripts/motivation/scenario-3/plot.py)<br>[6(a)](../figures/motivation/scenario-3/reference-fig06a.pdf) · [6(b)](../figures/motivation/scenario-3/reference-fig06b.pdf) · [6(c)](../figures/motivation/scenario-3/reference-fig06c.pdf) · [6(d)](../figures/motivation/scenario-3/reference-fig06d.pdf) | [Occupancy and per-flow writes](../scripts/evaluation/fpga/scenario-3/plot.py)<br>[12(a)](../figures/evaluation/fpga/scenario-3/reference-fig12a.pdf) · [12(b)](../figures/evaluation/fpga/scenario-3/reference-fig12b.pdf) | [Port utilization and queue occupancy](../scripts/appendix/fpga-supplement/scenario-3/plot.py)<br>[31(c)](../figures/appendix/fpga-supplement/scenario-3/reference-fig31c.pdf) · [34(a)](../figures/appendix/fpga-supplement/scenario-3/reference-fig34a.pdf) · [34(b)](../figures/appendix/fpga-supplement/scenario-3/reference-fig34b.pdf) |
| `scenario-4` | [Passive vs. active DRAM](../scripts/motivation/scenario-4/plot.py)<br>[7(a)](../figures/motivation/scenario-4/reference-fig07a.pdf) · [7(b)](../figures/motivation/scenario-4/reference-fig07b.pdf) | [Occupancy and bandwidth](../scripts/evaluation/fpga/scenario-4/plot.py)<br>[13(a)](../figures/evaluation/fpga/scenario-4/reference-fig13a.pdf) · [13(b)](../figures/evaluation/fpga/scenario-4/reference-fig13b.pdf) | [Port utilization](../scripts/appendix/fpga-supplement/scenario-4/plot.py)<br>[31(d)](../figures/appendix/fpga-supplement/scenario-4/reference-fig31d.pdf) |

Figure 31(a) uses [updated Scenario 1 captures](DATA.md#motivation-panels).
The DT port utilization values differ slightly from the reference PDF.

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

| `--case` | Coverage | PDFs |
| --- | --- | ---: |
| `main` | Main paper, Figures 3–7 and 10–17 | 30 |
| `fpga` | Four hardware scenarios, Figures 3–7, 10–13 and 31–34 | 32 |
| `ns3-main` | Main simulations and ablation, Figures 14–17 | 8 |
| `themis-sweep` | Themis hit rates and parameter sweep, Figures 26–30 | 16 |
| `all` | All groups plus the FPGA and ns-3 comparison (Figures 24–25) | 64 |

## Rerun experiments

Use the same `--case` and `--workload` options with `run.py` and `plot.py`.
Preview any run with `--dry-run`. Keep the [Python environment](../README.md#quick-start)
active. Submodule checkout requires SSH read access. Back up existing results
before rerunning experiments.

### ns-3 simulations

Install Git, Bash, CMake, Make and a C++20 compiler. Configure ns-3 once,
then run the [AI example](../README.md#rerun-experiments-optional) for a
workload that generates its own traffic. Use `-j N` with `run.py` to limit
parallel jobs (default 24).

```bash
git submodule update --init --recursive -- ns3
(cd ns3 && ./ns3 configure --enable-examples -d optimized --disable-werror)
```

Backbone workloads need external inputs under `ns3/examples/hybrid-buffer/`.

- **MAWI** needs precomputed traces for `20%` through `90%` in steps of 10 percentage points under `star-sim-backbone-tests/traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us/`.
- **SNDlib** needs 720 consecutive hourly matrices in `sndlib/directed-brain-1hour-over-375day/`, starting with `demandMatrix_1min_20120901-0000_brain.xml`.

With both inputs available, run the main workloads together to keep the shared
y-axis in Figure 14. Run the sweep separately for the appendix.

```bash
python run.py --case ns3-main
python plot.py --case ns3-main --reproduce
python run.py --case themis-sweep
python plot.py --case themis-sweep --reproduce
```

See the [backbone reproduction results](NS3-REPRODUCTION.md) for the loss rates
and known differences in the appendix.

### FPGA measurements

**A live run can reprogram the board.** Connect one XCU50 device on one target
at `localhost:3121`. Put Vivado and `tclsh` on `PATH`. For each
[method](../scripts/fpga/variants.json), place the supplied `hb_switch.bit` and
`hb_switch.ltx` from the same build in `bitstreams/scenario-N/<method>/prebuild/`.
Git excludes these files.

```bash
git submodule update --init --recursive -- fpga
python run.py --case scenario-1 --dry-run
python run.py --case scenario-1
python plot.py --case scenario-1 --reproduce
```

If your bundle includes [the runtime files](../scripts/fpga/runtime.sha256)
in `bitstreams/runtime/`, you can skip the FPGA submodule for prebuilt images.
To build from source, initialize the submodule and use GNU Make and Vivado
with XCU50 support. The builder writes to `rebuild/` and skips complete pairs.

```bash
python build_bitstreams.py --case scenario-1
python run.py --case scenario-1 --fpga-images rebuild
```

### Compare both platforms

After both setups, run the comparison for BBM and DT. The ns-3 side generates
its own traffic. The FPGA side collects its own captures independently of
`--case scenario-2`. Plotting requires both sides.

```bash
python run.py --case crosscheck --platform ns3
python run.py --case crosscheck --platform fpga
python plot.py --case crosscheck --reproduce
```

The pinned simulator uses a 19-cycle HBM read-to-write delay for this
comparison. The archive used 30 cycles, so Figures 24 and 25 can differ on reruns.

### Saved results

`run.py` reuses matching runs. Use `--force` to rerun them or `--process-only`
to rebuild summaries from saved raw records without simulation or board access.

```bash
python run.py --case scenario-1 --process-only
python plot.py --case scenario-1 --reproduce
```

Local plots read ns-3 summaries from `results/` and decoded captures from
`fpga/results/`. See the [data guide](DATA.md) for file formats, manual imports
and [reproducibility notes](DATA.md#reproducibility-notes).
