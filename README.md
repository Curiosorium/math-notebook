# Math Notebook

一个以 **Markdown 文档和原始资产**为本体的个人数学笔记本工作台。正文与 LaTeX、
手写、可编辑图形、Python 计算、PDF/EPUB 教材引用可放在同一份文档中。
Python 只是按需计算引擎：关闭计算后仍能编辑和保存正文、笔迹、图形与引用。

当前提供两个入口：

- **文档工作台（建议使用）**：`mathnb_web/` + `web/`，存储与计算解耦，按需使用 marimo 执行代码。
- **marimo fork（保留开发基线）**：`upstream/` + 已入库补丁，展示/编辑正文与代码；原有 marimo 会话保存约束仍在。

本项目仍在开发。已实现和已验证的能力见 [docs/STATUS.md](docs/STATUS.md)；
GitHub 库选择及许可见 [docs/LIBRARIES.md](docs/LIBRARIES.md)。

## 已实现

- 六类稳定 ID 块：正文、代码、手写、图形、教材引用、图片；新增、删除和重排。
- Markdown/GFM 和本地 KaTeX 公式；正文不是 `mo.md(...)` 或 Python 程序。
- Pointer Events 手写、压感/无压感回退、整笔擦除、套索与选中删除；原始点/时间/压感存 JSON。
- 图形的点、线、箭头（可绑定节点并跟随移动）、自由曲线、文字及 LaTeX 标签；选择、移动和删除对象。
- PDF.js 页码/文字选择、epub.js 章节/CFI 阅读位置、引用摘录；仅处理用户主动选择的文件。
- 图片导入；完整项目 ZIP 备份，离线 HTML 导出，浏览器打印/PDF。
- 不依赖内核的保存、内容寻址资产、原子替换、revision + 正文摘要冲突检查、版本快照/恢复。
- 多客户端定时同步与基于历史快照的三方合并：独立块、独立笔迹和不重叠正文修改可合并；重叠修改保留草稿并提示冲突。**不是 CRDT 协议。**
- 点击运行时启动一次 marimo worker；结果按块归因，执行结束退出，超时终止；同一项目只接受一个计算。
- 本地优先、无 AI 密钥也可使用；不自动发布公网或扫描私人文件。

## 快速开始

需要 Python >=3.10（建议 3.12）、Node >=22.12（建议 24）和 npm。
Linux/macOS 可直接运行；Windows 可通过 Docker/WSL 使用。

```bash
cd math-notebook
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-workbench.txt
bash scripts/build_workbench.sh

# 用独立样本副本开始，不改写仓库里的样本
mkdir -p /tmp/math-notebook-demo
cp -R mathnb/samples/sample_b /tmp/math-notebook-demo/my-notebook
MATHNB_PYTHON="$PWD/.venv/bin/python" bash scripts/start_workbench.sh /tmp/math-notebook-demo/my-notebook
```

默认监听回环地址的 **2730 端口**。在本地浏览器打开该端口即可；云 onboarding 界面不提供 loopback 预览链接。
在当前 Codex 云机器中，脚本会复用 `/workspace/.venvs/math-notebook/bin/python`。
目录内没有文档时会初始化空项目；数据保存在你指定的项目目录中。

只做笔记、不使用计算时，不必安装 marimo 或 SymPy：

```bash
MATHNB_PYTHON=python3 bash scripts/start_workbench.sh /tmp/math-notebook-demo/my-notebook --no-compute
```

按“保存文档”或 Ctrl/Cmd+S 写入磁盘；“运行 Python”仅在点击时执行代码。
PDF 页码、EPUB 位置、引用摘录也需要保存。关闭前未保存的内容会缓存为浏览器本机草稿；
这不是跨设备备份。发生冲突时先下载当前草稿，再载入最新版本并人工合并。

## 两个案例 demo

只体验 demo 时无需安装 Node 或构建 web 前端，在仓库根目录运行：

```bash
bash scripts/start_demo.sh
```

在自己的电脑浏览器打开脚本显示的 `/demo/` 入口，点击案例卡片即可。完整工作台的同名路由也可用：

- **Project Euler 第 1 题**：编辑 Python、真实 marimo 运行、边界测试与容斥交叉验证；可载入有缺陷实现观察反例。
- **几何拓扑手写证明**：原图入口、依据图片整理的可编辑转写、针对原稿的证明缺口审阅与完整论证；未接入自动 OCR 或通用 AI 批改。原图目前缺少可读取附件，页面明确提示并支持本地选图。

详见 [demo/README.md](demo/README.md)。全部开发进展、验证记录与未完成项集中在 [docs/PROGRESS.md](docs/PROGRESS.md)。

## 文件格式与备份

```
my-notebook/
  notebook.md            # 正文、代码、块顺序与稳定 ID 的权威
  assets/                # 内容寻址的原始笔迹、图形、图片与用户导入的教材
  .mathnb/project.json   # 元数据、设置、修订、附件登记
  .mathnb/snapshots/     # 历史正文和元数据快照
```

备份整个目录或使用“下载项目备份”。恢复时解压到一个新目录，再指向该目录启动。
HTML/PDF 是阅读导出，不应代替可编辑项目备份。
不要同时用旧 marimo fork 和新工作台编辑同一项目；它们的写入协议尚未统一。

## 验证与开发

```bash
# 核心（零第三方依赖）
(cd mathnb && python3 -m unittest discover -s tests -t .)

# 文档服务、真实 HTTP、冲突检查和按需执行
PYTHONPATH=mathnb:. .venv/bin/python -m unittest discover -s mathnb_web/tests -v

# marimo 适配器；fork 分发测试需先按 FRONTEND.md 准备 upstream
PYTHONPATH=upstream:mathnb:. .venv/bin/python -m unittest discover -s mathnb_marimo/tests -v

# 新工作台前端
(cd web && npm ci --ignore-scripts && npm test && npm run build)
```

浏览器验收、Docker、部署边界见 [docs/WORKBENCH.md](docs/WORKBENCH.md)。
marimo fork 的重建与旧入口见 [docs/FRONTEND.md](docs/FRONTEND.md)。

## 当前限制

尚无自动 CRDT 合并、独立离线同步协议、协同光标或 AI 辅助；未验证真实 iPad 硬件与 Apple Silicon 容器运行。
代码是用户主动执行的本地 Python，运行在服务器用户权限下，不是面向不可信访客的代码沙箱。
默认仅回环监听。Docker 的非回环容器监听必须配置服务端 `MATHNB_ACCESS_TOKEN`，且 Compose 默认只映射到本机回环端口。
