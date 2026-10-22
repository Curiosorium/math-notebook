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

## 下一步

源码就位后：`rg` 定位 `frontend/src/core/cells/types.ts`、`document-changes.ts`、`marimo/_session/notebook/serializer.py`、`marimo/_convert/markdown/`、`marimo/_server/rtc/doc.py` 等入口，再把 `mathnb` 核心包接入序列化/存储边界。
