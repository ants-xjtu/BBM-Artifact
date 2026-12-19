# BBM Artifact

Compare BBM with other switch buffer management policies. Use the [archived data](paper/data/)
to redraw **64 panels across 24 figures** without submodules, traffic traces or FPGA hardware.

## Quick start

Run these commands from the repository root on Ubuntu 24.04 with Python 3.12.

```bash
sudo apt install python3-venv texlive-latex-extra texlive-fonts-recommended cm-super dvipng
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python plot.py --case all --quick-start
```

Look for 64 `quick-start-fig*.pdf` files beside the reference PDFs under [figures/](figures/).
To check [Figure 14(a)](figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf), open
`figures/evaluation/ns3/mawi-trace/quick-start-fig14a.pdf`. At 90% load, packet loss
is **0.97% for BBM** and **15.44% for DT-Hybrid**.

## Choose an experiment

Find the `--case` for your figure in the [experiment and figure index](paper/README.md).
For example, redraw the main paper or just FPGA Scenario 2 from archived data.

```bash
python plot.py --list
python plot.py --case main --quick-start
python plot.py --case scenario-2 --quick-start
```

## Rerun experiments (optional)

After [setting up ns-3](paper/README.md#ns-3-simulations), try the AI workload.
It generates its own traffic. Use `--dry-run` to preview the plan.

```bash
python run.py --case ns3-main --workload leaf-spine-ai --dry-run
python run.py --case ns3-main --workload leaf-spine-ai
python plot.py --case ns3-main --workload leaf-spine-ai --reproduce
```

This produces four `reproduce-fig*.pdf` files for Figures 15 and 16 in
[figures/evaluation/ns3/leaf-spine-ai/](figures/evaluation/ns3/leaf-spine-ai/).

For hardware experiments, see the [FPGA setup](paper/README.md#fpga-measurements).
**Live FPGA runs can reprogram the board.**
