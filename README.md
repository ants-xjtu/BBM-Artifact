# BBM Artifact

This repository contains the scripts and data for evaluating BBM and other switch buffer management policies. You can redraw the paper's simulation figures from archived results, run new ns-3 experiments, or compare simulations with FPGA measurements.

The [figure index](paper/FIGURES.md) links each paper panel to its reference PDF and plotting script. The [data guide](paper/README.md) describes the CSV files, metrics, and known differences from the paper.

## Reproduce the ns-3 figures

The archived summaries in [paper/data/](paper/data/) are enough to redraw **24 panels across nine figures** (Figures 14–17 and 26–30). You can skip the ns-3 submodule for this step.

Use Python 3.12 with LaTeX and `dvipng`. On Ubuntu, install the system dependencies with the following command.

```bash
sudo apt install python3-venv texlive-latex-extra texlive-fonts-recommended cm-super dvipng
```

Run these commands from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python plot.py ns3 --data-dir paper/data --output-dir figures/paper
```

Look for 24 PDFs in `figures/paper/`. For example, compare `figures/paper/fig14a.pdf` with the [original Figure 14(a)](paper/figures/fig14a.pdf). The archive also includes the simulation results for Figures 24 and 25. Those comparisons and all FPGA figures require hardware measurements that you supply separately.

## Plot selected scenarios

[plot.py](plot.py) reads from `results/` and writes to `figures/` by default. Pass one or more scenario names or a group. To use the archive, specify `--data-dir paper/data`. The plotter reads only the selected data directory and reports missing inputs.

| Group or scenario | Inputs | PDF panels |
| --- | --- | ---: |
| `ns3` (default) | `sndlib`, `mawi-trace`, `leaf-spine-ai` | 24 |
| `fpga` | `pathological`, `differentiation`, `granularity`, `reactive` | 32 |
| `crosscheck` | Matching ns-3 summaries and FPGA measurements for BBM and DT | 8 |
| `all` | All simulation summaries and FPGA measurements | 64 |

```bash
python plot.py --list
python plot.py sndlib leaf-spine-ai --data-dir paper/data --output-dir figures/subset
```

Once you have the corresponding inputs in `results/`, you can plot local results with any of these commands.

```bash
python plot.py mawi-trace --output-dir figures/mawi
python plot.py fpga
python plot.py crosscheck
python plot.py all
```

Each PDF uses the paper's figure number and panel letter. Choose an output directory outside the input, source, and reference directories. Git ignores generated PDFs under `figures/` and tracks only the directory structure under `results/`.

## Run new simulations

[run.py](run.py) runs each scenario in two steps. First, the native ns-3 shell script runs the simulations and saves raw records under `ns3/results/`. Then the corresponding tool in `ns3/examples/hybrid-buffer/tools/` writes its standard summaries to the directory passed with `--output-dir`. For `crosscheck`, the runner passes `--no-plot` to skip the tool's built-in figures. The [scenario plotters](scripts/ns3/) compute worst-port hit rates and normalized completion times when you run `plot.py`.

| Scenario | Summary tool | Output directory |
| --- | --- | --- |
| `sndlib` | `process_backbone_summary_data.py` | `results/ns3/sndlib/` |
| `mawi-trace` | `process_backbone_summary_data.py` | `results/ns3/mawi-trace/` |
| `leaf-spine-ai` | `summarize_leaf_spine_ai_workload.py` | `results/ns3/leaf-spine-ai/` |
| `crosscheck` | `plot_motivation_summary.py` | `results/crosscheck/ns3/` |

The full suite needs tens of gigabytes of disk space. The backbone tools also write time series and other tables under `by-load/`. The [archive](paper/README.md#data-layout) keeps only the CSVs needed to redraw the figures, at the same relative paths. Rerunning a scenario can reuse or overwrite existing raw records.

### Set up the simulator

Keep the Python environment active. You need SSH read access to the ns-3 and Ramulator repositories, Bash, CMake, Make, and a C++20 compiler. The first configuration may download additional Ramulator dependencies. Each scenario's runner builds its own targets.

```bash
git submodule update --init --recursive -- ns3
(cd ns3 && ./ns3 configure --enable-examples -d optimized --disable-werror)
python run.py --dry-run all
```

The dry run prints the simulation and processing commands without executing them. To try a scenario that needs no external traffic files, run the BBM and DT simulations for Figures 24 and 25.

```bash
python run.py crosscheck -j 2
```

This runs `star-sim-motivation-02` and summarizes buffer occupancy and memory throughput in 5 µs bins under `results/crosscheck/ns3/`. To plot the comparison, put the corresponding [FPGA captures](paper/README.md#fpga-captures) in `results/crosscheck/fpga/bbm/` and `results/crosscheck/fpga/dt/`, then run `python plot.py crosscheck`.

### Prepare the three ns-3 workloads

The repository excludes external traffic files and raw simulation records. The paths below are relative to `ns3/examples/hybrid-buffer/`.

- **`sndlib`** uses 720 consecutive hourly matrices in `sndlib/directed-brain-1hour-over-375day/`, starting with `demandMatrix_1min_20120901-0000_brain.xml`. Use regular files or mount the directory there. The runner checks the resolved XML paths.
- **`mawi-trace`** reads eight sets of precomputed traces from `star-sim-backbone-tests/traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us/`. Name the load directories `20%`, `30%`, and so on through `90%`. The runner skips packet capture conversion.
- **`leaf-spine-ai`** generates AllToAllv traffic on the `8x16x8-400g` topology with 64 hosts per group, a skew of 0.8, and message sizes of 32, 64, 128, and 256 MB.

Run all three workloads and plot their summaries from `results/ns3/<scenario>/`.

```bash
python run.py ns3 -j 4
python plot.py ns3
```

You can also pass individual scenario names or use `python run.py all` to include the simulation part of `crosscheck`. The `-j` option sets the number of concurrent jobs for simulations and processing steps that support parallelism. It defaults to four.

### Rebuild summaries from existing runs

If you already have raw records in `ns3/results/`, use `--process-only` to run just the summary tools. Do this once if your old backbone results contain only a top-level `bm-summary.csv`. The plotter now needs the per-load VOQ summaries too. After updating the artifact, run `git submodule update --init --recursive -- ns3` to use the matching tool versions.

```bash
python run.py --process-only ns3 -j 4
python plot.py ns3
```
