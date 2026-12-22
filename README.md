# BBM Artifact

This artifact accompanies the paper on BBM, a switch buffer management policy.
It contains the ns-3 simulation, the FPGA implementation, experiment runners,
plotting scripts, and the data needed to reproduce the paper figures. The
instructions below start with access to the remote FPGA testbed, prepare the
plotting environment, run a small end-to-end crosscheck, and then describe the
complete reproduction workflow. The [paper figure index](paper/README.md) lists
the scripts and reference PDFs for every result.

## Getting Started Instructions

### Testbed

The hardware experiments require a Xilinx Alveo U50 FPGA. Reviewers can use the
remote FPGA testbed during the evaluation period without local FPGA hardware.
The testbed is available through SSH with the following connection details.

| Field | Value |
| --- | --- |
| Hostname | `hw.netperf.cc` |
| Port | `2227` |
| Username | `nsdi27` |
| Authentication | SSH private key provided in a HotCRP comment |
| FPGA | Xilinx Alveo U50 |

The private key will be provided to reviewers in a HotCRP comment when comments
become available. Save it as `~/.ssh/nsdi27` and restrict its permissions before
connecting.

```bash
chmod 600 ~/.ssh/nsdi27
ssh -i ~/.ssh/nsdi27 -p 2227 nsdi27@hw.netperf.cc
```

The same connection can be configured in `~/.ssh/config`.

```sshconfig
Host nsdi27-ae
    HostName hw.netperf.cc
    Port 2227
    User nsdi27
    IdentityFile ~/.ssh/nsdi27
```

After this configuration, connect with:

```bash
ssh nsdi27-ae
```

The remote testbed has the system-level tools needed for the hardware
experiments. If you encounter a problem accessing or using the testbed, contact
the authors through HotCRP.

### Setup

Clone the repository and all of its submodules in one command. The URL rewrite
allows public GitHub submodules whose recorded URLs use SSH to be fetched over
HTTPS.

```bash
git -c url."https://github.com/".insteadOf=git@github.com: \
    clone --recurse-submodules https://github.com/ants-xjtu/BBM-Artifact.git
cd BBM-Artifact
```

Create a Python virtual environment and install the plotting dependencies listed
in `requirements.txt`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The repository includes the archived input tables under
[`paper/data/`](paper/data/). The plotting command reads those tables and writes
the generated PDFs under [`figures/`](figures/).

```bash
python plot.py --case all --quick-start
```

The command should produce 64 non-empty PDFs across the paper's 24 figures.
Each generated `quick-start-fig*.pdf` is placed next to its corresponding
`reference-fig*.pdf`.

### Running a Simple Experiment

The crosscheck is the smallest end-to-end experiment in the artifact. It runs
the BBM and DT comparison on the ns-3 side and the FPGA side, decodes the
captures, and generates the data used by Figures 24 and 25. It is intended as a
quick start because it exercises the complete experiment pipeline with a small
independent capture.

Run the crosscheck from the repository root on the testbed. The prebuilt images
avoid a Vivado rebuild for this first experiment.

```bash
source .venv/bin/activate
python run.py --case crosscheck --fpga-images prebuild
```

After the run completes, generate the crosscheck figures.

```bash
python plot.py --case crosscheck --reproduce
```

The generated PDFs are written under
[`figures/appendix/crosscheck/`](figures/appendix/crosscheck/). The corresponding
reference figures are:

| Result | Reference figure |
| --- | --- |
| BBM SRAM occupancy | [Figure 24(a)](figures/appendix/crosscheck/reference-fig24a.pdf) |
| BBM DRAM occupancy | [Figure 24(b)](figures/appendix/crosscheck/reference-fig24b.pdf) |
| BBM DRAM read bandwidth | [Figure 24(c)](figures/appendix/crosscheck/reference-fig24c.pdf) |
| BBM DRAM write bandwidth | [Figure 24(d)](figures/appendix/crosscheck/reference-fig24d.pdf) |
| DT SRAM occupancy | [Figure 25(a)](figures/appendix/crosscheck/reference-fig25a.pdf) |
| DT DRAM occupancy | [Figure 25(b)](figures/appendix/crosscheck/reference-fig25b.pdf) |
| DT DRAM read bandwidth | [Figure 25(c)](figures/appendix/crosscheck/reference-fig25c.pdf) |
| DT DRAM write bandwidth | [Figure 25(d)](figures/appendix/crosscheck/reference-fig25d.pdf) |

