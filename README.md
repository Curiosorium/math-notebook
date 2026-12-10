# Math Notebook

**Math Notebook** 是一个本地优先（local-first）的个人数学学习与研究工作台。它从 Markdown 数学笔记本发展而来，把课程规划、逐日学习、教材阅读、公式笔记、手写推导和按需 Python 计算组织在同一个项目空间中。

它不是把几个独立网页简单放在一起：产品目标是让一门课程的学习目标、当天阅读、Assignment、笔记和后续复习能够连续衔接。当前已经实现课程学院和三栏学习工作台的第一版；AI 教学与自动批改仍处于后续开发阶段。

> 项目仍在积极开发中。请区分“已实现”“可使用但有限制”和“计划中”的功能，不要把路线图当作已交付能力。

## 核心界面：三栏学习工作台

宽屏桌面采用三栏布局；较窄屏幕会将区域纵向排列。工作台顶部提供 AI 辅助学习、教材阅读和项目管理入口。

| 区域 | 当前能力 | 设计目标 |
| --- | --- | --- |
| **左栏：数学笔记** | Markdown 编辑、GFM、LaTeX/KaTeX 实时预览；独立笔记块保存 | 将定义、定理、证明、公式与个人思考持续积累为可检索的数学笔记 |
| **中栏：今日学习** | 选择课程和 Day；显示课程进度、知识点、教材阅读与 Assignment；复用手写画布 | 把当天教学内容、阅读任务和作业集中在一个学习现场 |
| **右栏：AI 助教与教材联动** | 显示当前课程/Day 上下文；复用 PDF/EPUB 阅读器；教材选中文字可传递到助教上下文 | 后续接入理解课程、笔记、作业和教材选区的上下文 AI |

### 当前边界

- 右侧 AI 助教目前是**上下文界面与交互预留**，尚未连接模型服务；发送按钮保持禁用，不会伪造回答。
- 教材选区可以进入当前助教上下文，并保存在关联引用块中；AI 划词解释、章节导读和证明讲解尚未接入。
- 手写画布复用现有 InkEditor，笔迹保存在当前文档资产中；逐题独立提交版本、自动保存和 AI 批改尚未实现。
- 工作台笔记使用专用 Markdown 块，不覆盖文档中已有的普通正文块。
- 当前课程与手写作业画布尚未形成完整的“每个 Day 独立提交记录”模型。

## 课程学院与每日课堂

课程学院用于建立长期学习项目，例如数学竞赛备考、课程自学或专题研究。

当前支持：

- 创建课程/竞赛项目，维护学习目标、当前水平、目标日期、每周投入时间和推荐书目。
- 为课程添加逐日学习单元（Day），记录标题、知识点、教材阅读、Assignment 和状态。
- 查看课程列表与每日单元进度；更新课程和 Day 状态。
- 导入考纲文本，保留原始来源并生成可审阅的大纲解析结果。
- 导入可提取文字的 PDF 考纲；原始 PDF 与提取文本会保留在课程资料中。
- 课程资料采用 Markdown 文件存储，可以用 Obsidian 等 Markdown 编辑器查看。

课程数据保存在启动时指定的项目目录中：

```text
<project>/
  .mathnb/
    academy/
      courses/
        <course-id>/
          course.md
          daily/
            day-001-<day-id>.md
            day-002-<day-id>.md
```

考纲解析是确定性文本解析，不会调用 LLM，也不会自动补造缺失的知识点；导入结果需要由用户检查和确认。

**限制：** 扫描版/图片型 PDF 的 OCR 尚未实现；当前 PDF 导入依赖可选择、可提取的文字层。AI 自动生成教学大纲、教材章节与页码自动匹配、课程日历视图仍在规划中。

“每日课堂”可读取课程学院中的 Day，显示学习目标、阅读、Assignment，并保存当天的学习记录、更新学习状态。学习工作台中也可以直接查看所选课程的当日内容。

## 原有数学文档工作台

课程学习之外，Math Notebook 仍然保留原有的通用数学笔记本能力。

