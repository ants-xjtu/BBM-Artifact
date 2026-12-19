# BBM Artifact

Use this artifact to compare BBM with other switch buffer management policies. The [archived summaries](paper/data/) let you redraw **all 64 experimental panels across 24 figures**. You can also [rerun ns-3](#set-up-ns-3), [run FPGA experiments](#run-fpga-experiments), or [analyze existing captures](#plot-fpga-measurements).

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

Expect 64 PDFs with the `quick-start-` prefix in the [experiment directories](paper/README.md#figure-layout) under `figures/`. The command draws 24 ns-3 panels, 32 FPGA panels, and eight panels comparing FPGA and ns-3 measurements.

In `figures/evaluation/ns3/mawi-trace/`, compare `quick-start-fig14a.pdf` with the [Figure 14(a) reference](figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf). At 90% MAWI load, the [archived results](paper/data/evaluation/ns3/mawi-trace/across-load/bm-summary.csv) show **0.97% packet loss for BBM** and **15.44% for DT-Hybrid**. The plot multiplies `drop_rate` by 100.

## Detailed Instructions

### Repository layout

```text
run.py            Run ns-3 workloads and FPGA scenarios or reprocess saved results
plot.py           Render selected scenarios as paper panels
ns3/              Simulator submodule with Ramulator and analysis tools
ns3/results/      Raw records from local simulations
fpga/             BBM FPGA implementation submodule
fpga/results/     Local FPGA captures and decoded CSVs by scenario and method
bitstreams/       Prebuilt FPGA files by scenario and method
scripts/          Plotting and summary code grouped by paper section
scripts/common/   Shared plotting helpers, data readers and FPGA converter
scripts/fpga/     FPGA runner and pinned source revisions
paper/data/       Archived inputs grouped by paper section
paper/panels.tsv  Scenario, plotting script, and filename for each panel
results/          Local ns-3 summaries, comparisons and user-supplied captures
figures/          Reference and generated PDFs by section and experiment
```

Each experiment directory under `figures/` keeps the paper PDFs (`reference-`)
alongside plots from archived data (`quick-start-`) and local results
(`reproduce-`). Git tracks only the reference PDFs.

The directories under `figures/`, `paper/data/`, and `results/` share the following
structure. Each `scenario-N` stands for one of `scenario-1` through
`scenario-4`.

```text
motivation/scenario-N/
evaluation/
  fpga/scenario-N/
  ns3/{sndlib,mawi-trace,leaf-spine-ai}/
  ablation/
appendix/
  crosscheck/
  themis-sweep/{sndlib,mawi-trace,leaf-spine-ai}/
  fpga-supplement/scenario-N/
```

`paper/data/` and `results/` use the same data layout. Archived FPGA inputs are
split by their role so each paper section has an independent source directory.
The full ns-3 summaries live under `evaluation/ns3/`. The runner saves the
ablation tables for Section 6.3 under `evaluation/ablation/<workload>/` and
the Themis tables for Figures 26–30 under `appendix/themis-sweep/<workload>/`.

Selecting an FPGA scenario with `--case scenario-2`, for example, draws its
motivation, evaluation and supplementary panels. Each ns-3 workload selection
draws both its evaluation and Themis panels. The [Themis plotter](scripts/appendix/themis-sweep/plot.py)
reads one subdirectory per workload under `results/appendix/themis-sweep/`.

### Choose an experiment

| `--case` value | Paper figures | Inputs for a new run or comparison | PDFs |
| --- | --- | --- | ---: |
| `leaf-spine-ai` | 15, 16, 29 | Locally generated AllToAllv traffic | 8 |
| `mawi-trace` | 14a, 17a, 26b, 28, 30b | Eight sets of precomputed traces | 8 |
| `sndlib` | 14b, 17b, 26a, 27, 30a | 720 hourly traffic matrices | 8 |
| `scenario-1` | 3, 4, 10, 31a, 32 | FPGA captures for `bbm`, `dt`, `dt-2d2s` | 9 |
| `scenario-2` | 5, 11, 31b, 33 | FPGA captures for `bbm`, `dt`, `small_dram`, `large_dram` | 9 |
| `scenario-3` | 6, 12, 31c, 34 | FPGA captures for `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` | 9 |
| `scenario-4` | 7, 13, 31d | FPGA captures for `bbm`, `dt`, `dt-2d` | 5 |
| `crosscheck` | 24, 25 | Scenario 2 FPGA and ns-3 measurements for `bbm` and `dt` | 8 |
| `all` | All listed panels | All available cases | 64 |

Pass `--case` once with a single name or `all`. Use `python run.py --list` for the
three ns-3 workloads and four FPGA scenarios. `python plot.py --list` also
includes `crosscheck`.

**`python run.py --case all` now reprograms the FPGA.** A live run executes the
three ns-3 workloads followed by all 15 FPGA experiments. The FPGA stage uses
prebuilt images by default. Use `--bitstream build` to rebuild those images.
The `-j` option controls only ns-3 jobs (default four) and is unavailable for
an individual FPGA scenario. Preview both stages with
`python run.py --case all --dry-run`.

The [figure index](paper/FIGURES.md) links to the reference PDF and plotting script for each experimental panel.

[plot.py](plot.py) reads existing summaries and captures without running simulations. Each run replaces only the panels it generates in the selected mode. The reference PDFs and outputs from the other mode stay untouched.

| Mode | Input data | Output files |
| --- | --- | --- |
| `--quick-start` | `paper/data/` | `figures/<experiment>/quick-start-fig*.pdf` |
| `--reproduce` (default) | `fpga/results/` and `results/` | `figures/<experiment>/reproduce-fig*.pdf` |

### Set up ns-3

Keep the Python environment active. You need Git, SSH read access to the ns-3 and Ramulator repositories, Bash, CMake, Make, and a C++20 compiler. Configuration may download additional dependencies. The native runners build their targets on demand.

```bash
git submodule update --init --recursive -- ns3
git submodule status --recursive
(cd ns3 && ./ns3 configure --enable-examples -d optimized --disable-werror)
python run.py --case leaf-spine-ai --dry-run
```

Check that `ns3` and `ns3/third-party/ramulator` appear at their recorded revisions. The dry run prints the commands to simulate the AI workload, summarize its records and extract the Themis rows. It skips execution and traffic input checks.

**Before rerunning experiments**, save any records you want to keep. The native scripts can reuse or overwrite them. One local run of the suite used about 54 GiB for raw records and 21 GiB for processed results. Allow extra space for inputs, builds, and temporary files.

### Run the ns-3 workloads

To generate new data and plot it, run the AI workload. It generates AllToAllv traffic for groups of 64 hosts on the `8x16x8-400g` topology with skew 0.8 and message sizes of 32, 64, 128, and 256 MB.

```bash
python run.py --case leaf-spine-ai -j 4
python plot.py --case leaf-spine-ai --reproduce
```

Expect 84 records (21 policies × 4 message sizes) in the native summary at
`results/evaluation/ns3/leaf-spine-ai/ai-workload-summary.csv`. The runner copies the 68 Themis records to
`results/appendix/themis-sweep/leaf-spine-ai/ai-workload-summary.csv`, and
`plot.py` reads both directories to draw eight PDFs. For [Figure 15(b)](figures/evaluation/ns3/leaf-spine-ai/reference-fig15b.pdf),
divide each policy's `max_jct_ns` by BBM's value at the same size. At 256 MB
the archived DT-Hybrid ratio is about 1.154.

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

Each backbone workload produces 216 records (27 policies × 8 loads) in the native
summary at `results/evaluation/ns3/<workload>/across-load/bm-summary.csv`.
From this summary, `run.py` extracts 32 records (4 policies × 8 loads) into
`results/evaluation/ablation/<workload>/across-load/bm-summary.csv` without
running extra simulations. The [ablation plotter](scripts/evaluation/ablation/plot.py)
writes [Figure 17(a)](figures/evaluation/ablation/reference-fig17a.pdf) for MAWI
and [Figure 17(b)](figures/evaluation/ablation/reference-fig17b.pdf) for SNDlib
directly to `figures/evaluation/ablation/`. If an older run has no separate
ablation table, the plotter reads the full workload summary.

Keep the matching `by-load/<load_label>/voq-hit-rate-summary.csv` files. The
[appendix script](scripts/appendix/themis-sweep/summarize.py) extracts Themis rows
from both types of table into `results/appendix/themis-sweep/<workload>/`. The plotter
uses those copies to compute worst-port hit rates for Figures 26 and 30.

To run only the three ns-3 workloads, select each by name.

```bash
for workload in sndlib mawi-trace leaf-spine-ai
do
    python run.py --case "$workload" -j 4 || break
done
```

Use `python plot.py --case all --reproduce` to plot all available results and
keep the Figure 14 y-axis shared between MAWI and SNDlib.

### Reprocess existing runs

Use `--process-only` with a workload, a scenario or `all`. It skips simulations,
builds and board access. It takes precedence over `--bitstream`, even when set
to `build`. Processing `all` requires saved runs for both platforms.

```bash
python run.py --case sndlib --process-only -j 4
python run.py --case scenario-1 --process-only
python run.py --case all --process-only -j 4
```

For ns-3, the matching submodules and raw records in `ns3/results/` let the
runner regenerate the workload summaries, per-load tables, backbone ablation
tables and Themis copies.
Archived summaries in `paper/data/` cannot substitute for raw records.

For FPGA, the runner reads `fpga/results/scenario-N/<method>/run/*.csv` and
invokes `fpga/post-process.sh`. If the FPGA checkout is unavailable, the runner
verifies the saved decoder against [the recorded checksums](scripts/fpga/runtime.sha256)
before using it. Reprocessing needs no bitstreams or Vivado. Treat raw CSVs as
read-only because successive runs can share them through hard links.

For an older run, `--process-only` can also read
`results/fpga-runs/scenario-N/current/<method>/results/run/` when the new
scenario is absent. It writes the new results under `fpga/results/` and leaves
the original data in place. Missing inputs stop processing.

### Run FPGA experiments

Each scenario runs every method in its [table row](#choose-an-experiment)
sequentially. Preview one scenario without hardware, submodules or bitstreams
with `python run.py --case scenario-1 --dry-run`.

**A live run reprograms the FPGA.** Keep the Python environment active, put
`vivado` on `PATH`, and connect exactly one hardware target with one XCU50
device to the hardware server at `localhost:3121`. Use Bash and initialize the
[FPGA submodule](https://github.com/ants-xjtu/BBM-fpga) with SSH read access.

```bash
git submodule update --init --recursive -- fpga
```

**Prebuilt images (default).** Supply a matching `hb_switch.bit` and
`hb_switch.ltx` from the same build in each `bitstreams/scenario-N/<method>/`
directory for the selected scenario. The repository includes empty directories.
Missing pairs stop the run before the first board operation. You can skip the
submodule checkout if your bundle includes the [runtime files](scripts/fpga/runtime.sha256)
under `bitstreams/runtime/`. The runner checks the bundled scripts against these
SHA-256 digests before executing them.

```bash
python run.py --case scenario-1
python plot.py --case scenario-1 --reproduce
```

**Build from source.** With Git, Make, Vivado and the FPGA submodule available,
use `--bitstream build` to rebuild and run every method. The runner builds each
[pinned revision](scripts/fpga/variants.json) in a temporary clone under
`fpga/results/` and uses its `.bit` and `.ltx` files directly. Allow enough
space there for one Vivado build. The runner removes the clone and outputs after
each capture, including when a build or capture fails. The prebuilt files in
`bitstreams/`, the submodule checkout and saved measurements stay intact.

```bash
python run.py --case scenario-1 --bitstream build
```

To run only the four FPGA scenarios with prebuilt images, select each by name.

```bash
for scenario in scenario-1 scenario-2 scenario-3 scenario-4
do
    python run.py --case "$scenario" || break
done
```

The runner calls [fpga/run.sh](fpga/run.sh) and
[fpga/post-process.sh](fpga/post-process.sh) directly. Each method has a
temporary working directory under `fpga/results/` with its own Tcl settings
and paths to the selected images and native helpers. This isolates the raw
CSVs from other methods and preserves standalone captures in `fpga/results/run/`.

For example, after running scenario 1, BBM data is available here.

```text
fpga/results/scenario-1/bbm/
  run/          Raw ILA probe CSVs
  ila_raw.csv   Merged probes
  port.csv      Decoded port counters
  voq_len.csv   Decoded queue lengths
```

Each scenario name links to a complete run under
`fpga/results/.runs/scenario-N/run-*/`. The runner switches that link only
after all methods pass validation. A run includes one `.decoder/` backup for
offline use. Back up the entire `fpga/results/` tree before removing the
submodule checkout. Running FPGA experiments writes no data to top-level
`results/`.

### Plot FPGA measurements

Plotting existing measurements does not require the FPGA submodule. To redraw one scenario or the FPGA and ns-3 comparison from the archived summaries, run either command.

```bash
python plot.py --case scenario-1 --quick-start
python plot.py --case crosscheck --quick-start
```

For local plots, `plot.py` first looks for decoded tables in
`fpga/results/scenario-N/`. If none are present, it accepts manual exports
and earlier layouts. To import measurements, place or link each complete export at
`results/motivation/scenario-N/<method>/`, including `bbm`. For example, link
the three scenario 1 experiment directories and run the plotter.

```bash
ln -s /path/to/res/experiment-dt results/motivation/scenario-1/dt
ln -s /path/to/res/experiment-2d2s results/motivation/scenario-1/dt-2d2s
ln -s /path/to/res/experiment-bbm results/motivation/scenario-1/bbm
python plot.py --case scenario-1 --reproduce
```

The plotter reads the [decoded FPGA CSVs](paper/README.md#fpga-captures)
directly. You can skip the archive converter. Leave the corresponding
evaluation and supplement directories empty when using combined captures.
Each section selects one directory and reads all its inputs there.

If you already keep separate data by section, the following paths still work.

- Non-BBM captures for Figures 3–7 go under
  `results/motivation/scenario-N/<method>/`.
- BBM captures for Figures 10–13 go under
  `results/evaluation/fpga/scenario-N/bbm/`.
- Supplement inputs for Figures 31–34 go under
  `results/appendix/fpga-supplement/scenario-N/`.

For the supplement, provide `port-utilization.tsv` for a scenario, or the raw
`port.csv` and `voq_len.csv` files for each method. Scenarios 1–3 also need the BBM
queue traces in the supplement directory.

If a section's `scenario-N/` directory has no measurements, the plotter checks
the previous `case-N/` directory in that section. It also accepts combined
captures under `results/motivation/scenario-N/` and the
[older capture paths](paper/README.md#fpga-captures).

For `crosscheck`, put the ns-3 tables under `results/appendix/crosscheck/ns3/`.
Dedicated FPGA captures under
`results/appendix/crosscheck/fpga/{bbm,dt}/` take precedence. Without them, the
plotter uses the scenario 2 BBM and DT experiments following the same directory
selection rules.

An explicit case requires its inputs. With `--case all`, `plot.py` reports and skips missing FPGA scenarios and comparisons. Incomplete captures can still cause an error. See the [capture file list](paper/README.md#fpga-captures) and [reproducibility notes](paper/README.md#reproducibility-notes).
