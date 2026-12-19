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
run.py             Run ns-3 workloads and FPGA scenarios or reprocess saved results
plot.py            Render selected scenarios as paper panels
ns3/               Simulator submodule with Ramulator and analysis tools
ns3/results/       Raw records from local simulations
fpga/              BBM FPGA implementation submodule
fpga/results/      Local FPGA captures and decoded CSVs by scenario and method
bitstreams/        Reviewer and locally rebuilt FPGA images and probes
scripts/           Plotting and summary code grouped by paper section
scripts/common/    Shared plotting helpers, data readers and FPGA converter
scripts/execution/ Experiment planning and ns-3 execution
scripts/fpga/      FPGA runner and pinned source revisions
paper/data/        Archived inputs grouped by paper section
paper/panels.tsv   Scenario, plotting script, and filename for each panel
results/           Local ns-3 summaries, comparisons and user-supplied captures
figures/           Reference and generated PDFs by section and experiment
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
Local ns-3 runs write the main tables under `evaluation/ns3/` and the
Section 6.3 ablation tables under `evaluation/ablation/`. The Themis sweep
writes its own summaries under `appendix/themis-sweep/`. Both groups share
raw simulations in `ns3/results/`.

### Choose an experiment

Use the same `--case` selection with `run.py` to generate data and `plot.py`
to draw the corresponding panels. Pass `--case` once. Both commands support
`--list`. For `ns3-main` and `themis-sweep`, add `--workload mawi-trace`,
`--workload sndlib` or `--workload leaf-spine-ai` to select one workload.
Using a workload name directly as the case selects both groups for it.

| `--case` value | Paper figures | Inputs for a new run or comparison | PDFs |
| --- | --- | --- | ---: |
| `main` | 3–7, 10–17 | Main ns-3 experiments and all four FPGA scenarios | 30 |
| `ns3-main` | 14–17 | Three ns-3 workloads including the backbone ablation | 8 |
| `themis-sweep` | 26–30 | Original Themis and 12 variants on three workloads | 16 |
| `fpga` | 3–7, 10–13, 31–34 | All four FPGA scenarios including supplementary panels | 32 |
| `leaf-spine-ai` | 15, 16, 29 | Locally generated AllToAllv traffic | 8 |
| `mawi-trace` | 14a, 17a, 26b, 28, 30b | Eight sets of precomputed traces | 8 |
| `sndlib` | 14b, 17b, 26a, 27, 30a | 720 hourly traffic matrices | 8 |
| `scenario-1` | 3, 4, 10, 31a, 32 | FPGA captures for `bbm`, `dt`, `dt-2d2s` | 9 |
| `scenario-2` | 5, 11, 31b, 33 | FPGA captures for `bbm`, `dt`, `small_dram`, `large_dram` | 9 |
| `scenario-3` | 6, 12, 31c, 34 | FPGA captures for `bbm`, `dt`, `dt-1d2s`, `dt-2d1s`, `route-admin` | 9 |
| `scenario-4` | 7, 13, 31d | FPGA captures for `bbm`, `dt`, `dt-2d` | 5 |
| `crosscheck` | 24, 25 | Scenario 2 FPGA and ns-3 measurements for `bbm` and `dt` | 8 |
| `all` | All listed panels | Both platforms including the comparison | 64 |

**A live run that includes FPGA measurements can reprogram the board.**
Preview the complete plan with `python run.py --case all --dry-run`.
Only one live `run.py` command can hold the checkout lock at a time.

`run.py` runs ns-3 and FPGA tasks serially, including during reprocessing.
Each task finishes its data processing before the next task starts. A
failure stops the plan. The dry run lists tasks in execution order.

| Step in `--case all` | Experiments |
| --- | --- |
| 1 | Main ns-3 workloads, starting with MAWI, followed by SNDlib and AI |
| 2 | FPGA scenarios 1–4, one method at a time |
| 3 | Themis sweep in the same ns-3 workload order |
| 4 | ns-3 motivation experiment, then reuse the Scenario 2 BBM and DT captures for crosscheck |

Use `-j N` or `--jobs N` to set the ns-3 concurrency limit (default 24).
`run.py` passes this limit to the native simulation, matrix preparation
and summary scripts. Each script schedules its own work. For example,
`python run.py --case ns3-main -j 8` runs the three workloads in sequence
with up to eight simulations at a time within each workload.

