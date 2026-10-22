# math-notebook

基于 [marimo](https://github.com/marimo-team/marimo) 的个人数学笔记本工作台：在同一份文档里平等容纳 Markdown/LaTeX 正文、iPad 手写推导、可编辑图形、可执行代码，以及可回到原处的教材引用。

> **当前状态**：P0 的数据层（`mathnb`）与后端投影/执行适配器（`mathnb_marimo`）已实现并通过测试；marimo 前端接线是下一步。本 README 只描述已落地、可验证的内容，未完成部分见 [docs/STATUS.md](docs/STATUS.md)。

## 目录结构

```
math-notebook/
  mathnb/               # 核心文档模型 + sidecar 存储（纯标准库，零第三方依赖）
    mathnb/             # 源码包
    tests/              # unittest 测试套件（34 项）
    samples/            # 样本 A / B 及生成脚本
  mathnb_marimo/        # 后端适配器：mathnb 文档 → marimo 代码投影 + 真实执行 + 序列化
    tests/              # unittest 测试套件（27 项）
  upstream/             # marimo 官方源码（本地开发基线，git 忽略）
  docs/                 # ARCHITECTURE / STATUS / ADR
```

## 已实现的能力（P0 数据层 + 后端执行）

- **块模型**：`text / code / ink / diagram / reference / image` 六类块，稳定 ID 与显示顺序分离，未知块类型保留原样不丢弃。
- **语义标注**：定义 / 定理 / 引理 / 例子 / 证明作为 `text` 块的 `kind` 标注实现，不复刻编辑器。
- **原生手写数据模型**：结构化笔迹（指针坐标、时间、压感，无压感用明确回退值），稳定文档坐标，SVG 仅作预览；支持整笔增删、套索命中、包围盒。
- **可编辑图形模型**：点、自由曲线、线/箭头、公式标签，保存对象与关系并生成 SVG 预览。
- **sidecar 存储**：`notebook.md` 为正文权威 + 内容寻址 sidecar 资产 + `.mathnb/project.json`；临时文件 + fsync + 原子替换；revision/内容摘要冲突检测；版本快照；孤儿资产恢复；路径穿越防护。
- **Markdown 往返编解码**：不可见 HTML 注释标记，已知块无损往返（`decode(encode(doc)) == doc`），未知块逐行保留。
- **代码投影 + 真实执行**：`mathnb_marimo` 把 `code` 块投影到 marimo 的 `NotebookSerializationV1`（稳定 cell 名 `mb_<block_id>`），经 `AppScriptRunner` 真实执行并按 block 回写输出、归因异常（样本 A 实得 `233168`）。
- **marimo 序列化边界**：`MathNotebookSerializer` 实现 marimo 的 `NotebookSerializer` 协议，解析 mathnb md 投影代码块，保存时重读磁盘权威、只合并代码编辑、非代码块与 sidecar `ref=` 原样保留。

## 安装与运行（核心包）

需要 Python ≥ 3.10（标准库即可，无第三方依赖）。在 `mathnb/` 目录下：

```bash
cd mathnb
python3 -m unittest discover -s tests -t .     # 运行测试（34 项）
python3 samples/make_samples.py                 # 生成并校验样本 A/B
```

## 安装与运行（后端适配器 `mathnb_marimo`）

适配器依赖 marimo 运行时。先在仓库根目录建 venv 并安装 marimo，再运行适配器测试（同时可见 `mathnb` 核心包）：

```bash
cd math-notebook
python3 -m venv .venv-marimo && .venv-marimo/bin/pip install marimo
PYTHONPATH=mathnb:. .venv-marimo/bin/python -m unittest discover -s mathnb_marimo/tests -v
```

## 验证

```bash
cd mathnb && python3 -m unittest discover -s tests -t . -v   # 核心 34 项
# 适配器 27 项（含真实代码执行 + 序列化闭环）：
cd .. && PYTHONPATH=mathnb:. .venv-marimo/bin/python -m unittest discover -s mathnb_marimo/tests -v
```

覆盖：ID 稳定性、块增删移动重排、笔迹/图形序列化往返、Markdown 往返、保存—关闭—重开（P0 门槛）、保存冲突拒绝无提示覆盖、原子写、孤儿资产恢复、路径穿越防护，以及代码投影的稳定映射、真实执行（跨 cell 数据流）、异常归因。

## 样本

- `mathnb/samples/sample_a/` — 计算型：3 或 5 的倍数之和（Markdown 思路 + LaTeX + 可编辑手写草稿 + Python 代码）。
- `mathnb/samples/sample_b/` — 代数拓扑：带方向填充三角形（文字 + 顶点/边/箭头图 + 手写区 + SymPy 精确矩阵 + PDF 页引用，PDF 为合成占位页，不含私人数据）。

## 备份与恢复

数据全部在项目目录内：正文 `notebook.md`、原稿 `assets/`、元数据与快照 `.mathnb/`。备份整个项目目录即可；`.mathnb/snapshots/` 保存每次保存的正文权威副本。

---

更多细节：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/STATUS.md](docs/STATUS.md) · [docs/adr/](docs/adr/)
