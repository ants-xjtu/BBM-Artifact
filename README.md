# BBM Artifact

This artifact compares BBM with other switch buffer management policies.
[Redraw the paper figures](#redraw-the-paper-figures) using the included data, or
[rerun the experiments](#rerun-the-experiments) to collect new measurements.
The [figure index](paper/README.md) maps each experiment to its paper figures.

## Setup

Use Bash on Ubuntu 24.04 with Git and Python 3.12. If you already have a checkout,
start in the repository root and skip the first two commands.

```bash
git clone https://github.com/ants-xjtu/BBM-Artifact.git
cd BBM-Artifact
sudo apt install python3-venv texlive-latex-extra texlive-fonts-recommended cm-super dvipng
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Redraw the paper figures

This command reads [paper/data/](paper/data/). It needs no submodules, traffic traces or FPGA.

```bash
python plot.py --case all --quick-start
```

Expect **64 PDFs across 24 figures** under [figures/](figures/).
Each `quick-start-fig*.pdf` sits beside its `reference-fig*.pdf` original.

Both plotting modes use the same relative paths, readers and renderers. The
input root changes from `paper/data/` to `results/` for `--reproduce`, and the
PDF prefix changes to `reproduce-`. Each section and scenario has its own
plot tables, even when two tables contain identical measurements.

## Rerun the experiments

Keep the [Python environment](#setup) active. A full run needs SSH access to the [submodules](.gitmodules),
Vivado and one Alveo U50. The ns-3 submodule includes the MAWI and SNDlib inputs.

### 1. Build ns-3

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

For the main evaluation, ablation and Themis sweep, `run.py` reads the archived
inputs in `ns3/examples/hybrid-buffer/star-sim-backbone-tests/workload-archive/`.
Both workloads cover eight loads from 20% to 90% in steps of 10 percentage points.

- `mawi-trace/` contains 128 per-port CSVs per load for a 400 µs traffic window.
- `sndlib/` contains one `50G-<load>%/matrix.txt` per load. Each matrix combines
  720 hourly BRAIN snapshots from September 2012 into one 400 µs epoch on
  128 ports at 50 Gbps.

To rerun either workload without an FPGA, raw packet captures or XML files,
choose the corresponding command.

```bash
python run.py --case mawi-trace
python run.py --case sndlib
```

### 2. Set up the FPGA

Load Vivado with XCU50 support. Connect one Alveo U50 to the hardware server at `localhost:3121`.
Skip the FPGA submodule if your bundle includes both `bitstreams/runtime/` and prebuilt bitstreams.

```bash
sudo apt install tcl
git submodule update --init --recursive -- fpga
command -v vivado && command -v tclsh
```

### 3. Run all experiments

`run.py` runs ns-3 and FPGA experiments in parallel. **Each FPGA experiment replaces
the design currently on the board.** Preview the plan with `python run.py --case all --dry-run`.

**If you have prebuilt bitstreams**, put each matching `hb_switch.bit` and `hb_switch.ltx`
pair in `bitstreams/scenario-N/<method>/prebuild/` for all [15 designs](scripts/fpga/variants.json).

```bash
python run.py --case all
```

**To build the pinned FPGA sources locally**, initialize the FPGA submodule and run the following commands.

```bash
python build_bitstreams.py &&
python run.py --case all --fpga-images rebuild
```

The published `prebuild` images use the original probe indices. Fresh builds from
[the pinned revisions](scripts/fpga/variants.json) use the 38-probe V3 design with
a two-stage multiplexer. The builder skips complete pairs already in `rebuild/`.
Move any older pair aside before rebuilding that method.

The runner requests statistics by name. The FPGA scripts use the VIO instance
name in the matching `hb_switch.ltx` to select the V3, 22-probe V2 or original
layout. Run `bash run.sh --image-dir /path/to/images --list` from `fpga/` to
inspect the mapping offline. Each figure requests only the probes it needs.
The baseline plots in scenarios 1 and 4 use measured VOQ states to mark migration times.

### 4. Plot and verify the results

After `run.py` succeeds, use `python plot.py --case all --reproduce` to plot the data in `results/`.

Before rendering, `plot.py` checks every input for the selected cases. A missing,
empty or linked table stops the command and identifies the path. For a partial
run, select just the experiments you completed, for example
`python plot.py --case ns3-main --reproduce` or
`python plot.py --case themis-sweep --reproduce`. If your results use the older
`across-load/` layout, regenerate the summaries from saved runs as described below.

For each FPGA method, `run.py` calls `fpga/run.sh` to save the raw ILA probes in
`fpga/results/scenario-N/<method>/run/`. The independent crosscheck uses
`fpga/results/crosscheck/<method>/run/`. Each capture is decoded once by
`fpga/post-process.sh`, which exports separate CSVs for each section.
Once all methods in a scenario have port and queue measurements, `run.py`
computes that scenario's Figure 31 table. The plotter reads the table directly.

| Figures | FPGA plot inputs under either data root |
| --- | --- |
| 3–7 | `motivation/scenario-N/<method>/` for each baseline |
| 10–13 | `evaluation/fpga/scenario-N/bbm/` |
| 24–25 | `appendix/crosscheck/fpga/{bbm,dt}/` |
| 31 | `appendix/fpga-supplement/scenario-N/port-utilization.tsv` |
| 32–34 | `appendix/fpga-supplement/scenario-N/bbm/` |

Live runs replace the selected methods' measurements in place. To refresh
the CSVs from saved probes without accessing the board, run
`python run.py --case fpga --process-only` for the four scenarios or
`python run.py --case crosscheck --platform fpga --process-only` for the comparison.

The ns-3 tools read saved runs in `ns3/results/` and write their CSVs directly
to the directories used by `plot.py`. To refresh just the main evaluation and
ablation tables, run `python run.py --case ns3-main --process-only`.

The main ns-3 results use one CSV per workload under `results/evaluation/ns3/`.
Figure 14 reads `bm-summary.csv` for MAWI and SNDlib. Figures 15 and 16 use
`leaf-spine-ai/ai-workload-summary.csv`. For Figure 17, `run.py` copies each
complete MAWI and SNDlib `bm-summary.csv` to `results/evaluation/ablation/<workload>/`.
The plotter selects the four ablation policies when it reads the copy.

The Themis sweep stores one table per workload under `results/appendix/themis-sweep/`.
MAWI and SNDlib each use `bm-summary.csv`. Figures 26 and 30 read the
`worst_port_sram_hit_rate` column computed by ns-3. The AI workload uses
`leaf-spine-ai/ai-workload-summary.csv`. To refresh these tables from saved
simulations, run `python run.py --case themis-sweep --process-only`.

For Figures 24 and 25, the ns-3 tool `summarize_motivation.py`
reads the BBM and DT runs of `star-sim-motivation-02`. It writes occupancy
events to `buffer-occupancy.csv` and 5 µs DRAM bandwidth averages to
`memory-throughput.csv` under `results/appendix/crosscheck/ns3/`.
Run `python run.py --case crosscheck --platform ns3 --process-only` to
refresh both tables from saved runs without accessing the FPGA.

```bash
python plot.py --case all --reproduce
find figures -type f -name 'reproduce-fig*.pdf' -size +0c | wc -l
```

Expect **64 PDFs**. Compare each `reproduce-fig*.pdf`
with the matching `reference-fig*.pdf` in the same directory.