### 文档与内容块

- Markdown/GFM 正文与本地 KaTeX 数学公式。
- 稳定 ID 内容块：正文、Python 代码、手写、图形、教材引用和图片。
- 内容块可新增、删除、重排；未知块会保留。
- 手写支持 Pointer Events、压感/无压感回退、整笔擦除、套索与选中删除；原始笔迹点、时间和压感存储为 JSON。
- 图形支持点、线、箭头、自由曲线、文字与 LaTeX 标签；支持选择、移动、编辑和节点绑定。
- PDF.js 阅读 PDF；epub.js 阅读 EPUB；保存页码/章节位置与引用摘录。
- 图片导入、项目 ZIP 备份、离线 HTML 导出和浏览器打印/PDF。

### Markdown 是文档权威

正文、代码块顺序与稳定 ID 以 `notebook.md` 为权威；手写、图形、图片和教材等原始资产放在 `assets/`，项目设置、元数据和历史放在 `.mathnb/`。

Python 不是文档存储容器。即使关闭计算，新的文档工作台仍可编辑、保存和重新打开正文、笔迹、图形与引用。

### 按需 Python 计算

- 只有用户显式点击运行时才会启动 marimo worker。
- 执行结束后 worker 退出；代码块输出按块归因。
- 单个项目同一时间只允许一个计算；有超时和输出大小限制。
- `--no-compute` 模式仍可编辑和保存文档，但不能运行 Python。
- 代码在本地服务进程用户权限下执行，**不是面向不可信用户的安全沙箱**。只运行自己信任的代码。

### 保存、冲突与恢复

- 原子保存、revision 与正文摘要冲突检查、版本快照和恢复。
- 多客户端定时同步；部分不重叠修改可基于历史快照进行三方合并。
- 冲突时保留草稿并提示，不把重叠编辑静默覆盖。
- 这不是 CRDT 实时协作协议；没有协同光标或完整离线增量同步。

## 技术架构

| 层 | 技术 / 职责 |
| --- | --- |
| 前端 | React 19、TypeScript、Vite |
| 数学内容 | Markdown、remark-gfm、remark-math、KaTeX |
| 手写 | Pointer Events、perfect-freehand |
| 教材阅读 | PDF.js、epub.js |
| 本地服务 | Python 标准库 HTTP 服务 |
| 课程资料 | Markdown 文件与 JSON frontmatter 元数据 |
| 文档与资产 | `notebook.md`、内容寻址原始资产、`.mathnb/` 元数据与快照 |
| 计算 | 按需启动 marimo worker；SymPy 用于数学计算环境 |

应用包含两个入口/开发基线：

- **文档工作台（推荐）**：`mathnb_web/` + `web/`。文档读写与计算解耦，支持无计算保存。
- **marimo fork（保留开发基线）**：`upstream/` 与可重放补丁。用于维护 marimo 集成；不要同时用旧 fork 和新工作台编辑同一项目。

## 快速开始

### 环境要求

- Python 3.10+（建议 Python 3.12）
- Node.js 22.12+（建议 Node.js 24）
- npm
- macOS / Linux；Windows 可通过 WSL 使用

### 安装与启动

在仓库根目录执行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-workbench.txt

# 构建前端
bash scripts/build_workbench.sh

# 创建一个独立的学习项目目录
mkdir -p ~/MathWorkbench

# 启动本地工作台
MATHNB_PYTHON="$PWD/.venv/bin/python" \
  bash scripts/start_workbench.sh ~/MathWorkbench
```

默认监听本机回环地址的 **2730 端口**。在同一台电脑的浏览器打开：

```text
http://127.0.0.1:2730/
```

保持终端运行；按 Ctrl+C 停止服务。课程和文档数据保存在你传给启动脚本的项目目录中。

### 关闭 Python 计算

如果只想编辑数学笔记、不运行代码，可以使用：

```bash
MATHNB_PYTHON=python3 \
  bash scripts/start_workbench.sh ~/MathWorkbench --no-compute