## Detailed Instructions

### One-command Reproduction

The following sequence builds the pinned FPGA designs, runs every ns-3 and FPGA
experiment, and generates all paper figures from the resulting measurements.
Run it from the repository root on the prepared testbed.

```bash
source .venv/bin/activate
python build_bitstreams.py && \
python run.py --case all && \
python plot.py --case all --reproduce
```

Use the dry-run option to inspect the complete plan before starting the
experiments.

```bash
python run.py --case all --dry-run
```

Each FPGA experiment replaces the design currently loaded on the board. The
runner executes one FPGA task at a time and stores raw captures under
`fpga/results/`. Decoded tables are written under `results/`, and reproduced
PDFs are written under `figures/`.

### Artifact Claims

The table below maps each artifact claim to the paper section, the experiment
scenario, the paper figures, and the commands described later in this document.

| Paper section | Scenario or workload | Paper figures | Commands |
| --- | --- | --- | --- |
| Motivation | Scenario 1 | [Figures 3 and 4](#motivation) | [Scenario 1 commands](#motivation) |
| Motivation | Scenario 2 | [Figure 5](#motivation) | [Scenario 2 commands](#motivation) |
| Motivation | Scenario 3 | [Figure 6](#motivation) | [Scenario 3 commands](#motivation) |
| Motivation | Scenario 4 | [Figure 7](#motivation) | [Scenario 4 commands](#motivation) |
| BBM evaluation | Scenario 1 | [Figure 10](#bbm-evaluation) | [Scenario 1 commands](#bbm-evaluation) |
| BBM evaluation | Scenario 2 | [Figure 11](#bbm-evaluation) | [Scenario 2 commands](#bbm-evaluation) |
| BBM evaluation | Scenario 3 | [Figure 12](#bbm-evaluation) | [Scenario 3 commands](#bbm-evaluation) |
| BBM evaluation | Scenario 4 | [Figure 13](#bbm-evaluation) | [Scenario 4 commands](#bbm-evaluation) |
| ns-3 evaluation | MAWI trace | [Figure 14(a)](#ns-3-evaluation) | [MAWI command](#ns-3-evaluation) |
| ns-3 evaluation | SNDlib | [Figure 14(b)](#ns-3-evaluation) | [SNDlib command](#ns-3-evaluation) |
| ns-3 evaluation | Leaf-spine AI workload | [Figures 15 and 16](#ns-3-evaluation) | [AI workload command](#ns-3-evaluation) |
| ns-3 evaluation | MAWI and SNDlib ablation | [Figure 17](#ns-3-evaluation) | [ns-3 evaluation commands](#ns-3-evaluation) |
| FPGA and ns-3 comparison | Scenario 2 with BBM and DT | [Figures 24 and 25](#fpga-and-ns-3-comparison) | [Crosscheck command](#fpga-and-ns-3-comparison) |
| Themis sweep | SNDlib, MAWI, and AI workload | [Figures 26–30](#themis-sweep) | [Themis commands](#themis-sweep) |
| FPGA supplement | Scenarios 1–4 | [Figures 31–34](#fpga-supplement) | [Supplement commands](#fpga-supplement) |

### Motivation

The motivation experiments correspond to Figures 3–7. Each scenario command
runs the scenario's configured methods, captures the required FPGA probes, and
decodes the measurements needed by the motivation plots and the supplementary
plots. The configured method sets are `bbm`, `dt`, and `dt-2d2s` for Scenario 1,
`bbm`, `dt`, `small_dram`, and `large_dram` for Scenario 2, `bbm`, `dt`,
`dt-1d2s`, `dt-2d1s`, and `route-admin` for Scenario 3, and `bbm`, `dt`, and
`dt-2d` for Scenario 4.

| Scenario | Command | Reference figures |
| --- | --- | --- |
| Scenario 1 | `python run.py --case scenario-1 --fpga-images prebuild` | [3(a)](figures/motivation/scenario-1/reference-fig03a.pdf), [3(b)](figures/motivation/scenario-1/reference-fig03b.pdf), [4(a)](figures/motivation/scenario-1/reference-fig04a.pdf), [4(b)](figures/motivation/scenario-1/reference-fig04b.pdf) |
| Scenario 2 | `python run.py --case scenario-2 --fpga-images prebuild` | [5(a)](figures/motivation/scenario-2/reference-fig05a.pdf), [5(b)](figures/motivation/scenario-2/reference-fig05b.pdf), [5(c)](figures/motivation/scenario-2/reference-fig05c.pdf), [5(d)](figures/motivation/scenario-2/reference-fig05d.pdf) |
| Scenario 3 | `python run.py --case scenario-3 --fpga-images prebuild` | [6(a)](figures/motivation/scenario-3/reference-fig06a.pdf), [6(b)](figures/motivation/scenario-3/reference-fig06b.pdf), [6(c)](figures/motivation/scenario-3/reference-fig06c.pdf), [6(d)](figures/motivation/scenario-3/reference-fig06d.pdf) |
| Scenario 4 | `python run.py --case scenario-4 --fpga-images prebuild` | [7(a)](figures/motivation/scenario-4/reference-fig07a.pdf), [7(b)](figures/motivation/scenario-4/reference-fig07b.pdf) |

Use `--method METHOD` to capture one method from a scenario and
`--fpga-images prebuild` to use a matching prebuilt image.

```bash
python run.py --case scenario-3 --method dt --fpga-images prebuild
python plot.py --case scenario-3 --reproduce
```

### BBM Evaluation

The BBM evaluation experiments correspond to Figures 10–13. They use the same
scenario-level FPGA runs as the motivation experiments and write the BBM
evaluation tables under `results/evaluation/fpga/`.

| Scenario | Command | Reference figures |
| --- | --- | --- |
| Scenario 1 | `python run.py --case scenario-1 --fpga-images prebuild` | [10(a)](figures/evaluation/fpga/scenario-1/reference-fig10a.pdf), [10(b)](figures/evaluation/fpga/scenario-1/reference-fig10b.pdf) |
| Scenario 2 | `python run.py --case scenario-2 --fpga-images prebuild` | [11(a)](figures/evaluation/fpga/scenario-2/reference-fig11a.pdf), [11(b)](figures/evaluation/fpga/scenario-2/reference-fig11b.pdf) |
| Scenario 3 | `python run.py --case scenario-3 --fpga-images prebuild` | [12(a)](figures/evaluation/fpga/scenario-3/reference-fig12a.pdf), [12(b)](figures/evaluation/fpga/scenario-3/reference-fig12b.pdf) |
| Scenario 4 | `python run.py --case scenario-4 --fpga-images prebuild` | [13(a)](figures/evaluation/fpga/scenario-4/reference-fig13a.pdf), [13(b)](figures/evaluation/fpga/scenario-4/reference-fig13b.pdf) |

Generate the evaluation figures for a completed scenario with:

```bash
python plot.py --case scenario-1 --reproduce
```

Replace `scenario-1` with the selected scenario. A scenario run also produces
the supplementary tables used by Figures 31–34.

### ns-3 Evaluation

The ns-3 evaluation corresponds to Figures 14–17. The MAWI and SNDlib commands
run the main evaluation and its ablation tables. The leaf-spine command runs the
AI workload used by Figures 15 and 16.

| Workload | Command | Reference figures |
| --- | --- | --- |
| MAWI trace | `python run.py --case ns3-main --workload mawi-trace` | [14(a)](figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf), [17(a)](figures/evaluation/ablation/reference-fig17a.pdf) |
| SNDlib | `python run.py --case ns3-main --workload sndlib` | [14(b)](figures/evaluation/ns3/sndlib/reference-fig14b.pdf), [17(b)](figures/evaluation/ablation/reference-fig17b.pdf) |
| Leaf-spine AI workload | `python run.py --case ns3-main --workload leaf-spine-ai` | [15(a)](figures/evaluation/ns3/leaf-spine-ai/reference-fig15a.pdf), [15(b)](figures/evaluation/ns3/leaf-spine-ai/reference-fig15b.pdf), [16(a)](figures/evaluation/ns3/leaf-spine-ai/reference-fig16a.pdf), [16(b)](figures/evaluation/ns3/leaf-spine-ai/reference-fig16b.pdf) |

Generate the ns-3 evaluation and ablation figures with:

```bash
python plot.py --case ns3-main --reproduce
```

### FPGA and ns-3 Comparison

The crosscheck corresponds to Figures 24 and 25. It runs the BBM and DT
comparison on both platforms and writes the ns-3 summaries under
`results/appendix/crosscheck/ns3/` and the FPGA tables under
`results/appendix/crosscheck/fpga/`.

```bash
python run.py --case crosscheck --fpga-images prebuild
python plot.py --case crosscheck --reproduce
```

The reference figures are [24(a)](figures/appendix/crosscheck/reference-fig24a.pdf),
[24(b)](figures/appendix/crosscheck/reference-fig24b.pdf),
[24(c)](figures/appendix/crosscheck/reference-fig24c.pdf),
[24(d)](figures/appendix/crosscheck/reference-fig24d.pdf),
[25(a)](figures/appendix/crosscheck/reference-fig25a.pdf),
[25(b)](figures/appendix/crosscheck/reference-fig25b.pdf),
[25(c)](figures/appendix/crosscheck/reference-fig25c.pdf), and
[25(d)](figures/appendix/crosscheck/reference-fig25d.pdf).

### Themis Sweep

The Themis sweep corresponds to Figures 26–30. Run one workload at a time or
select the complete sweep.

| Workload | Command | Reference figures |
| --- | --- | --- |
| SNDlib | `python run.py --case themis-sweep --workload sndlib` | [26(a)](figures/appendix/themis-sweep/sndlib/reference-fig26a.pdf), [27(a)](figures/appendix/themis-sweep/sndlib/reference-fig27a.pdf), [27(b)](figures/appendix/themis-sweep/sndlib/reference-fig27b.pdf), [27(c)](figures/appendix/themis-sweep/sndlib/reference-fig27c.pdf), [27(d)](figures/appendix/themis-sweep/sndlib/reference-fig27d.pdf), [30(a)](figures/appendix/themis-sweep/sndlib/reference-fig30a.pdf) |
| MAWI trace | `python run.py --case themis-sweep --workload mawi-trace` | [26(b)](figures/appendix/themis-sweep/mawi-trace/reference-fig26b.pdf), [28(a)](figures/appendix/themis-sweep/mawi-trace/reference-fig28a.pdf), [28(b)](figures/appendix/themis-sweep/mawi-trace/reference-fig28b.pdf), [28(c)](figures/appendix/themis-sweep/mawi-trace/reference-fig28c.pdf), [28(d)](figures/appendix/themis-sweep/mawi-trace/reference-fig28d.pdf), [30(b)](figures/appendix/themis-sweep/mawi-trace/reference-fig30b.pdf) |
| Leaf-spine AI workload | `python run.py --case themis-sweep --workload leaf-spine-ai` | [29(a)](figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29a.pdf), [29(b)](figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29b.pdf), [29(c)](figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29c.pdf), [29(d)](figures/appendix/themis-sweep/leaf-spine-ai/reference-fig29d.pdf) |

Generate the completed sweep figures with:

```bash
python plot.py --case themis-sweep --reproduce
```

### FPGA Supplement

The FPGA supplementary experiments correspond to Figures 31–34. Their tables
are produced by the scenario runs described in the Motivation and BBM
Evaluation sections.

| Scenario | Command | Reference figures |
| --- | --- | --- |
| Scenario 1 | `python run.py --case scenario-1 --fpga-images prebuild` | [31(a)](figures/appendix/fpga-supplement/scenario-1/reference-fig31a.pdf), [32(a)](figures/appendix/fpga-supplement/scenario-1/reference-fig32a.pdf), [32(b)](figures/appendix/fpga-supplement/scenario-1/reference-fig32b.pdf) |
| Scenario 2 | `python run.py --case scenario-2 --fpga-images prebuild` | [31(b)](figures/appendix/fpga-supplement/scenario-2/reference-fig31b.pdf), [33(a)](figures/appendix/fpga-supplement/scenario-2/reference-fig33a.pdf), [33(b)](figures/appendix/fpga-supplement/scenario-2/reference-fig33b.pdf) |
| Scenario 3 | `python run.py --case scenario-3 --fpga-images prebuild` | [31(c)](figures/appendix/fpga-supplement/scenario-3/reference-fig31c.pdf), [34(a)](figures/appendix/fpga-supplement/scenario-3/reference-fig34a.pdf), [34(b)](figures/appendix/fpga-supplement/scenario-3/reference-fig34b.pdf) |
| Scenario 4 | `python run.py --case scenario-4 --fpga-images prebuild` | [31(d)](figures/appendix/fpga-supplement/scenario-4/reference-fig31d.pdf) |

Plot all completed FPGA supplementary results with:

```bash
python plot.py --case fpga --reproduce
```
