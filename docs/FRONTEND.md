# 可重建的 marimo fork 与阶段 A

本文保留旧 fork 入口及其阶段 A 验证记录。当前建议使用的新文档工作台见 [WORKBENCH.md](WORKBENCH.md)；无内核编辑和保存已在新入口实现。

基线：marimo **0.25.2**，Git commit `b0e402345e0a0c0731e745c8e1183ef0840804b2`。
`upstream/` 仍忽略，但所有 fork 修改保存在 `patches/marimo-0.25.2.patch`；
不再依赖原机器未提交的文件。补丁不包含上游依赖、构建输出或书籍。

## 安装和启动

云环境使用 Python 3.12、Node 24（上游要求 Node >=22.12）、Corepack，
以及上游锁定的 pnpm 10.34.5。当前无需第三方服务或密钥。

```bash
cd /workspace/math-notebook
python3 -m venv /workspace/.venvs/math-notebook
/workspace/.venvs/math-notebook/bin/python -m pip install 'marimo==0.25.2' 'sympy==1.14.0'
bash scripts/prepare_fork.sh
```

脚本会核对上游提交、检查并应用补丁、冻结安装依赖、生成 llm-info 数据、
运行类型检查并构建前端。已应用补丁时不会重复应用；不匹配或部分应用时会失败，
不会重置或覆盖已有工作。上游前端改动后，必须同步更新补丁文件。

建议始终用副本做编辑验证，避免改写追踪样本：

```bash
mkdir -p /workspace/math-notebook-smoke
cp -R mathnb/samples/sample_a /workspace/math-notebook-smoke/my_sample
MATHNB_PORT=2721 bash scripts/start_fork.sh /workspace/math-notebook-smoke/my_sample/notebook.md
```

仅绑定回环地址；未发布公网。进程需要在新任务中重新启动。不能直接使用 PyPI
`marimo edit` 代替脚本：它不包含 fork 分发与前端。

## 已实现的边界

- `mb_<32hex>` 表示代码，`mb_text_<32hex>` 表示正文；前端从 name 恢复块类型，
  不把 marimo 的运行时 CellId 当文档稳定 ID。
- 权威 Markdown 中的代码保持 fenced 格式，执行前剥离、保存时恢复，支持代码内含反引号。
- 正文作为 disabled JSON 字符串传输，前端独立渲染 Markdown/LaTeX；不使用 `mo.md`。
  正文可编辑、预览并沿原保存链路落盘，没有 run 按钮。
- 前端执行入口过滤非代码块；Python `execute()` 也只将代码投影交给执行加载器。
- 保存合并正文、代码和顺序，保持 ID、语义标注、sidecar 和未知块；
  对重复 ID、类型变更及无效正文 payload 拒绝保存。
- asset 块尚不投影；重排时保留其原有位置作为锚点，替换可见的正文/代码位置。
  这不等于已经实现手写、图形、引用编辑器。

## 验证

```bash
cd /workspace/math-notebook/mathnb
/workspace/.venvs/math-notebook/bin/python -m unittest discover -s tests -t .
cd ..
XDG_CONFIG_HOME=/workspace/.config XDG_STATE_HOME=/workspace/.local/state \
  PYTHONPATH=upstream:mathnb:. /workspace/.venvs/math-notebook/bin/python \
  -m unittest discover -s mathnb_marimo/tests -v
cd upstream
COREPACK_HOME=/workspace/.cache/corepack corepack pnpm --filter @marimo-team/frontend typecheck
COREPACK_HOME=/workspace/.cache/corepack corepack pnpm --filter @marimo-team/frontend exec vitest run --maxWorkers=4
```

真实浏览器检查（需要系统 Chromium；可通过 `CHROMIUM_PATH` 指定路径）：

```bash
# 上述 fork 服务器须已打开一份全新的 sample_a 副本；此测试会编辑该副本。
cd /workspace/math-notebook
node scripts/browser_smoke.cjs http://127.0.0.1:2721
```

检查正文 Markdown 和 KaTeX、真实输出 `233168`，修改正文和代码后保存、关闭页面、
重新打开，再执行出 `233169`。还需核对原始 sidecar 字节与块 ID；不以截图代替行为证据。

## 尚未完成

阶段 B–E（浏览器手写/图形/教材编辑器、PDF 导出、协同、Docker、可选 AI）不在本次阶段 A 中。
Python 核心的数据编辑和保存不依赖 marimo；正文前端渲染不依赖内核输出，
但当前 marimo 浏览器保存路径仍要求服务器会话连接。
**内核停止后的浏览器独立保存尚未接通，不能声称完整 P0 已完成。**
后续需将文档读写接口与计算会话解耦，再补浏览器端无内核验收。

## 本轮验证记录

- 核心：34/34；后端适配器：38/38。
- 样本 A 真实输出 233168；样本 B 的 SymPy 计算得到三维零列向量。
- 前端类型检查、生产构建、冻结重复安装均通过。
- 前端全量首次执行：503 文件通过，3 文件的 11 项因新增 blockType 字段导致旧期望不匹配；
  另有 12 项上游 expected-fail。逐项确认差异后只补充 blockType 期望；
  重跑全部受影响和新增测试，共 6 文件 / 167 项通过。未将首次全量运行描述为零失败。
- Chromium 验证 Markdown/KaTeX、执行、正文与代码编辑、保存、关闭与重开；
  并核对块 ID、顺序、资产引用和原始笔迹资产字节全部保留。
- 干净上游源码重放补丁后，18 个 fork 改动文件与当前工作副本逐字节一致。