```

文档服务本身使用 Python 标准库；考纲 PDF 导入还需要 `pypdf`。不启用计算时不需要 marimo/SymPy 执行环境。

### 访问口令与网络边界

默认只监听 `127.0.0.1`。如果明确需要在受信任的局域网环境访问，非回环监听必须设置访问口令：

```bash
MATHNB_ACCESS_TOKEN='请替换为你自己生成的长随机口令' \
  MATHNB_PYTHON="$PWD/.venv/bin/python" \
  bash scripts/start_workbench.sh ~/MathWorkbench --host 0.0.0.0
```

不要把服务直接暴露到公网。远程访问需要由你自行配置可信入口、TLS 和额外访问控制；当前项目不是多租户云服务。

## 两个交互式数学 Demo

只体验 demo 时，无需构建 Node 前端：

```bash
bash scripts/start_demo.sh
```

脚本会准备 Python 虚拟环境并检查锁定的 marimo/SymPy 版本，启动前执行一次真实计算检查。默认在本机打开：

```text
http://127.0.0.1:2735/demo/
```

包含：

- **Project Euler**：编辑 Python、真实 marimo 运行、边界测试与容斥交叉验证。
- **Geometry & Topology**：手写证明转写、模 2 计算和针对特定原稿的证明审阅。

几何 demo 的证明反馈针对预置原稿，不是通用 AI 证明批改；原始图片未随仓库提供时，页面会明确提示并允许本地选图。

详见 [demo/README.md](demo/README.md)。

## 开发与测试

```bash
# 核心文档/存储测试
(cd mathnb && python3 -m unittest discover -s tests -t .)

# 文档服务、Academy 与 HTTP 测试
PYTHONPATH=mathnb:. .venv/bin/python -m unittest discover -s mathnb_web/tests -v

# marimo 适配器测试
PYTHONPATH=upstream:mathnb:. .venv/bin/python -m unittest discover -s mathnb_marimo/tests -v

# 前端测试与生产构建
(cd web && npm ci --ignore-scripts && npm test && npm run build)
```

浏览器验收、Docker、部署边界与架构细节见：

- [文档工作台使用与验证](docs/WORKBENCH.md)
- [当前实现状态](docs/STATUS.md)
- [产品路线图](docs/PRODUCT_ROADMAP.md)
- [开发进展汇总](docs/PROGRESS.md)
- [依赖与许可证说明](docs/LIBRARIES.md)
- [marimo fork 开发说明](docs/FRONTEND.md)

## 当前开发状态

**已实现：** 原有 Markdown 数学文档工作台、手写与图形编辑、PDF/EPUB 阅读、按需 Python 计算、项目备份与恢复；课程学院、考纲文本/可选中文字 PDF 导入、逐日课程数据；三栏学习工作台首版。

**部分实现 / 有明确边界：** 工作台手写画布与当前文档资产保存；教材选区进入助教上下文；多客户端基于快照的保守合并；PDF 只支持可提取文字的考纲。

**尚未实现：** AI 助教模型调用、AI 教材导读/划词解释、自动生成逐日教学大纲、扫描版 PDF OCR、手写 OCR、独立 Assignment 提交版本、自动批改、错题复习队列、CRDT 实时协作。

## 项目原则

1. **本地优先：** 用户的学习资料保存在指定项目目录，Markdown 与原始资产可被常见工具读取。
2. **明确授权：** 不自动扫描私人文件，不自动发布公网；AI 能力接入后也应只使用用户授权的上下文。
3. **原稿优先：** 不静默覆盖笔记、手写原稿或作业提交；批改和建议应作为独立结果保存。
4. **诚实呈现：** 规划中的功能明确标记为未实现，不以静态演示冒充真实计算、AI 或自动批改。
5. **逐步演进：** 在保留 Markdown、sidecar 资产和既有文档兼容性的前提下扩展学习功能。

## License

依赖许可与第三方组件信息见 [docs/LIBRARIES.md](docs/LIBRARIES.md)。请在分发前同时遵守各第三方依赖的许可要求。
