# ADR-003：代码投影适配器（mathnb → marimo）

状态：已接受

## 决策

marimo 只认可可执行 cell，因此数学文档**不作为整体交给 marimo**，而通过**投影**驱动执行：

- 只有文档的 `code` 块被一一映射到 marimo 的 `NotebookSerializationV1`（`CellDef` 列表）；`text`/`ink`/`diagram`/`reference`/`image` 块留在 sidecar，从不进入 marimo。
- 稳定身份通过 **cell 名映射** 维持：marimo 的序列化 IR 在 md 往返中不携带稳定 cell id，唯一持久身份是 cell `name`，故从 block id 派生可逆 cell 名 `mb_<block_id>`（字母前缀 → 合法标识符、且永不为 `_`/`__` 内部名）。
- 执行经 `load_notebook_ir(ir) → InternalApp → AppScriptRunner.run()` 完成；输出按 block id 回写，异常经 traceback 中 `__marimo__cell_<cell_id>_` 归因到失败 block。

适配器单独成包 `mathnb_marimo/`（依赖 marimo），`mathnb/` 核心保持零第三方依赖、不依赖 marimo。

## 为什么

1. **「文档 ≠ Python 程序」是硬约束**：执行投影只取代码块，正文/手写/图形与运行时彻底解耦，满足「不依赖 Python 内核也能编辑与保存」。
2. **marimo 的序列化 IR 没有跨往返的稳定 cell id**（勘察 0.25.2 源码确认：md↔IR 经 `name` 属性往返，`CellDef` 无 id 字段），cell 名是唯一可用且无损的持久身份载体。
3. **执行输出是运行时态**：marimo 把输出存在 `CellOutputList`（运行时），不在序列化 IR 里，因此输出回写与 IR 投影是两个独立关切，分别由 `execution.py` 与 `projection.py` 承担。

## 被否决的替代

- **直接把数学文档编码成 marimo `.py`/`.md` 并交给 marimo 编辑保存**：文档被建模为代码，破坏块模型与 sidecar 权威，正文与执行耦合过紧。
- **用块 ID 直接当 cell 名而不加前缀**：32 hex 可能以数字开头，不是合法 Python 标识符，且可能撞上 marimo 内部名语义。
- **在 `mathnb` 核心内 import marimo**：破坏核心包「纯 stdlib、可独立测试」的边界，改为独立 `mathnb_marimo` 包。

## 后果

- `mathnb` 核心与 marimo 保持清晰边界；升级 marimo 只需重验 `_schemas/serialization.py`、`_ast/load.py`、`_runtime/app/script_runner.py` 三个入口的接口。
- 输出持久化仍需后续：把 `ExecutionResult` 写入 sidecar 的 `runtime/` 运行态（非权威），正文 Markdown 不保存输出。
- 单次失败会中止整次执行（marimo script runner 不暴露部分输出）；`ExecutionResult` 用「缺席即未知」语义如实表达，不伪造「已执行返回 None」。
