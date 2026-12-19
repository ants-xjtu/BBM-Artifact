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

## Rerun the experiments

Keep the [Python environment](#setup) active. A full run needs SSH access to the [submodules](.gitmodules),
Vivado and one Alveo U50. The ns-3 submodule includes the prepared traffic inputs.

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

The main evaluation, ablation and Themis sweep share the same backbone inputs at
eight loads from 20% to 90%. Both ns-3 runners read their inputs directly from
`ns3/examples/hybrid-buffer/star-sim-backbone-tests/`.

- **MAWI** uses 128 per-port CSVs per load in `traces/` for a 400 µs window.
- **SNDlib** uses one `matrices/brain-201209/50G-<load>%/matrix.txt` per load.
  Each matrix combines 720 hourly BRAIN demand matrices from September 2012 into
  one 400 µs epoch on 128 ports at 50 Gbps using the `group_weighted` mapping.

To rerun either workload without an FPGA, use `python run.py --case mawi-trace`
or `python run.py --case sndlib`. Neither command needs raw packet captures or XML files.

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

**If you cloned the repository without bitstreams**, build them locally, then run the experiments.

```bash
python build_bitstreams.py &&
python run.py --case all --fpga-images rebuild
```

### 4. Plot and verify the results

After `run.py` succeeds, use `python plot.py --case all --reproduce` to plot the data in `results/`.

For each FPGA method, `run.py` calls `fpga/run.sh` to save the raw ILA probes in
`fpga/results/scenario-N/<method>/run/`. The independent crosscheck uses
`fpga/results/crosscheck/<method>/run/`. Each capture is decoded once by
`fpga/post-process.sh`, which exports only the CSVs used by each set of figures.

| Figures | FPGA input directory under `results/` |
| --- | --- |
| 3–7 | `motivation/scenario-N/<method>/` for each baseline |
| 10–13 | `evaluation/fpga/scenario-N/bbm/` |
| 24–25 | `appendix/crosscheck/fpga/{bbm,dt}/` |
| 31–34 | `appendix/fpga-supplement/scenario-N/<method>/` |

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

Expect **64 PDFs** and no `Skipping` messages. Compare each `reproduce-fig*.pdf`
with the matching `reference-fig*.pdf` in the same directory.
