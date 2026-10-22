# ARCHITECTURE

本文记录**已实现**的数据结构与保存权威边界，以及后续 marimo 接入的位置。未实现部分在 [STATUS.md](STATUS.md) 中列明。

## 1. 权威数据边界（最重要的一条）

```
notebook.md                正文、代码内容、块显示顺序  ← 唯一权威
assets/
  ink/      <sha256>.json  笔迹原稿（结构化原始数据）
  diagrams/ <sha256>.json  图形对象与关系
  images/   <sha256>.<ext>
  books/    <sha256>.<ext>
  other/
.mathnb/
  project.json              项目 ID、附件登记、设置、revision、正文摘要
  snapshots/r<NNNNNN>/      正文权威的历史副本
  runtime/                  预留（运行态，非权威）
```

- `notebook.md` 是正文与顺序的唯一权威；`project.json` **不再保存**另一份可变的正文或块顺序，二者不可能互相覆盖。
- 手写/图形原稿放 sidecar；正文通过块标记里的 `ref=` 引用对应版本；SVG/PNG 预览仅为 Obsidian/普通 Markdown 阅读的回退，不作为权威。

## 2. 块模型（`mathnb/model.py`）

`Block`：`id`（身份，持久化后不再变化）、`type`、`body`（text/code 权威内容）、`kind`（text 的语义标注）、`title`、`ref`（sidecar 相对路径）、`attrs`（扩展属性，无损保留）、`raw`（未知块原样保留）。

`Document`：有序块列表 = 显示顺序。移动/重排只改顺序，不改 ID。不变量由 `validate()` 保证：ID 唯一。

## 3. Markdown 线格式（`mathnb/markdown.py`）

块用不可见 HTML 注释标记，普通 Markdown 阅读器可读正文：

```markdown
<!-- mathnb:block id=<32hex> type=text kind=theorem title="定理 1" -->

...正文，可含行内 $...$...

<!-- mathnb:block id=<32hex> type=ink ref=assets/ink/<sha256>.json -->
```

- 已知块无损往返：`decode(encode(doc)) == doc`。
- 未知块（未来/其他客户端引入的新类型）按原始标记行 + 正文行逐行保留，重编码原样写回，不静默丢弃。
- 首个标记前的内容按隐式纯文本块处理（首次打开手写 Markdown 时赋新 ID）。

## 4. 保存机制（`mathnb/storage.py`）

1. **资产先落盘**：笔迹/图形序列化为 JSON，按内容 sha256 命名写入 `assets/`，幂等、不可变。
2. **正文后提交**：`notebook.md` 经临时文件 + `fsync` + `os.replace` 原子写入。
3. **元数据最后**：`project.json` 原子写入 `revision += 1` 与正文内容摘要。
4. 崩溃只会留下孤立资产（`list_orphan_assets` 可发现、可恢复），正文不会指向尚未写入的数据。

**冲突检测**：`save(..., base_revision=n)` 时若磁盘 revision 已前进，抛 `RevisionConflict`，旧客户端不得无提示覆盖新版本；没有成功落盘绝不显示“已保存”。

## 5. 文档与运行时的关系

- 文档（`Document`）是内容与顺序的权威；只有 `code` 块的内容与显式计算参数会被投影到 marimo 运行时。
- 正文/手写/图形修改默认只影响文档，不触发代码执行。
- 代码依赖图交给 marimo 的 Python 依赖分析；文档引用图（定义/定理/公式/教材间引用）是独立概念，不自动推断证明正确性。

## 6. 与 marimo 的接入位置（规划，尚未接线）

| 层 | 上游入口 | 接入方式 |
| --- | --- | --- |
| 后端序列化/存储 | `marimo/_session/notebook/serializer.py`、`storage.py`、`file_manager.py` | 增补 sidecar 读写；`mathnb` 包作为适配边界 |
| Markdown 转换 | `marimo/_convert/markdown/` | 保留原有 .md 路径，扩展块标记解析 |
| Schema | `marimo/_schemas/notebook.py`、`serialization.py` | 区分完整数学文档 schema 与代码运行时 IR |
| 前端单元模型 | `frontend/src/core/cells/types.ts`、`cells.ts` | 在代码单元之上建数学文档层，保留执行结构 |
| 文档事务 | `frontend/src/core/cells/document-changes.ts` | 扩展非代码内容、稳定 ID、顺序、revision |
| 编辑器/布局 | `frontend/src/components/editor/` | 调度文字/笔迹/图形/代码编辑器 |
| 协同 | `marimo/_server/rtc/doc.py`、`frontend/src/core/rtc/` | P2 扩展笔迹/图形操作 |

> 上游入口以 `rg` 实际定位为准，可能随版本变化；不存在时找等价入口，不建同名空文件冒充接入。

## 7. 同步方案（P2 规划）

复用 marimo 现有文档事务 / Loro 路径，扩展笔迹/图形为对象/操作级同步（稳定 ID、操作归属、去重）。滚动/缩放/选区/笔工具不跨设备共享。执行所有权：同文档单一受控计算会话。