The [ns-3 commands](scripts/execution/ns3.py) use the pinned scripts' default
load and message-size grids. A partial retry specifies the missing points.
The runner sets the policy list and the two backbone output paths. SNDlib
also pins the first hourly XML file to September 1, 2012 at 00:00 and keeps
the generated matrices in a cache keyed by their inputs.

Starting `all` from an empty results tree needs **374
ns-3 simulations and 15 FPGA scenario/method combinations**. The main
experiments use 132 simulations. The sweep needs 260 results and shares
20 of them with the main experiments. The crosscheck adds two simulations
and reuses the Scenario 2 BBM and DT captures.

The runner checks each ns-3 policy and load or message size separately.
For FPGA it checks the required signals for each scenario and method.
Keep the completion records
(`.bbm-complete.json` for ns-3 and `.capture.json` for FPGA) with the raw
files. A normal run repeats experiments that lack matching records.
Use `--process-only` to reprocess older raw data without these records.
Use `--force` to rerun each selected experiment once even when results are
reusable. These two options are mutually exclusive.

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
python run.py --case ns3-main --workload leaf-spine-ai --dry-run
```

Check that `ns3` and `ns3/third-party/ramulator` appear at their recorded revisions. The dry run previews the main AI simulations and summary without launching jobs.

**Before rerunning experiments**, save any records you want to keep. The native scripts can reuse or overwrite them. An earlier run with a larger policy set used about 54 GiB for raw records and 21 GiB for processed results. Allow extra space for inputs, builds, and temporary files.

### Run the ns-3 workloads

To generate new data and plot it, run the AI workload. It generates AllToAllv traffic for groups of 64 hosts on the `8x16x8-400g` topology with skew 0.8 and message sizes of 32, 64, 128, and 256 MB.

```bash
python run.py --case ns3-main --workload leaf-spine-ai
python plot.py --case ns3-main --workload leaf-spine-ai --reproduce
```

Expect 20 records (5 policies × 4 message sizes) in
`results/evaluation/ns3/leaf-spine-ai/ai-workload-summary.csv` and four PDFs
for Figures 15 and 16. For [Figure 15(b)](figures/evaluation/ns3/leaf-spine-ai/reference-fig15b.pdf),
divide each policy's `max_jct_ns` by BBM's value at the same size. At 256 MB
the archived DT-Hybrid ratio is about 1.154.

For Figure 29, run the sweep independently. Its 52 records (13 policies ×
4 message sizes) go to `results/appendix/themis-sweep/leaf-spine-ai/ai-workload-summary.csv`.
Use `--case leaf-spine-ai` to select all eight AI panels together.

```bash
python run.py --case themis-sweep --workload leaf-spine-ai
python plot.py --case themis-sweep --workload leaf-spine-ai --reproduce
```

### Rerun the backbone experiments

Supply the external traffic inputs under `ns3/examples/hybrid-buffer/`. The repository excludes these files and raw simulation records.

- **SNDlib** needs 720 consecutive hourly matrices in `sndlib/directed-brain-1hour-over-375day/`, starting with `demandMatrix_1min_20120901-0000_brain.xml`. Use regular files or mount the directory there because the runner checks resolved XML paths.
- **MAWI** reads precomputed traces from `star-sim-backbone-tests/traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us/`. Supply directories named `20%` through `90%` in steps of 10 percentage points. The runner skips packet capture conversion.

```bash
python run.py --case ns3-main --workload sndlib
python plot.py --case ns3-main --workload sndlib --reproduce
python run.py --case ns3-main --workload mawi-trace
python plot.py --case ns3-main --workload mawi-trace --reproduce
```

Each backbone workload produces 56 records (7 policies × 8 loads) in the main
summary at `results/evaluation/ns3/<workload>/across-load/bm-summary.csv`.
From this summary, `run.py` extracts 32 records (4 policies × 8 loads) into
`results/evaluation/ablation/<workload>/bm-summary.csv` without
running extra simulations. The [ablation plotter](scripts/evaluation/ablation/plot.py)
writes [Figure 17(a)](figures/evaluation/ablation/reference-fig17a.pdf) for MAWI
and [Figure 17(b)](figures/evaluation/ablation/reference-fig17b.pdf) for SNDlib
directly to `figures/evaluation/ablation/`. If an older run has no separate
ablation table, the plotter reads the full workload summary.

For each backbone workload, `themis-sweep` writes 104 records (13 policies ×
8 loads) to `results/appendix/themis-sweep/<workload>/across-load/bm-summary.csv`.
Keep the matching `by-load/<load_label>/voq-hit-rate-summary.csv` files under
the sweep directory. The [Themis plotter](scripts/appendix/themis-sweep/plot.py)
uses them to compute worst-port hit rates for Figures 26 and 30.

To run all three workloads without FPGA hardware, select the two groups
separately. Plotting both backbone workloads together keeps the Figure 14
y-axis shared between MAWI and SNDlib.

```bash
python run.py --case ns3-main
python plot.py --case ns3-main --reproduce
python run.py --case themis-sweep
python plot.py --case themis-sweep --reproduce
```

### Compare ns-3 and FPGA measurements

`python run.py --case crosscheck` selects both platforms for Figures 24 and 25.
To run the two sides separately, select `--platform` on `run.py`. The FPGA
step can reprogram the board and needs the [FPGA setup](#run-fpga-experiments).

```bash
python run.py --case crosscheck --platform ns3
python run.py --case crosscheck --platform fpga
python plot.py --case crosscheck --reproduce
```

The ns-3 step runs `star-sim-motivation-02` for `bbm` and `dt` with its own
topology. It needs no MAWI traces or SNDlib matrices.
The [comparison summarizer](scripts/appendix/crosscheck/summarize.py) reads
`ns3/results/star-sim-motivation/star-sim-motivation-02/{bbm,dt}/` and writes
`buffer-occupancy.csv` and `memory-throughput.csv` under
`results/appendix/crosscheck/ns3/`. The FPGA step reuses or captures only the
two corresponding methods from Scenario 2. Both sides are needed for plotting.

The pinned simulator derives the HBM read-to-write delay (`nRTW`) as 19
cycles for this topology. The archived runs used an explicit 30-cycle delay.
A fresh simulation can therefore produce different occupancy and throughput
values. Use `python plot.py --case crosscheck --quick-start` to inspect the
archived measurements. The runner retains the simulator's current timing.

### Reprocess existing runs

Use `--process-only` with any case or group to skip simulations and board
access. Processing `all` requires saved runs for both platforms.

```bash
python run.py --case sndlib --process-only
python run.py --case scenario-1 --process-only
python run.py --case crosscheck --platform ns3 --process-only
python run.py --case all --process-only
```

For ns-3, the matching submodules and raw records in `ns3/results/` let the
runner regenerate the workload summaries, per-load tables, backbone ablation
tables, Themis summaries and crosscheck tables for the selection.
Archived summaries in `paper/data/` cannot substitute for raw records.

For FPGA, the runner reads `fpga/results/scenario-N/<method>/run/*.csv` and
invokes `fpga/post-process.sh`. If the FPGA checkout is unavailable, the runner
verifies the saved decoder against [the recorded checksums](scripts/fpga/runtime.sha256)
before using it. Reprocessing needs no bitstreams or Vivado. It also works
with captures made from images that an older runner built locally. A live
run collects those measurements again using the selected images.
Treat raw and decoded CSVs as read-only because successive runs can share
them through hard links.

For an older run, `--process-only` can also read
`results/fpga-runs/scenario-N/current/<method>/results/run/` when the new
scenario is absent. It writes the new results under `fpga/results/` and leaves
the original data in place. Missing inputs stop processing.

### Build FPGA bitstreams

Each of the 15 [scenario and method combinations](scripts/fpga/variants.json)
has two directories for matching `hb_switch.bit` and `hb_switch.ltx` files.

```text
bitstreams/scenario-N/<method>/
  prebuild/    Files distributed to reviewers
  rebuild/     Files generated locally by build_bitstreams.py
```

Keep both files from the same build together. Git ignores the image and
probe files in both directories. When preparing a reviewer bundle, place
the selected pairs in `prebuild/` and omit `rebuild/`.

Reviewers with the supplied images can [run FPGA experiments](#run-fpga-experiments)
directly. To rebuild all 15 designs, put Git, GNU Make and Vivado with
XCU50 support on `PATH`. No board is required.

```bash
git submodule update --init --recursive -- fpga
python build_bitstreams.py --dry-run
python build_bitstreams.py
```

The script runs `make all` once per [pinned revision](scripts/fpga/variants.json)
in a temporary local clone. It saves the pair in
`bitstreams/scenario-N/<method>/rebuild/` and removes the clone after
each build. Allow space under `bitstreams/` for one Vivado project in
addition to the finished pairs. The script shares the checkout lock with
`run.py` and leaves the FPGA submodule on its current branch.

If a build fails, fix the error and rerun the same command. The script
skips complete pairs in `rebuild/` and rebuilds missing or incomplete pairs.
To rebuild a design after a revision changes, move its existing pair out
of `rebuild/` first. The script leaves `prebuild/` untouched.

```bash
python build_bitstreams.py --case scenario-2
python build_bitstreams.py --case scenario-3 --method route-admin
```

### Run FPGA experiments

Each scenario selects all methods in its [table row](#choose-an-experiment).
Use `--method` with a single scenario to request one method. Preview either
selection without hardware, submodules or bitstreams.

```bash
python run.py --case scenario-1 --dry-run
python run.py --case scenario-2 --method bbm --dry-run
```

The preview lists the [signals required by each figure](scripts/fpga/measurements.py).
Each method calls `fpga/run.sh` once with all missing signals. Each distinct
ILA index takes one board capture. The following counts assume an empty cache
and the current FPGA runtime.

| Selection | Scenario 1 | Scenario 2 | Scenario 3 | Scenario 4 | Total captures |
| --- | ---: | ---: | ---: | ---: | ---: |
| `main` | 15 | 12 | 18 | 13 | 58 |
| `fpga` or the four individual scenarios | 41 | 30 | 46 | 25 | 142 |
| `crosscheck --platform fpga` | 0 | 6 | 0 | 0 | 6 |
| `all` | 41 | 33 | 46 | 25 | 145 |

`main` collects the counters for Figures 3–7 and 10–13. Running `fpga`
afterward adds 84 captures for Figures 31–34. The comparison needs SRAM
and DRAM occupancy plus one packed throughput signal per method for BBM
and DT. After `fpga`, just three of these six signals remain to collect.
`all` collects them during Scenario 2.

With matching images and runtime, the runner combines verified raw probes
with new measurements and regenerates missing decoded tables offline.
`--force` recaptures the requested signals. `--process-only` requires
all raw signals for the selection to be present. The previous runtime
bundle always captures its fixed set of 49 or 50 probes per method.

**A live run reprograms the FPGA.** Keep the Python environment active, put
`vivado` and `tclsh` on `PATH`, and connect exactly one hardware target with one XCU50
device to the hardware server at `localhost:3121`. Use Bash and initialize the
[FPGA submodule](https://github.com/ants-xjtu/BBM-fpga) with SSH read access.

```bash
git submodule update --init --recursive -- fpga
```

**New captures use the reviewer files by default.** Place each supplied
pair in `bitstreams/scenario-N/<method>/prebuild/`. To use
[locally built files](#build-fpga-bitstreams), pass `--fpga-images rebuild`.
The runner checks all required pairs in the selected directories before
programming the board. It never builds images or falls back to the other
directory. Switching sources requires fresh captures.

```bash
python run.py --case scenario-1 --fpga-images rebuild --dry-run
python run.py --case scenario-1 --fpga-images rebuild
```

You can skip the submodule checkout if your bundle includes the
[runtime files](scripts/fpga/runtime.sha256) under `bitstreams/runtime/`.
The runner verifies the whole bundle against the
current checksums or the [previous release](scripts/fpga/runtime-legacy.sha256)
before executing it.

```bash
python run.py --case scenario-1
python plot.py --case scenario-1 --reproduce
```

To run and plot all four FPGA scenarios, including the supplementary panels,
use the FPGA group.

```bash
python run.py --case fpga
python plot.py --case fpga --reproduce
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
`fpga/results/.runs/scenario-N/run-*/`. The runner updates this link only
when all methods pass validation. The link `.runs/scenario-N/.available`
also tracks partial runs for reuse. Select the full scenario to collect
any missing methods before plotting it. A run includes a `.decoder/`
backup for offline use. Back up the entire `fpga/results/` tree before
removing the submodule checkout.
The crosscheck also links the selected measurements under
`results/appendix/crosscheck/fpga/`.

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

For `crosscheck`, [run the comparison](#compare-ns-3-and-fpga-measurements)
or put the ns-3 tables under `results/appendix/crosscheck/ns3/`.
Dedicated FPGA captures under
`results/appendix/crosscheck/fpga/{bbm,dt}/` take precedence. Without them, the
plotter looks for the same inputs in the Scenario 2 BBM and DT directories.
If the comparison counters are missing, use
`python run.py --case crosscheck --platform fpga` to collect them.

With `--case all`, `plot.py` reports and skips missing FPGA scenarios and
comparisons. Other selections require their inputs. Incomplete captures
can still cause an error. See the [capture file list](paper/README.md#fpga-captures)
and [reproducibility notes](paper/README.md#reproducibility-notes).
