# ns-3 backbone reproduction

On 18 December 2026, the MAWI and SNDlib reruns reproduced **all 112 distinct packet-loss values in Figures 14 and 17**. The previous local run differed at 44 of these points. Both runs used byte-identical generated traffic files for all 432 cases.

## Configuration and checks

The run used ns-3 `619c09ba8` with Ramulator `4433a403`. Both workloads used the [128-port, 50 Gbps topology](../ns3/examples/hybrid-buffer/star-sim-backbone-tests/scenarios/topologyBackBoneStar128x50G.yaml) and its [32-channel HBM configuration](../ns3/examples/hybrid-buffer/star-sim-backbone-tests/scenarios/hbmStar32Ch.yaml). The `HBM_2Gbps` preset now derives the read-to-write interval after applying overrides. A check against the rebuilt shared library returned a 1 ns clock and `nRTW = nCL + nBL + 2 - nCWL = 7 + 2 + 2 - 7 = 4` cycles. The previous preset used 3 cycles.

The [backbone commands](../README.md#run-individual-experiments) ran in fresh output directories with 27 parallel jobs per workload. Each workload completed 27 policies at eight loads from 20% through 90%. Every row passed the check that transmitted packets equal received plus dropped packets. The comparison used the [archived summaries](data/evaluation/ns3/) for numeric values and the [original PDFs](README.md#ns-3-workloads) for visual checks.

## Main evaluation

The following packet-loss rates at 90% load match the paper. Figure 14 uses Themis-sbm (8/0.25) for its Themis curve.

| Workload | BBM | DT-Hybrid | Themis | Occamy-Hybrid | LQD-Hybrid |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MAWI](../figures/evaluation/ns3/mawi-trace/reference-fig14a.pdf) | 0.9666% | 15.4412% | 22.0693% | 12.7601% | 11.7214% |
| [SNDlib](../figures/evaluation/ns3/sndlib/reference-fig14b.pdf) | 2.4534% | 17.8882% | 17.7224% | 12.2610% | 10.7582% |

BBM had zero loss through 80% load on both workloads. At 90% load, the MAWI ablation in [Figure 17(a)](../figures/evaluation/ablation/reference-fig17a.pdf) went from 15.4412% for DT to 5.4213% with parallelism, 4.0642% with proactive migration, and 0.9666% with all BBM components. [Figure 17(b)](../figures/evaluation/ablation/reference-fig17b.pdf) followed the same order at 17.8882%, 7.7209%, 6.1808%, and 2.4534%.

The plotter rendered both backbone workloads together to share the Figure 14 scale. Figures 15, 16, and 29 used the existing local AI summary. The AI simulation was outside this rerun. Across Figures 14–17, all 224 plotted values matched, counting recurring series in each panel. All eight panels also matched the original PDFs pixel for pixel when rasterized with Poppler at 200 dpi.

## Appendix differences

The default local plots matched 14 of the 24 ns-3 panels at 200 dpi. Rendering the archived data with the same plotter matched all 24. Two effects account for the ten differing panels.

- **Figures 26 and 30.** All 4,096 per-port SRAM and DRAM counter pairs agreed for Original Themis and Themis-sbm (8/0.25). The local [Themis calculation](../ns3/examples/hybrid-buffer/tools/voq_hit_rate_summary.py) uses `1 - D/S` because DRAM reads are a subset of dequeues. The [archived definition](DATA.md#reproducibility-notes) uses `S/(S+D)`. The largest difference was at 80% SNDlib load, where the worst port reached 74.8220% locally and 79.8862% in the paper. Applying the paper formula to the local counters reproduced all four original panels at 200 dpi.
- **Figures 27(a,c,d) and 28(a,c,d).** Of the 304 distinct backbone loss values in the archive, 281 matched. The 23 differences were confined to Themis-sbm with swap-out 16 and swap-in 0.125, 0.25, or 0.5. The 14 SNDlib differences peaked at 4.9993 percentage points for 16/0.25 at 90% load. The nine MAWI differences peaked at 5.1384 points for 16/0.5 at 90% load. All 48 runs for those parameter pairs had the same per-flow packet counts sent and first and last transmission times as the archive.

Historical logs help explain the sweep differences. The 48 corresponding historical FlowMonitor XML files matched the files in `hybrid-buffer-figure-data.zip` byte for byte. The SNDlib logs used `hbmStar32ChGem5.yaml`, a separate timing profile with `nRTW=18` and other timing changes, available in ns-3 revision `135005a3b`. The MAWI logs used the default topology, and every flow in all 24 MAWI cases received the same number of packets as in the previous local run with the 3-cycle preset. The archive does not record the loaded Ramulator library, so the exact historical MAWI timing cannot be verified from its executable hash alone. The reported rerun used the same 4-cycle configuration for every policy.
