# 上游基线（marimo）

## 采用版本

| 项 | 值 |
| --- | --- |
| 运行时版本（PyPI 安装，已验证可运行） | **0.25.2** |
| 安装方式 | `python3 -m venv .venv-marimo && .venv-marimo/bin/pip install marimo` |
| Python 平台 | cp314 / macOS arm64（本机 Python 3.14.3，wheel 可用） |
| 上游 main 头 commit（源码定位参考） | `313e65110fe92196c78a59af9dc281110058cec3`（2026-10-22，经 GitHub API 查询） |
| 协同库 | `loro 1.16.2`（随 marimo 安装，确认上游走 Loro 路线） |

> 说明：`0.25.2` 是 PyPI 发布版，用于「跑通基线」与运行时验证；前端 fork 修改仍需源码，见「获取方式」一节。

## 运行命令（已验证）

```bash
cd /Users/pengyaoxuan/Downloads/python/math-notebook
.venv-marimo/bin/marimo edit --headless --no-token --host 127.0.0.1 --port 2718 --skip-update-check
```

验证结果：`GET /` → 200（编辑器 HTML），`GET /health` → 200，`GET /api/version` → `0.25.2`。

## 获取方式与源码

- **PyPI（运行时）**：`pip install marimo`（本地 venv，走国内镜像较快）。
- **源码（fork/修改前端所需）**：`git clone --depth 1 https://github.com/marimo-team/marimo.git upstream`，或下载 `https://github.com/marimo-team/marimo/archive/refs/heads/main.zip`。本环境到 github.com 传输较慢，源码落地后可经镜像/代理加速。

## 源码与入口（已就位）

- 源码 tarball 已解包至 `upstream/`（git 忽略，仅作 fork/勘察参考）。
- 后端入口已 `rg` 定位：`_schemas/serialization.py`（`NotebookSerializationV1`/`CellDef`）、`_ast/load.py`（`load_notebook_ir`）、`_runtime/app/script_runner.py`（`AppScriptRunner`）、`_convert/markdown/`（`.md`↔IR，flavor 插件化）、`_session/notebook/serializer.py`（`NotebookSerializer` 协议 + 扩展名分发）。
- 前端入口已定位：`frontend/src/core/cells/`（`cells.ts`、`document-changes.ts`、`ids.ts`、`cell.ts` 等）。

## 下一步

后端投影 + 执行已接入（`mathnb_marimo/`，见 [ADR-003](adr/ADR-003-code-projection-adapter.md)）。剩余：把 `mathnb` 的 sidecar 读写接入 marimo 的 serializer/storage 边界，以及 fork `upstream/frontend` 做前端编辑器。
