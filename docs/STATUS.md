# 实施状态（按 P0–P3）

> 只记录真实状态。✅ 已实现并验证 · 🧪 已实现待验证 · ⏳ 待实现

## P0：混合文档与可靠保存

| 项 | 状态 | 说明 / 验证 |
| --- | --- | --- |
| 空白文档 | ✅ | `ProjectStore.init()` 创建空项目，`load()` 容忍缺失 notebook |
| 文字与公式（Markdown + LaTeX 正文） | ✅ | text 块，行内 `$...$` / 独立 `$$...$$` 由渲染层处理 |
| 代码块真实执行 | ✅（后端） | `mathnb_marimo/execution.py` 经 marimo runner 真实执行；样本 A `sum(…)` 得 `233168`，含跨 cell 数据流与异常归因。浏览器端展示待做 |
| 可编辑手写区域 | 🧪 | 数据模型 + 序列化 + SVG 预览 + 套索已实现并测试；浏览器编辑器待做 |
| 块插入/移动 | ✅ | `insert/move/remove/reorder`，ID 稳定 |
| 统一保存读取 | ✅ | `Notebook.save/load` 往返，`test_roundtrip` 验证 |
| 导出备份 | 🧪 | 版本快照已实现；Markdown/HTML/PDF 导出待做 |
| 运行命令 + 最小样本 | ✅ 核心 / ⏳ marimo | `make_samples.py` 生成样本 A/B；marimo 启动命令待基线确认 |
| **P0 门槛**：混合笔记保存关闭重开，顺序/文字/代码/原始笔迹都在 | 🧪（数据层✅ / 执行✅ / 前端⏳） | `test_roundtrip` + 投影/执行测试均过；浏览器端「保存→关闭→重开」验证待前端接线 |

## P1：图形、引用与定制

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 基础图形对象 | ✅（模型） | 点/线/箭头/标签 + SVG，可编辑数据保存；浏览器编辑器待做 |
| PDF/EPUB 并排阅读 + 可跳转引用 | ⏳ | reference 块与书资产登记已就绪；PDF.js/epub.js 阅读器待做 |
| 文档内部引用 | ⏳ | 依赖稳定 ID，机制待做 |
| 版本恢复 | ✅（快照）/ 🧪（UI） | `snapshot()` |
| Markdown+附件 / HTML / PDF 导出 | ⏳ | |
| 界面设置 | ⏳ | project.json 已有 settings 字段 |

## P2：双设备与部署

| 项 | 状态 |
| --- | --- |
| 双端协同 / 断线重连 / 重启恢复 / 单一受控执行 | ⏳ |
| Apple Silicon Docker 镜像 / Compose / 数据持久化 | ⏳ |

## P3：可选 AI

| 项 | 状态 |
| --- | --- |
| 选区解释 / 手写转写 / 上下文预览 / 审阅后插入 | ⏳ |
| 无密钥完整可用 P0–P2 | 待 P0–P2 完成后验证 |

## 下一步（按依赖顺序）

1. ~~完成 marimo 基线~~ ✅：0.25.2 运行于 `.venv-marimo`（见 [BASELINE.md](BASELINE.md)）。
2. ~~源码勘察（`rg` 定位第 6 节入口）~~ ✅：源码 tarball 已解包至 `upstream/`；`_schemas/serialization.py`、`_ast/load.py`、`_runtime/app/script_runner.py`、`_convert/markdown/`、前端 `core/cells/` 已定位。
3. ~~后端投影 + 执行接线~~ ✅：`mathnb_marimo/`（`projection.py` + `execution.py` + `serializer.py`），61 测试通过（见 [ADR-003](adr/ADR-003-code-projection-adapter.md)）。
4. ~~后端序列化接线~~ ✅：`MathNotebookSerializer` + 分发谓词已实现并测试；fork 的 `get_notebook_serializer` 补丁点已文档化（见 [ARCHITECTURE.md](ARCHITECTURE.md) §7）。
5. 前端：文字/代码/笔迹/图形编辑器与块插入移动（fork `upstream/frontend`）。
6. 代码执行打通到浏览器，补 P0 门槛的浏览器端「保存→关闭→重开」验证。
7. 继续 P1（图形编辑器、PDF 阅读与引用、导出）。
