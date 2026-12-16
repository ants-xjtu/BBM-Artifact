# 论文原图与归档数据

[图表索引](FIGURES.md)列出 65 份[参考 PDF](figures/)。图 2 展示硬件规格，仅供参考。其余 24 张实验图共 64 个面板。[panels.tsv](panels.tsv) 中的 `scenario` 指定面板所属场景，`scripts` 指向该场景的绘图入口，`rendered_pdf` 是脚本输出名，`pdf` 是论文原图路径。[plot.py](../plot.py) 按场景调用绘图脚本，再将输出命名为 `fig3a.pdf` 等。

## 复现输入

按照[根目录说明](../README.md)配置绘图环境后，在仓库根目录运行以下命令。

```bash
python plot.py ns3 --data-dir paper/data --output-dir figures/paper
python plot.py sndlib --data-dir paper/data --output-dir figures/sndlib
```

[归档数据](data/)与[本地结果](../results/)共用以下结构。当前五份 CSV 来自仓库已有的三组 ns-3 实验记录和单独运行的交叉验证仿真。FPGA 目录预留给实测记录。

```text
<数据根目录>/
├── ns3/
│   ├── sndlib/bm-summary.csv
│   ├── mawi-trace/bm-summary.csv
│   ├── leaf-spine-ai/ai-workload-summary.csv
│   └── crosscheck/
│       ├── buffer-occupancy.csv
│       └── memory-throughput.csv
└── fpga/
    ├── pathological/<方法>/*.csv
    ├── differentiation/<方法>/*.csv
    ├── granularity/<方法>/*.csv
    └── reactive/<方法>/*.csv
```

## ns-3 汇总字段

- 两个骨干网场景各含 27 种方法和 8 个负载，共 216 条记录。按 `bm` 和 `load_percent` 选择数据，读取 `drop_rate`、`sram_hit_rate` 和 `worst_port_hit_rate`。最后一项由上游 `read_port_hit_summary` 读取各负载的 VOQ 表得到，仅为原始 Themis 和 8/0.25 变体导出。
- AI 场景包含 21 种方法和 4 种消息大小，共 84 条记录。读取 `avg_switch_loss_rate` 和 `worst_switch_loss_rate`。上游 `normalize_cct` 按相同消息大小计算 `avg_jct_over_bbm`、`max_jct_over_bbm` 和 `max_jct_over_themis`。
- 交叉验证使用 `ns3/crosscheck` 的两张表以及 `fpga/differentiation/{bbm,dt}/` 的硬件记录。占用取每个 5 µs 时间箱的最后一次分配值，带宽取工具导出的 Gbps 值。空白字段表示该时间箱无观测值。

## FPGA 实测记录

每个方法一个子目录，保留采集端的 CSV 名称，例如 `port.csv`、`total_dropped_pkt.csv`、`sram_usage.csv`、`dram_usage.csv`、`dram_read_throughput.csv` 和 `dram_write_throughput.csv`。队列和带宽面板还需要对应的 VOQ 和吞吐率记录。

| 场景 | 方法子目录 |
| --- | --- |
| [pathological](../scripts/fpga/pathological/plot.py) | `bbm`、`dt`、`dt-2d2s` |
| [differentiation](../scripts/fpga/differentiation/plot.py) | `bbm`、`dt`、`small_dram`、`large_dram` |
| [granularity](../scripts/fpga/granularity/plot.py) | `bbm`、`dt`、`dt-1d2s`、`dt-2d1s`、`route-admin` |
| [reactive](../scripts/fpga/reactive/plot.py) | `bbm`、`dt`、`dt-2d` |

## 与参考图对照

当前 ns-3 工具对 Themis 使用 `1 − DRAM 出队数 / SRAM 出队数`，原归档绘图脚本使用 `SRAM 出队数 / (SRAM 出队数 + DRAM 出队数)`，命中率可能有差异。交叉验证的分箱曲线也可能与原始逐事件曲线不同。原归档注明，图 3(a)、4(a) 标注的迁移时间为 35 µs，作者用场景 1 数据重绘得到 29 µs。

共用配色、标记和填充由 [styles.py](../scripts/common/styles.py) 管理，字体和线宽见 [paper.mplstyle](../scripts/common/paper.mplstyle)，图例、对齐和 PDF 导出见 [plotting.py](../scripts/common/plotting.py)。
