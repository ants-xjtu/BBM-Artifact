# BBM Artifact

Use this artifact to compare BBM with other switch buffer management policies. The archived data lets you redraw **24 panels across nine figures**. You can also [rerun ns-3](#set-up-ns-3) or [analyze FPGA measurements](#plot-fpga-measurements).

## Getting Started Instructions

### Reproduce the ns-3 figures

Run all commands from the repository root. Redrawing Figures 14–17 and 26–30 requires no submodules, external traffic files, or FPGA hardware.

Use Python 3.12, LaTeX, and `dvipng`. On Ubuntu 24.04, install the system packages if needed.

```bash
sudo apt install python3-venv texlive-latex-extra texlive-fonts-recommended cm-super dvipng
```

Install the [Python dependencies](requirements.txt) and check that `pip check` reports no broken requirements and both TeX tools are on your path.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
command -v latex && command -v dvipng
```

**Quick start**

```bash
python plot.py --list
python plot.py ns3 --quick-start
```

Expect `Wrote 24 PDFs` and one file per panel in `figures/paper/`. Plotting took about 35 seconds on an Ubuntu 24.04 host after installation.

Compare `figures/paper/fig14a.pdf` with [Figure 14(a)](paper/figures/fig14a.pdf). At 80% MAWI load, the [archived results](paper/data/ns3/mawi-trace/across-load/bm-summary.csv) show **0.46% packet loss for BBM** and **16.17% for DT-Hybrid**. The plot multiplies `drop_rate` by 100.

## Detailed Instructions

### Repository layout

```text
run.py            Run ns-3 scenarios and summarize raw records
plot.py           Render selected scenarios as paper panels
ns3/              Simulator submodule with Ramulator and analysis tools
ns3/results/      Raw records from local simulations
scripts/          Plotting code for ns-3, FPGA, and comparison panels
paper/data/       Archived simulation summaries
paper/figures/    Original paper PDFs
paper/panels.tsv  Scenario, plotting script, and filename for each panel
results/          Local summaries and user-supplied FPGA captures
figures/          Generated PDFs
```

### Choose an experiment

| Scenario | Paper figures | Inputs for a new run or comparison | PDFs |
| --- | --- | --- | ---: |
| `leaf-spine-ai` | 15, 16, 29 | Locally generated AllToAllv traffic | 8 |
| `mawi-trace` | 14a, 17a, 26b, 28, 30b | Eight sets of precomputed traces | 8 |
| `sndlib` | 14b, 17b, 26a, 27, 30a | 720 hourly traffic matrices | 8 |
| `crosscheck` | 24, 25 | Built-in BBM and DT simulations plus FPGA captures for plotting | 8 |
| `pathological` | 3, 4, 10, 31a, 32 | FPGA captures for `bbm`, `dt`, `dt-2d2s` | 9 |
| `differentiation` | 5, 11, 31b, 33 | FPGA captures for `bbm`, `dt`, `small_dram`, `large_dram` | 9 |
| `granularity` | 6, 12, 31c, 34 | FPGA captures for `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` | 9 |
| `reactive` | 7, 13, 31d | FPGA captures for `bbm`, `dt`, `dt-2d` | 5 |

The [figure index](paper/FIGURES.md) links to each original PDF and plotting script. Figure 2 is a hardware reference only.

[plot.py](plot.py) reads existing summaries and captures without running simulations. It plots the `ns3` group when you omit the scenario. Choose at most one input option per command.

| Input option | Data root | Default PDF directory |
| --- | --- | --- |
| `--quick-start` | `paper/data/` (archived data) | `figures/paper/` |
| `--reproduce` (default) | `results/` (local results) | `figures/` |
| `--data-dir PATH` | `PATH` | `figures/` |

Use `--output-dir PATH` to override the PDF directory. All selected scenarios share the same data root.

### Set up ns-3

Keep the Python environment active. You need Git, SSH read access to the ns-3 and Ramulator repositories, Bash, CMake, Make, and a C++20 compiler. Configuration may download additional dependencies. The native runners build their targets on demand.

```bash
git submodule update --init --recursive -- ns3
git submodule status --recursive
(cd ns3 && ./ns3 configure --enable-examples -d optimized --disable-werror)
python run.py --dry-run all
```

Check that `ns3` and `ns3/third-party/ramulator` appear at their recorded revisions. The dry run prints four pairs of simulation and processing commands without executing them or checking traffic inputs.

**Before rerunning experiments**, save any records you want to keep. The native scripts can reuse or overwrite them. One local run of the suite used about 54 GiB for raw records and 21 GiB for processed results. Allow extra space for inputs, builds, and temporary files.

### Run without external traffic

For a small simulator check, run BBM and DT on the built-in `star-sim-motivation-02` workload.

```bash
python run.py crosscheck -j 2
```

Compare `buffer-occupancy.csv` and `memory-throughput.csv` in `results/crosscheck/ns3/` with the [archived tables](paper/data/crosscheck/ns3/). Each should have 60 data rows with bin start times from 0 to 295 µs in 5 µs steps. This check needs no FPGA captures.

To generate new data and plot it, run the AI workload. It generates AllToAllv traffic for groups of 64 hosts on the `8x16x8-400g` topology with skew 0.8 and message sizes of 32, 64, 128, and 256 MB.

```bash
python run.py leaf-spine-ai -j 4
python plot.py leaf-spine-ai --reproduce --output-dir figures/rerun
```

Expect 84 records (21 policies × 4 message sizes) in `results/ns3/leaf-spine-ai/ai-workload-summary.csv` and eight PDFs. For [Figure 15(b)](paper/figures/fig15b.pdf), divide each policy's `max_jct_ns` by BBM's value at the same size. At 256 MB the archived DT-Hybrid ratio is about 1.154.

### Rerun the backbone experiments

Supply the external traffic inputs under `ns3/examples/hybrid-buffer/`. The repository excludes these files and raw simulation records.

- **SNDlib** needs 720 consecutive hourly matrices in `sndlib/directed-brain-1hour-over-375day/`, starting with `demandMatrix_1min_20120901-0000_brain.xml`. Use regular files or mount the directory there because the runner checks resolved XML paths.
- **MAWI** reads precomputed traces from `star-sim-backbone-tests/traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us/`. Supply directories named `20%` through `90%` in steps of 10 percentage points. The runner skips packet capture conversion.

```bash
python run.py sndlib mawi-trace -j 4
python plot.py sndlib mawi-trace --reproduce --output-dir figures/rerun
```

Each workload produces 216 records (27 policies × 8 loads) in `results/ns3/<scenario>/across-load/bm-summary.csv`. Keep the matching `by-load/<load_label>/voq-hit-rate-summary.csv` files. The plotter uses them to compute worst-port hit rates for Figures 26 and 30.

Use `python run.py ns3` for all three workloads and `python plot.py ns3 --reproduce` to plot them. `python run.py all` adds the simulation stage of `crosscheck`. The `-j` option in [run.py](run.py) controls parallel jobs and defaults to four.

### Rebuild summaries from existing runs

With the matching submodules and complete raw records in `ns3/results/`, you can skip compilation and traffic preparation. Use this step to regenerate missing per-load tables for older backbone runs.

```bash
python run.py --process-only ns3 -j 4
python plot.py ns3 --reproduce --output-dir figures/reprocessed
```

Replace `ns3` with a single scenario to reprocess just that workload. The summaries in `paper/data/` cannot substitute for raw records.

### Plot FPGA measurements

The repository includes analysis scripts. Supply your own FPGA captures for the following commands.

- For `python plot.py fpga`, place each method's captures in `results/fpga/<scenario>/<method>/` using the directory names in the [experiment table](#choose-an-experiment). This produces 32 panels.
- For `python plot.py crosscheck`, put `sram_usage.csv`, `dram_usage.csv`, `dram_read_throughput.csv`, and `dram_write_throughput.csv` in both `results/crosscheck/fpga/bbm/` and `results/crosscheck/fpga/dt/`. Each capture must cover the 300 µs comparison window. Keep the simulation tables in `results/crosscheck/ns3/`.

With all inputs in `results/`, `python plot.py all` generates 64 panels. See the [capture file list](paper/README.md#fpga-captures) and [known differences from the paper](paper/README.md#reproducibility-notes) for details on Themis hit rates, time bins, and migration times.
