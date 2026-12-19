# BBM Artifact Evaluation

This artifact compares BBM with other switch buffer management policies.
It covers **24 experimental figures (64 PDFs)** in the main paper and appendix.

| Goal | Start here | What you need |
| --- | --- | --- |
| Redraw all figures using the paper's data | [Getting started](#getting-started-instructions) | Python and LaTeX |
| Rerun all experiments and plot new results | [Full setup](#detailed-instructions) · [Run and plot](#4-run-all-experiments-and-plot-all-figures) | ns-3, MAWI and SNDlib inputs, Vivado and an Alveo U50 |
| Run a simulation without external inputs | [AI workload](#run-individual-experiments) | ns-3 |

Use the [experiment and figure index](paper/README.md) to look up a figure by number.

## Getting Started Instructions

Use Bash on Ubuntu 24.04 with Git and Python 3.12. If you already have the repository,
start in its root directory and skip the clone.

```bash
git clone https://github.com/ants-xjtu/BBM-Artifact.git
cd BBM-Artifact
```

### Install the plotting tools

```bash
sudo apt install python3-venv texlive-latex-extra texlive-fonts-recommended cm-super dvipng
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Redraw all figures

This reads [paper/data/](paper/data/) without running simulations or accessing hardware.
No submodules or external datasets are required.

```bash
python plot.py --case all --quick-start
find figures -type f -name 'quick-start-fig*.pdf' -size +0c | wc -l
```

The count should be **64**. Open `figures/evaluation/ns3/mawi-trace/quick-start-fig14a.pdf`
beside [the original Figure 14(a)](figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf).
At 90% load, packet loss is **0.97% for BBM** and **15.44% for DT-Hybrid**.

## Detailed Instructions

First [install the plotting tools](#install-the-plotting-tools) and keep the virtual
environment active. Follow steps 1–4 to run every experiment, including the appendix.
You can preview the plan before installing the submodules or connecting the board.

```bash
python run.py --case all --dry-run
```

On a fresh checkout, expect **374 ns-3 simulations**, **142 FPGA captures** for
the four hardware scenarios and **6 more** for the FPGA/ns-3 comparison.

### 1. Build ns-3

The [submodules](.gitmodules) require SSH read access. Run the build as a regular
user with network access so CMake can download dependencies.

```bash
sudo apt install openssh-client build-essential cmake
git submodule update --init --recursive -- ns3
(
  cd ns3 &&
  ./ns3 configure --enable-examples -d optimized --disable-werror &&
  ./ns3 build star-sim-backbone-trace star-sim-backbone-matrix \
    hybrid-buffer-test-leaf-spine-ai-workload star-sim-motivation-02
)
```

### 2. Copy the backbone traffic inputs

Git excludes both datasets. Replace `/path/to` with the directories containing
your inputs. Skip the copy if the files are already in place.

- **MAWI** needs eight load directories (`20%`, `30%`, …, `90%`), each containing 128 precomputed files from `trace-00.csv` through `trace-127.csv`.
- **SNDlib** needs 720 hourly BRAIN matrices from `demandMatrix_1min_20120901-0000_brain.xml` through `demandMatrix_1min_20120930-2300_brain.xml`.

```bash
hb=ns3/examples/hybrid-buffer
traces="$hb/star-sim-backbone-tests/traces/50G-400us-400us"
mkdir -p "$traces" "$hb/sndlib"
cp -rL /path/to/prefix-ecmp-8way-timeslice-400us "$traces/"
cp -rL /path/to/directed-brain-1hour-over-375day "$hb/sndlib/"
```

### 3. Prepare the FPGA

Connect one Alveo U50 (XCU50) on a single hardware target at `localhost:3121`.
Install Vivado with XCU50 support and load its environment in the current shell.
If your reviewer bundle includes `bitstreams/runtime/` and all prebuilt images,
you can skip the FPGA submodule checkout.

```bash
sudo apt install tcl
git submodule update --init --recursive -- fpga
command -v vivado && command -v tclsh
```

### 4. Run all experiments and plot all figures

**A live run reprograms the FPGA.** Back up any results you want to keep.
Choose **one** block. `run.py` generates and processes the data. Once it succeeds,
`plot.py` draws the figures from the new results.

When a selection includes both platforms (`main`, `all`, or `crosscheck`),
`run.py` starts the ns-3 and FPGA queues in parallel. Each queue runs its
tasks in order. Only one FPGA method runs at a time. The `-j` limit applies
to the native ns-3 scripts. Reprocessing follows the same queue order.
Use `--serial-platforms` to run one experiment group at a time, or
`--dry-run` to preview each queue without launching jobs.

If a task fails, the runner stops scheduling new batches and FPGA methods.
It waits for active work to finish before releasing the checkout lock.

**A. With supplied FPGA images.** Place each matching `hb_switch.bit` and
`hb_switch.ltx` pair in `bitstreams/scenario-N/<method>/prebuild/` for all
[15 designs](scripts/fpga/variants.json). Git excludes these files.

```bash
python run.py --case all &&
python plot.py --case all --reproduce
```

**B. Without supplied images.** Build all 15 designs locally, then use the
images in `rebuild/` for every hardware experiment.

```bash
python build_bitstreams.py &&
python run.py --case all --fpga-images rebuild &&
python plot.py --case all --reproduce
```

Repeat the same block to resume after an interruption. The runner reuses completed
runs. Add `--force` to `run.py` to repeat all measurements, or `-j 8` to limit
ns-3 to eight parallel jobs (default 24).

### Verify the results

The plotter reads [results/](results/) and `fpga/results/`. Check for **64** PDFs
and no `Skipping` messages. Missing FPGA or comparison inputs can cause the
plotter to skip a case.

```bash
find figures -type f -name 'reproduce-fig*.pdf' -size +0c | wc -l
```

Compare `reproduce-fig14a.pdf` with `reference-fig14a.pdf` in
[the MAWI directory](figures/evaluation/ns3/mawi-trace/) using the loss rates above.
See [known differences](paper/README.md#reproduction-notes) for the appendix.

### Run individual experiments

Each row gives the two commands for one part of the full run. With locally built
images, append `--fpga-images rebuild` to the FPGA and comparison **run** commands.

| Experiment | Run and process | Plot local results | PDFs |
| --- | --- | --- | ---: |
| Main ns-3 workloads and ablation | `python run.py --case ns3-main` | `python plot.py --case ns3-main --reproduce` | 8 |
| Four FPGA scenarios | `python run.py --case fpga` | `python plot.py --case fpga --reproduce` | 32 |
| Themis sweep | `python run.py --case themis-sweep` | `python plot.py --case themis-sweep --reproduce` | 16 |
| FPGA and ns-3 comparison | `python run.py --case crosscheck` | `python plot.py --case crosscheck --reproduce` | 8 |

**AI workload.** After step 1, you can skip steps 2–4 and run this example.
It generates its own traffic and produces four PDFs for Figures 15 and 16 under
[figures/evaluation/ns3/leaf-spine-ai/](figures/evaluation/ns3/leaf-spine-ai/).

```bash
python run.py --case ns3-main --workload leaf-spine-ai &&
python plot.py --case ns3-main --workload leaf-spine-ai --reproduce
```
