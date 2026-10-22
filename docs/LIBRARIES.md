# GitHub 库调查与采用记录

调查日期：2026-10-22。读取了以下官方仓库 README / 许可证，并核对 npm 包元数据。
GitHub API 请求被当前网络代理返回 403，因此没有把星数、最后提交时间或维护活跃度当作已核实事实。
没有把私人笔记或书籍上传给这些服务；所有文档渲染资源打包在本地。

| 官方仓库 | 许可/用途 | 当前决定 |
| --- | --- | --- |
| [perfect-freehand](https://github.com/steveruizok/perfect-freehand) | MIT，压感笔迹轮廓 | 采用 1.2.3，仅生成预览；原始点/时间/压感仍存现有 ink schema |
| [PDF.js](https://github.com/mozilla/pdf.js) | Apache-2.0，PDF 解析渲染 | 采用 pdfjs-dist 6.4.299，本地 worker；页码和摘录存引用块 |
| [epub.js](https://github.com/futurepress/epub.js) | BSD-2-Clause，EPUB 阅读 | 采用 0.3.93；禁用书籍脚本，保存 CFI；XML 解析器覆盖为已修复的 @xmldom/xmldom 0.9.12 |
| [react-markdown](https://github.com/remarkjs/react-markdown) | MIT，Markdown React 渲染 | 采用；默认不执行原始 HTML；GFM + math 插件 |
| [KaTeX](https://github.com/KaTeX/KaTeX) | MIT，LaTeX | 采用 0.18.7，本地字体；覆盖嵌套旧版依赖 |
| [React Flow / xyflow](https://github.com/xyflow/xyflow) | MIT，节点和边编辑 | 保留为复杂交换图候选；首版复用项目现有点/线/箭头 schema，不引入第二种权威格式 |
| [Excalidraw](https://github.com/excalidraw/excalidraw) | MIT，完整白板 | 保留为大画布候选；当前不把整个外部场景模型强加到已有 sidecar 格式 |
| [tldraw](https://github.com/tldraw/tldraw) | 当前官方 LICENSE.md 为 tldraw 自有许可 | 未引入，避免给部署增加许可前提 |
| [quiver](https://github.com/varkor/quiver) | MIT，专门的交换图编辑器，支持 tikz-cd/Typst 导出 | 已读取官方 README 和 LICENSE，作为下一步高级交换图关系/导出候选；尚未集成 |
| [Loro](https://github.com/loro-dev/loro) | MIT，JSON 协同数据结构 | 调研候选；与现有 marimo 上游方向一致。当前没有声称 CRDT 实时协同已实现 |
| [Yjs](https://github.com/yjs/yjs) | 协同候选 | 未引入，避免同时维护两套协同协议 |

构建锁定在 `web/package-lock.json`，用 `npm ci --ignore-scripts` 重现。
本次修复 npm audit 实际检出的 Vite/Vitest 和传递 XML/KaTeX 依赖问题；最终审核为 0 项已知漏洞。
此结果针对当前锁文件与当时的 npm 公告库，不代表所有第三方代码已经过人工安全审计。

`web/public/third-party-notices.txt` 包含安装的 production 依赖许可文本，构建后随本地工作台提供。
通过 `python3 scripts/collect_notices.py` 可从锁文件与安装包重新生成。

当前的协作方案使用标准库 difflib 和稳定 ID 做保守三方合并，避免给无计算文档服务增加 marimo 或 CRDT 运行依赖。重叠修改会明确要求人工处理，而非静默覆盖。
