# BBM Artifact

按实验场景运行 ns-3、生成汇总表并重绘论文图。论文原图和面板对应关系见[图表索引](paper/FIGURES.md)。

## 快速重绘

在仓库根目录执行。建议使用 Python 3.12。绘图需要 LaTeX 和 dvipng，Ubuntu 可安装 `texlive-latex-extra`、`texlive-fonts-recommended`、`cm-super` 和 `dvipng`。仅使用归档数据时无需初始化 ns-3 子模块。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python plot.py --list
python plot.py ns3 --data-dir paper/data --output-dir figures/paper
```

最后一条命令生成 24 份 PDF，覆盖 9 张纯 ns-3 实验图。归档含交叉验证的仿真汇总，目前没有 FPGA 实测数据。FPGA 和交叉验证绘图需要另行提供硬件记录，详见[输入目录和字段](paper/README.md)。

## 运行实验

[run.py](run.py) 调用子模块的原生运行脚本，原始记录保留在 `ns3/results/`。每个场景结束后，由 `ns3/examples/hybrid-buffer/tools/` 的工具汇总，检查实验覆盖情况后将绘图 CSV 写入 `results/ns3/<场景>/`。硬件采集由 FPGA 实验环境完成。

子模块使用 SSH 地址，需有 ns-3 和 Ramulator 仓库的读取权限。构建需要 Bash、CMake、Make 和支持 C++20 的编译器，首次配置可能需要下载 Ramulator 依赖。各原生运行脚本会构建自己的目标。

```bash
git submodule update --init --recursive -- ns3
(cd ns3 && ./ns3 configure --enable-examples -d optimized --disable-werror)
python run.py --dry-run all
python run.py crosscheck -j 2
```

`crosscheck` 可独立运行 BBM 和 DT 两次仿真。重绘该场景还需硬件数据。重新运行实验可能复用或覆盖原生脚本已有的记录。已有完整原始记录时，可只重新汇总，无需编译或准备流量输入。

```bash
python run.py --process-only ns3 -j 4
python plot.py ns3
```

| 场景 | 全新仿真所需输入及参数 |
| --- | --- |
| `sndlib` | 在 `ns3/examples/hybrid-buffer/sndlib/directed-brain-1hour-over-375day/` 放置从 `demandMatrix_1min_20120901-0000_brain.xml` 开始的 720 份连续小时矩阵。使用实际文件或挂载目录，原生脚本校验 XML 的真实路径。 |
| `mawi-trace` | 在 `ns3/examples/hybrid-buffer/star-sim-backbone-tests/traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us/` 准备 `20%` 至 `90%`、步长 10% 的 8 组预生成 trace。运行时跳过 pcap 转换。 |
| `leaf-spine-ai` | 脚本生成 AllToAllV 流量，拓扑为 `8x16x8-400g`，每组 64 台主机，消息大小为 32、64、128、256 MB。 |
| `crosscheck` | 使用内置 `star-sim-motivation-02`，按 5 µs 汇总占用和带宽。 |

外部流量输入和仿真原始记录均未随仓库分发。准备好输入后可执行 `python run.py ns3 -j 4` 运行前三个场景，`python run.py all -j 4` 还会运行交叉验证。也可只传一个或多个场景名。完整实验需要数十 GB 空间，汇总期间还需临时空间。`-j` 控制实验及支持并行的汇总任务数，默认值为 4。

## 使用实际结果绘图

[plot.py](plot.py) 默认从 `results/` 读取，输出至 `figures/`。可选择单个场景、多个场景或场景组。图号只用于对应论文原图和命名输出。每次只读取指定的数据根目录，缺少输入时会报错。

```bash
python plot.py sndlib leaf-spine-ai
python plot.py mawi-trace --output-dir figures/mawi
python plot.py fpga
python plot.py crosscheck
python plot.py all
```

| 选项 | 绘图范围 |
| --- | --- |
| `ns3`（默认） | `sndlib`、`mawi-trace`、`leaf-spine-ai` |
| `fpga` | `pathological`、`differentiation`、`granularity`、`reactive` |
| `crosscheck` | 同时读取 `ns3/crosscheck` 和 `fpga/differentiation` |
| `all` | 以上全部场景，共 64 个面板 |

`results/` 只跟踪目录结构。归档的 CSV、原始 PDF 和新画的 PDF 分别位于 `paper/data/`、`paper/figures/` 和 `figures/`，互不覆盖。
