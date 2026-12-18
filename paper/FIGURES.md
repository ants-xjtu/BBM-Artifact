# Paper figures and plotting scripts

Figure and page numbers follow the USENIX manuscript. Select a panel to open its reference PDF or a scenario to view its plotting script. See the [data guide](README.md) for the inputs each scenario needs. Use `python plot.py --case crosscheck --quick-start` to draw Figures 24 and 25.

| Figure | Page | Description | Paper panels | Plotting scripts |
| --- | --- | --- | --- | --- |
| 2 | 3 | Bandwidth trends for HBM and Jericho | [PDF](figures/fig2.pdf) | Reference only |
| 3 | 4 | Scenario 1 · DT buffer occupancy and DRAM throughput | [(a)](figures/fig3a.pdf) · [(b)](figures/fig3b.pdf) | [`scenario-1`](../scripts/motivation/scenario-1/plot.py) |
| 4 | 4 | Scenario 1 · Occupancy and throughput when only two queues access DRAM | [(a)](figures/fig4a.pdf) · [(b)](figures/fig4b.pdf) | [`scenario-1`](../scripts/motivation/scenario-1/plot.py) |
| 5 | 5 | Scenario 2 · Occupancy and cumulative packet drops under three traffic-placement policies | [(a)](figures/fig5a.pdf) · [(b)](figures/fig5b.pdf) · [(c)](figures/fig5c.pdf) · [(d)](figures/fig5d.pdf) | [`scenario-2`](../scripts/motivation/scenario-2/plot.py) |
| 6 | 5 | Scenario 3 · Buffer occupancy under four bandwidth-allocation policies | [(a)](figures/fig6a.pdf) · [(b)](figures/fig6b.pdf) · [(c)](figures/fig6c.pdf) · [(d)](figures/fig6d.pdf) | [`scenario-3`](../scripts/motivation/scenario-3/plot.py) |
| 7 | 6 | Scenario 4 · Buffer occupancy with passive and active DRAM use | [(a)](figures/fig7a.pdf) · [(b)](figures/fig7b.pdf) | [`scenario-4`](../scripts/motivation/scenario-4/plot.py) |
| 10 | 10 | Scenario 1 · BBM buffer occupancy and DRAM read/write bandwidth | [(a)](figures/fig10a.pdf) · [(b)](figures/fig10b.pdf) | [`scenario-1`](../scripts/evaluation/fpga/scenario-1/plot.py) |
| 11 | 10 | Scenario 2 · BBM DRAM occupancy and write bandwidth by queue | [(a)](figures/fig11a.pdf) · [(b)](figures/fig11b.pdf) | [`scenario-2`](../scripts/evaluation/fpga/scenario-2/plot.py) |
| 12 | 10 | Scenario 3 · Total BBM occupancy and estimated DRAM write bandwidth per flow | [(a)](figures/fig12a.pdf) · [(b)](figures/fig12b.pdf) | [`scenario-3`](../scripts/evaluation/fpga/scenario-3/plot.py) |
| 13 | 10 | Scenario 4 · BBM occupancy and DRAM read/write bandwidth with active DRAM use | [(a)](figures/fig13a.pdf) · [(b)](figures/fig13b.pdf) | [`scenario-4`](../scripts/evaluation/fpga/scenario-4/plot.py) |
| 14 | 11 | Backbone · Packet loss rates under MAWI and SNDlib workloads | [(a)](figures/fig14a.pdf) · [(b)](figures/fig14b.pdf) | [`mawi-trace`](../scripts/evaluation/ns3/mawi-trace/plot.py), [`sndlib`](../scripts/evaluation/ns3/sndlib/plot.py) |
| 15 | 11 | AllToAllv · Average and maximum normalized CCT across 64 servers | [(a)](figures/fig15a.pdf) · [(b)](figures/fig15b.pdf) | [`leaf-spine-ai`](../scripts/evaluation/ns3/leaf-spine-ai/plot.py) |
| 16 | 12 | AllToAllv · Average and worst switch packet loss rates with 64 servers | [(a)](figures/fig16a.pdf) · [(b)](figures/fig16b.pdf) | [`leaf-spine-ai`](../scripts/evaluation/ns3/leaf-spine-ai/plot.py) |
| 17 | 12 | Component ablation · Packet loss rates under MAWI and SNDlib workloads | [(a)](figures/fig17a.pdf) · [(b)](figures/fig17b.pdf) | [`mawi-trace`](../scripts/evaluation/ns3/mawi-trace/plot.py), [`sndlib`](../scripts/evaluation/ns3/sndlib/plot.py) |
| 24 | 21 | Scenario 2 · BBM occupancy and read/write bandwidth on FPGA and in ns-3 | [(a)](figures/fig24a.pdf) · [(b)](figures/fig24b.pdf) · [(c)](figures/fig24c.pdf) · [(d)](figures/fig24d.pdf) | [`crosscheck`](../scripts/appendix/crosscheck/plot.py) |
| 25 | 21 | Scenario 2 · DT occupancy and read/write bandwidth on FPGA and in ns-3 | [(a)](figures/fig25a.pdf) · [(b)](figures/fig25b.pdf) · [(c)](figures/fig25c.pdf) · [(d)](figures/fig25d.pdf) | [`crosscheck`](../scripts/appendix/crosscheck/plot.py) |
| 26 | 21 | Original Themis · Average and worst-port on-chip dequeue hit rates | [(a)](figures/fig26a.pdf) · [(b)](figures/fig26b.pdf) | [`sndlib`](../scripts/appendix/themis-sweep/plot.py), [`mawi-trace`](../scripts/appendix/themis-sweep/plot.py) |
| 27 | 22 | Themis parameter sweep · SNDlib packet loss rates | [(a)](figures/fig27a.pdf) · [(b)](figures/fig27b.pdf) · [(c)](figures/fig27c.pdf) · [(d)](figures/fig27d.pdf) | [`sndlib`](../scripts/appendix/themis-sweep/plot.py) |
| 28 | 22 | Themis parameter sweep · MAWI packet loss rates | [(a)](figures/fig28a.pdf) · [(b)](figures/fig28b.pdf) · [(c)](figures/fig28c.pdf) · [(d)](figures/fig28d.pdf) | [`mawi-trace`](../scripts/appendix/themis-sweep/plot.py) |
| 29 | 22 | Themis parameter sweep · Maximum normalized CCT for AllToAllv | [(a)](figures/fig29a.pdf) · [(b)](figures/fig29b.pdf) · [(c)](figures/fig29c.pdf) · [(d)](figures/fig29d.pdf) | [`leaf-spine-ai`](../scripts/appendix/themis-sweep/plot.py) |
| 30 | 22 | Worst-port on-chip dequeue hit rates for the original and tuned Themis configurations | [(a)](figures/fig30a.pdf) · [(b)](figures/fig30b.pdf) | [`sndlib`](../scripts/appendix/themis-sweep/plot.py), [`mawi-trace`](../scripts/appendix/themis-sweep/plot.py) |
| 31 | 23 | Four hardware scenarios · Normalized queue send rates and average port utilization | [(a)](figures/fig31a.pdf) · [(b)](figures/fig31b.pdf) · [(c)](figures/fig31c.pdf) · [(d)](figures/fig31d.pdf) | [`scenario-1`](../scripts/appendix/fpga-supplement/scenario-1/plot.py), [`scenario-2`](../scripts/appendix/fpga-supplement/scenario-2/plot.py), [`scenario-3`](../scripts/appendix/fpga-supplement/scenario-3/plot.py), [`scenario-4`](../scripts/appendix/fpga-supplement/scenario-4/plot.py) |
| 32 | 24 | Scenario 1 · BBM SRAM and DRAM occupancy by queue | [(a)](figures/fig32a.pdf) · [(b)](figures/fig32b.pdf) | [`scenario-1`](../scripts/appendix/fpga-supplement/scenario-1/plot.py) |
| 33 | 24 | Scenario 2 · BBM SRAM and DRAM occupancy for each of two flows | [(a)](figures/fig33a.pdf) · [(b)](figures/fig33b.pdf) | [`scenario-2`](../scripts/appendix/fpga-supplement/scenario-2/plot.py) |
| 34 | 24 | Scenario 3 · SRAM and DRAM occupancy for three BBM queues | [(a)](figures/fig34a.pdf) · [(b)](figures/fig34b.pdf) | [`scenario-3`](../scripts/appendix/fpga-supplement/scenario-3/plot.py) |
