# BBM Artifact

Use this artifact to compare BBM with other switch buffer management policies. The [archived summaries](paper/data/) let you redraw **all 64 experimental panels across 24 figures**. You can also [rerun ns-3](#set-up-ns-3) or [analyze FPGA measurements](#plot-fpga-measurements).

## Getting Started Instructions

### Reproduce the paper figures

Run all commands from the repository root. Redrawing the archived figures requires no submodules, external traffic files, or FPGA hardware.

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
python plot.py --case all --quick-start
```

Expect 64 PDFs in `figures/`. The command draws 24 ns-3 panels, 32 FPGA panels, and eight panels comparing FPGA and ns-3 measurements.

Compare `figures/fig14a.pdf` with [Figure 14(a)](paper/figures/fig14a.pdf). At 90% MAWI load, the [archived results](paper/data/ns3/mawi-trace/across-load/bm-summary.csv) show **0.97% packet loss for BBM** and **15.44% for DT-Hybrid**. The plot multiplies `drop_rate` by 100.

## Detailed Instructions

### Repository layout

```text
run.py            Run ns-3 cases and summarize raw records
plot.py           Render selected cases as paper panels
ns3/              Simulator submodule with Ramulator and analysis tools
ns3/results/      Raw records from local simulations
fpga/             BBM FPGA implementation submodule
scripts/          Plotting code for ns-3, FPGA, and comparison panels
paper/data/       Archived ns-3 and FPGA plotting inputs
paper/figures/    Original paper PDFs
paper/panels.tsv  Scenario, plotting script, and filename for each panel
results/          Local summaries and user-supplied FPGA captures
figures/          Generated PDFs
```

### Choose an experiment

| CLI case | Paper figures | Inputs for a new run or comparison | PDFs |
| --- | --- | --- | ---: |
| `leaf-spine-ai` | 15, 16, 29 | Locally generated AllToAllv traffic | 8 |
| `mawi-trace` | 14a, 17a, 26b, 28, 30b | Eight sets of precomputed traces | 8 |
| `sndlib` | 14b, 17b, 26a, 27, 30a | 720 hourly traffic matrices | 8 |
| `motivation-1` | 3, 4, 10, 31a, 32 | FPGA captures for `bbm`, `dt`, `dt-2d2s` | 9 |
| `motivation-2` | 5, 11, 31b, 33 | FPGA captures for `bbm`, `dt`, `small_dram`, `large_dram` | 9 |
| `motivation-3` | 6, 12, 31c, 34 | FPGA captures for `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` | 9 |
| `motivation-4` | 7, 13, 31d | FPGA captures for `bbm`, `dt`, `dt-2d` | 5 |
| `crosscheck` | 24, 25 | Scenario 2 FPGA and ns-3 measurements for `bbm` and `dt` | 8 |
| `all` | All listed panels | All available cases | 64 |

Pass `--case` once with a single name or `all`. Use `python run.py --list` to list the three ns-3 cases and `python plot.py --list` to see the [FPGA cases](#plot-fpga-measurements) as well.

The [figure index](paper/FIGURES.md) links to each original PDF and plotting script. Figure 2 is a hardware reference only.

[plot.py](plot.py) reads existing summaries and captures without running simulations. The mode selects the input directory. Both modes write PDFs directly to `figures/` using the paper's figure numbers. Each run replaces only the panels it generates.

| Mode | Data root |
| --- | --- |
| `--quick-start` | `paper/data/` (archived data) |
| `--reproduce` (default) | `results/` (local results) |

### Set up ns-3

Keep the Python environment active. You need Git, SSH read access to the ns-3 and Ramulator repositories, Bash, CMake, Make, and a C++20 compiler. Configuration may download additional dependencies. The native runners build their targets on demand.

```bash
git submodule update --init --recursive -- ns3
git submodule status --recursive
(cd ns3 && ./ns3 configure --enable-examples -d optimized --disable-werror)
python run.py --case all --dry-run
```

Check that `ns3` and `ns3/third-party/ramulator` appear at their recorded revisions. The dry run prints one pair of simulation and processing commands for each of the three ns-3 cases without executing them or checking traffic inputs.

**Before rerunning experiments**, save any records you want to keep. The native scripts can reuse or overwrite them. One local run of the suite used about 54 GiB for raw records and 21 GiB for processed results. Allow extra space for inputs, builds, and temporary files.

### Run the ns-3 workloads

To generate new data and plot it, run the AI workload. It generates AllToAllv traffic for groups of 64 hosts on the `8x16x8-400g` topology with skew 0.8 and message sizes of 32, 64, 128, and 256 MB.

```bash
python run.py --case leaf-spine-ai -j 4
python plot.py --case leaf-spine-ai --reproduce
```

Expect 84 records (21 policies × 4 message sizes) in `results/ns3/leaf-spine-ai/ai-workload-summary.csv` and eight PDFs. For [Figure 15(b)](paper/figures/fig15b.pdf), divide each policy's `max_jct_ns` by BBM's value at the same size. At 256 MB the archived DT-Hybrid ratio is about 1.154.

### Rerun the backbone experiments

Supply the external traffic inputs under `ns3/examples/hybrid-buffer/`. The repository excludes these files and raw simulation records.

- **SNDlib** needs 720 consecutive hourly matrices in `sndlib/directed-brain-1hour-over-375day/`, starting with `demandMatrix_1min_20120901-0000_brain.xml`. Use regular files or mount the directory there because the runner checks resolved XML paths.
- **MAWI** reads precomputed traces from `star-sim-backbone-tests/traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us/`. Supply directories named `20%` through `90%` in steps of 10 percentage points. The runner skips packet capture conversion.

```bash
python run.py --case sndlib -j 4
python plot.py --case sndlib --reproduce
python run.py --case mawi-trace -j 4
python plot.py --case mawi-trace --reproduce
```

Each workload produces 216 records (27 policies × 8 loads) in `results/ns3/<scenario>/across-load/bm-summary.csv`. Keep the matching `by-load/<load_label>/voq-hit-rate-summary.csv` files. The plotter uses them to compute worst-port hit rates for Figures 26 and 30.

Use `python run.py --case all` for all three workloads and `python plot.py --case all --reproduce` to plot them. The plotter keeps the Figure 14 y-axis shared between MAWI and SNDlib when `all` is selected. The `-j` option in [run.py](run.py) controls parallel jobs and defaults to four.

### Rebuild summaries from existing runs

With the matching submodules and complete raw records in `ns3/results/`, you can skip compilation and traffic preparation. Use this step to regenerate missing per-load tables for older backbone runs.

```bash
python run.py --case all --process-only -j 4
python plot.py --case all --reproduce
```

Replace `all` with one ns-3 case to reprocess just that workload. The summaries in `paper/data/` cannot substitute for raw records.

### Get the FPGA implementation

With SSH read access to [BBM-fpga](https://github.com/ants-xjtu/BBM-fpga), check out the recorded revision in `fpga/` with the following command.

```bash
git submodule update --init --recursive -- fpga
```

### Plot FPGA measurements

Plotting existing measurements does not require the FPGA submodule. To redraw one scenario or the FPGA and ns-3 comparison from the archived summaries, run either command.

```bash
python plot.py --case motivation-1 --quick-start
python plot.py --case crosscheck --quick-start
```

For your own measurements, keep each method in a separate directory and select its case.

- `python plot.py --case motivation-1 --reproduce` reads `results/fpga/motivation-1/<method>/`.
- `python plot.py --case motivation-2 --reproduce` reads `results/fpga/motivation-2/<method>/`.
- `python plot.py --case motivation-3 --reproduce` reads `results/fpga/motivation-3/<method>/`.
- `python plot.py --case motivation-4 --reproduce` reads `results/fpga/motivation-4/<method>/`.

The plotter checks these directories first. It also accepts the [legacy scenario names](paper/README.md#fpga-captures) and the ZIP's original names, such as `results/fpga/motivation_1/` or `results/fpga-results/motivation_1/`.

For `crosscheck`, put the ns-3 tables under `results/crosscheck/ns3/`. The plotter reuses the `bbm` and `dt` captures from `fpga/motivation-2/` unless you supply dedicated captures under `results/crosscheck/fpga/`.

An explicit case requires its inputs. With `--case all`, missing FPGA scenarios and comparisons are reported and skipped. Incomplete captures can still cause an error. See the [capture file list](paper/README.md#fpga-captures) and [reproducibility notes](paper/README.md#reproducibility-notes).
