# 文档工作台：使用、架构与验证

## 两个入口

新的 `mathnb_web.server` 是文档优先入口：使用现有 `mathnb` 和 `mathnb_marimo`，
不导入或启动计算内核来读取/编辑/保存文档。它不是另建一套文档权威。
现有 marimo fork 继续保留，作为 marimo 集成开发基线；新入口没有把资产塞进 Python cell。

- 文档接口：`GET/POST /api/document`，项目根由启动参数确定，不接受任意磁盘路径。
- 原始资产：`POST /api/upload`、`GET /api/asset`；仅支持 PDF/EPUB 和常见位图，不接受 SVG/HTML 上传。
- 恢复/备份：`GET /api/history`、`POST /api/restore`、`GET /api/backup`。
- 计算：`POST /api/run` 才创建一次 worker，只投影代码；30 秒超时，Linux 上 2 GiB 地址空间上限（macOS 不设该虚拟内存限制），按项目互斥。
- 跨线程/进程文档锁 + revision + 正文摘要检查；旧客户端或外部编辑器改动返回 409。
- 跨客户端每 3 秒检查版本；干净状态载入新版本。有本地编辑时保留草稿，保存时尝试按已知历史快照进行三方合并；重叠修改返回 409。
- 浏览器草稿存 localStorage，口令不存入草稿或文档。保存失败不显示为已保存。

## 常用操作

1. 底部添加正文、代码、手写、图形、教材引用或图片，用块上方箭头调整顺序。
2. 正文支持 Markdown/GFM、`$...$` / `$$...$$` 和语义类型；`[说明](#稳定块ID)` 可定位文档内块。
3. 手写支持笔、颜色、套索、整笔擦除及删除选中笔迹；无压感指针明确存 `p=1`。
4. 图形可添加点、线、箭头、自由曲线、文字/公式标签，再用“选择/移动”拖动对象。线/箭头端点距离点或标签 20 文档单位内时自动绑定；移动节点时连线跟随。选中标签后修改输入框，点击“更新所选标签”。拖动整条线解除绑定；删除节点保留连线当前位置和另一端绑定。
5. 教材块主动选择本地 PDF/EPUB；页码/CFI 与摘录保存在引用块 attrs 中。不要依赖阅读器当前画面代替保存。
6. Ctrl/Cmd+S 或“保存文档”写入；计算可以关闭，也可以在保存过程中独立运行。
7. 项目 ZIP 包用于可编辑备份和迁移；离线 HTML 内嵌图片/字体/公式，PDF 为浏览器打印输出。
   教材导出呈现引用和当前 PDF 页，不把整本教材作为 HTML 内嵌副本。
8. “版本记录”恢复历史正文时创建新修订，不删除后续资产；旧资产仍可恢复。

## 可重复浏览器测试

测试只使用独立样本副本和合成教材，不读取真实书籍。

```bash
bash scripts/build_workbench.sh
mkdir -p /tmp/mathnb-browser-check
cp -R mathnb/samples/sample_b /tmp/mathnb-browser-check/project
bash scripts/start_workbench.sh /tmp/mathnb-browser-check/project --no-compute --port 2732
# 另一个终端；此测试会编辑副本
node scripts/workbench_smoke.cjs http://127.0.0.1:2732
```

`CHROMIUM_PATH` 可指定系统 Chromium，默认 `/usr/bin/chromium`。
可选第三个参数传合成 EPUB 文件，用来测试章节导航与 CFI 重开；本轮实际执行了该验证。

## Docker

Dockerfile 使用 Node 24 构建静态前端，Python 3.12 非 root 用户运行服务。
使用可移植官方基础镜像，未写死 x86；实际构建/运行验收的架构需看下方记录。

```bash
docker build -t math-notebook:local .
# 在本地 shell 安全设置 MATHNB_ACCESS_TOKEN，不写入源码或镜像。
docker compose up --build
```

Compose 默认只映射本机 2730 端口，使用命名卷保存 `/data`。
不要将它直接当作公网代码执行服务。需要局域网/远程使用时，由你明确配置可信入口、TLS 与访问控制；本轮未发布公网。

企业代理构建可使用 Docker 预定义 HTTP_PROXY/HTTPS_PROXY build args。
如需代理根证书，用 BuildKit `--secret id=build_ca,src=<可信CA证书包>`；Dockerfile 只在构建期间挂载并使用该信任包，
不关闭 TLS/签名校验，不将代理凭据或私钥写进镜像。当前云环境的 Docker 构建另需将代理 hostname 解析传给 build 网络。

## 功能边界

“无内核保存”指新的文档工作台；原有 marimo fork 入口仍具有上游会话约束。
多客户端版本同步、基于快照的三方合并、离线编辑重连后合并已经实现；重叠编辑和不兼容移动仍要求人工处理。没有 CRDT 增量协议或协同光标。
图形在现有 schema 中增加可选 source/target 稳定 ID，支持点/标签绑定与导出时坐标解析，旧的绝对坐标图形保持兼容，尚没有高级自动布局或约束求解。
代码执行每次重建反应式图，保留单次请求内部的跨 cell 数据流，不保留跨次计算的隐藏内核变量。
iPad Pointer Events 路径已在 Chromium 验证；实体 iPad、Apple Pencil 和真实双设备网络仍需硬件验收。
AI 接口、手写识别、选区解释尚未接入，不要求提供任何 AI 密钥。

## 本轮实测结果

- 核心 37 项、marimo 适配器 39 项；新文档服务 26 项，覆盖无内核保存、真实执行、超时和多客户端合并。
- 前端类型检查/构建、8 项前端测试通过；锁文件 npm audit 为 0 项已知漏洞。
- 以 `python -S` 禁用 site-packages 启动服务，真实 Chromium 验证正文/公式、笔迹、图形、PDF 和 EPUB 的保存、关闭、重开。
- 新增真实指针交换图测试：创建两个标签及绑定箭头，移动/改名，保存重开和删除节点后保留连线；核心 SVG 导出跟随节点，HTTP 拒绝悬空或非法绑定。
- 两个独立浏览器上下文验证不同块合并、离线重连合并、重叠修改拒绝覆盖。
- 离线 HTML 在 Chromium 中解析后显示公式、零 HTTP 请求；管理策略禁止 file:// 导航，因此使用真实下载文件的内容在空白页面中完成该验证。
- Linux **amd64** Docker 镜像实际构建/运行：口令认证、uid 10001、计算 42、命名卷重启恢复和 Compose 配置检查通过。当前 buildx inspect 仅列出 amd64 变种，无 ARM 执行器，ARM/Apple Silicon 运行验收仍未完成。
- 测试脚本：`scripts/workbench_smoke.cjs`、`scripts/collaboration_smoke.cjs`、`scripts/diagram_smoke.cjs`、`scripts/test_container.py`。
- `python3 scripts/make_test_epub.py /tmp/unique-test-book.epub` 可生成不含私人内容的合成 EPUB，然后作为 workbench_smoke.cjs 的第三个参数。
- `python3 scripts/test_container.py --image math-notebook:local` 只创建并清理自身命名的临时容器/卷，测试口令仅在进程环境中生成，不写入仓库或输出日志。

交换图专项测试（同样只对独立样本执行，会新增并修改图形块）：

```bash
node scripts/diagram_smoke.cjs http://127.0.0.1:2732
```
