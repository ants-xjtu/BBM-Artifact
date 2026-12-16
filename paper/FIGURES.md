# 实验图与绘图脚本索引

按当前 USENIX 稿的图号和页码排列。点击面板字母可打开论文原图。最后一列列出绘制各面板的场景和入口。

| 图号 | 页码 | 内容 | 论文面板 | 场景入口 |
| --- | --- | --- | --- | --- |
| 2 | 3 | HBM 与 Jericho 的带宽演进 | [PDF](figures/fig2.pdf) | 仅供参考 |
| 3 | 4 | 场景 1 · DT 的缓存占用与 DRAM 吞吐率 | [(a)](figures/fig3a.pdf) · [(b)](figures/fig3b.pdf) | [`pathological`](../scripts/fpga/pathological/plot.py) |
| 4 | 4 | 场景 1 · 仅两个队列进入 DRAM 时的占用与吞吐率 | [(a)](figures/fig4a.pdf) · [(b)](figures/fig4b.pdf) | [`pathological`](../scripts/fpga/pathological/plot.py) |
| 5 | 5 | 场景 2 · 三种流量放置策略的占用与累计丢包 | [(a)](figures/fig5a.pdf) · [(b)](figures/fig5b.pdf) · [(c)](figures/fig5c.pdf) · [(d)](figures/fig5d.pdf) | [`differentiation`](../scripts/fpga/differentiation/plot.py) |
| 6 | 5 | 场景 3 · 四种带宽分配方式下的缓存占用 | [(a)](figures/fig6a.pdf) · [(b)](figures/fig6b.pdf) · [(c)](figures/fig6c.pdf) · [(d)](figures/fig6d.pdf) | [`granularity`](../scripts/fpga/granularity/plot.py) |
| 7 | 6 | 场景 4 · 被动和主动使用 DRAM 时的缓存占用 | [(a)](figures/fig7a.pdf) · [(b)](figures/fig7b.pdf) | [`reactive`](../scripts/fpga/reactive/plot.py) |
| 10 | 10 | 场景 1 · BBM 的缓存占用与 DRAM 读写带宽 | [(a)](figures/fig10a.pdf) · [(b)](figures/fig10b.pdf) | [`pathological`](../scripts/fpga/pathological/plot.py) |
| 11 | 10 | 场景 2 · BBM 的逐队列 DRAM 占用与写带宽分配 | [(a)](figures/fig11a.pdf) · [(b)](figures/fig11b.pdf) | [`differentiation`](../scripts/fpga/differentiation/plot.py) |
| 12 | 10 | 场景 3 · BBM 的总占用与逐流 DRAM 写带宽估算 | [(a)](figures/fig12a.pdf) · [(b)](figures/fig12b.pdf) | [`granularity`](../scripts/fpga/granularity/plot.py) |
| 13 | 10 | 场景 4 · BBM 主动使用 DRAM 时的占用与读写带宽 | [(a)](figures/fig13a.pdf) · [(b)](figures/fig13b.pdf) | [`reactive`](../scripts/fpga/reactive/plot.py) |
| 14 | 11 | 骨干网 · MAWI 与 SNDlib 负载下的丢包率 | [(a)](figures/fig14a.pdf) · [(b)](figures/fig14b.pdf) | [`mawi-trace`](../scripts/ns3/backbone/plot.py)、[`sndlib`](../scripts/ns3/backbone/plot.py) |
| 15 | 11 | AllToAllv · 64 台服务器的平均和最大归一化 CCT | [(a)](figures/fig15a.pdf) · [(b)](figures/fig15b.pdf) | [`leaf-spine-ai`](../scripts/ns3/leaf_spine_ai/plot.py) |
| 16 | 12 | AllToAllv · 64 台服务器的平均和最差交换机丢包率 | [(a)](figures/fig16a.pdf) · [(b)](figures/fig16b.pdf) | [`leaf-spine-ai`](../scripts/ns3/leaf_spine_ai/plot.py) |
| 17 | 12 | 组件消融 · MAWI 与 SNDlib 负载下的丢包率 | [(a)](figures/fig17a.pdf) · [(b)](figures/fig17b.pdf) | [`mawi-trace`](../scripts/ns3/backbone/plot.py)、[`sndlib`](../scripts/ns3/backbone/plot.py) |
| 24 | 21 | 场景 2 · BBM 的 FPGA 与 ns-3 占用、读写带宽对照 | [(a)](figures/fig24a.pdf) · [(b)](figures/fig24b.pdf) · [(c)](figures/fig24c.pdf) · [(d)](figures/fig24d.pdf) | [`crosscheck`](../scripts/crosscheck/plot.py) |
| 25 | 21 | 场景 2 · DT 的 FPGA 与 ns-3 占用、读写带宽对照 | [(a)](figures/fig25a.pdf) · [(b)](figures/fig25b.pdf) · [(c)](figures/fig25c.pdf) · [(d)](figures/fig25d.pdf) | [`crosscheck`](../scripts/crosscheck/plot.py) |
| 26 | 21 | 原始 Themis · 平均和最差端口的片上出队命中率 | [(a)](figures/fig26a.pdf) · [(b)](figures/fig26b.pdf) | [`sndlib`](../scripts/ns3/backbone/plot.py)、[`mawi-trace`](../scripts/ns3/backbone/plot.py) |
| 27 | 22 | Themis 参数扫描 · SNDlib 丢包率 | [(a)](figures/fig27a.pdf) · [(b)](figures/fig27b.pdf) · [(c)](figures/fig27c.pdf) · [(d)](figures/fig27d.pdf) | [`sndlib`](../scripts/ns3/backbone/plot.py) |
| 28 | 22 | Themis 参数扫描 · MAWI 丢包率 | [(a)](figures/fig28a.pdf) · [(b)](figures/fig28b.pdf) · [(c)](figures/fig28c.pdf) · [(d)](figures/fig28d.pdf) | [`mawi-trace`](../scripts/ns3/backbone/plot.py) |
| 29 | 22 | Themis 参数扫描 · AllToAllv 最大归一化 CCT | [(a)](figures/fig29a.pdf) · [(b)](figures/fig29b.pdf) · [(c)](figures/fig29c.pdf) · [(d)](figures/fig29d.pdf) | [`leaf-spine-ai`](../scripts/ns3/leaf_spine_ai/plot.py) |
| 30 | 22 | 原始与选定参数 Themis · 最差端口的片上出队命中率 | [(a)](figures/fig30a.pdf) · [(b)](figures/fig30b.pdf) | [`sndlib`](../scripts/ns3/backbone/plot.py)、[`mawi-trace`](../scripts/ns3/backbone/plot.py) |
| 31 | 23 | 四个硬件场景 · 归一化队列发送率和平均端口利用率 | [(a)](figures/fig31a.pdf) · [(b)](figures/fig31b.pdf) · [(c)](figures/fig31c.pdf) · [(d)](figures/fig31d.pdf) | [`pathological`](../scripts/fpga/pathological/plot.py)、[`differentiation`](../scripts/fpga/differentiation/plot.py)、[`granularity`](../scripts/fpga/granularity/plot.py)、[`reactive`](../scripts/fpga/reactive/plot.py) |
| 32 | 24 | 场景 1 · BBM 各队列的 SRAM 与 DRAM 占用 | [(a)](figures/fig32a.pdf) · [(b)](figures/fig32b.pdf) | [`pathological`](../scripts/fpga/pathological/plot.py) |
| 33 | 24 | 场景 2 · BBM 两个流各自的 SRAM 与 DRAM 占用 | [(a)](figures/fig33a.pdf) · [(b)](figures/fig33b.pdf) | [`differentiation`](../scripts/fpga/differentiation/plot.py) |
| 34 | 24 | 场景 3 · BBM 三个队列的 SRAM 与 DRAM 占用 | [(a)](figures/fig34a.pdf) · [(b)](figures/fig34b.pdf) | [`granularity`](../scripts/fpga/granularity/plot.py) |
