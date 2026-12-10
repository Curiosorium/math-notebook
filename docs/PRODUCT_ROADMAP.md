# Product Roadmap — Local-first Mathematics Workbench

本文件记录 Math Notebook 从数学文档编辑器演进为集成数学学习工作台的产品方向。它是开发路线，不代表尚未实现的功能已经可用。

## 产品原则

- 本地文件系统是核心学习资料的权威来源；数据库只做索引和可重建缓存。
- 教学讲义与用户自己的长期笔记分开保存。
- 每日学习单元连接教学目标、教材阅读、作业、提交、批改和复习。
- AI 只在用户授权的上下文范围内读取资料；未经确认不覆盖正式笔记和原始提交。
- 保留现有 Markdown、sidecar 资产、手写、图形、PDF/EPUB 与 marimo 计算能力。
- 优先保证单用户本机工作流，不先做云端多租户 LMS。

## 导航信息架构

1. Home — 今日任务、继续学习、当前本地项目概况。
2. Academy — 学科、课程/竞赛项目、考纲、书目、逐日大纲。
3. Classroom — 每日教学、教材阅读任务、作业和学习总结。
4. Notebook — 用户自己的数学笔记、证明、定义、公式和错题。
5. Laboratory — 内嵌 Python、数值实验、数学建模和结果归档。
6. Library — PDF/EPUB、论文、阅读位置、术语和摘录。
7. Review — 作业提交、批改、修订和复习计划。
8. Math Journal — 数学周报、研究来源、历史期刊和收藏。

AI Assistant 作为可呼出的上下文面板贯穿各模块，不是孤立的聊天入口。

## 阶段状态

### Phase 01 — Application Shell（当前进行）

已在分支 `workbench/phase-01-app-shell` 开始：
- 建立全局侧边导航与应用外壳。
- 建立 Editorial Academic 风格的首页和响应式布局。
- 首页读取当前项目文档块统计。
- 现有数学文档编辑器保留为 Notebook 入口。
- Academy、Laboratory、Library、Review、Math Journal 先以明确标注的规划占位页呈现，不伪装成已完成模块。

尚需验收：
- TypeScript 检查、Vitest、生产构建。
- 桌面与窄屏浏览器布局。
- 登录口令开启时首页状态及进入文档编辑器的流程。
- 现有编辑、保存、手写、图形、PDF/EPUB 和 Python 功能回归。

### Phase 02 — Local Workspace & Academy

- 设计本地工作区根目录与项目目录结构。
- 课程、考纲、书目和逐日学习单元使用 Markdown 文件保存。
- SQLite 仅作为可重建索引。
- 建立课程创建、AI 大纲草稿、人工审核、版本化和进度管理。
- 与 Obsidian 使用普通 Markdown、相对路径、LaTeX 和可选 wikilinks 兼容。

### Phase 03 — Classroom, Handwriting & Review

- 每日课堂固定为目标、核心知识、阅读、作业、提交、反馈和反思。
- 教学讲义与个人笔记分离。
- 手写作业画布支持分页、纸张模板、自动本地保存和不可变提交版本。
- AI 批改输出结构化反馈；不修改原始笔迹。
- 错题与知识点关联，形成复习队列。

### Phase 04 — Embedded Laboratory

- 首选复用现有 marimo worker。
- 在每日作业中嵌入 Python 单元、输出、图表和实验记录。
- 代码、运行输出、依赖环境和文字结论可一起提交。
- 加强执行隔离、超时、输出限制和工作区访问边界。

### Phase 05 — Library, AI Reading & Math Journal

- 教材阅读位置、书目元数据和引用可持久化。
- 选区术语解释、段落导读、证明拆解和公式解释。
- AI 导读必须区分教材原文与模型补充解释。
- 数学周报经过来源核验后保存为本地 Markdown，再按设置发送邮件。
- 发送使用唯一期刊 ID 和状态记录，支持失败重试且避免重复发送。

### Phase 06 — Integration & Reliability

- 全局搜索和反向关联。
- 文件监视、外部编辑检测、冲突副本。
- 工作区备份与恢复。
- iPad + Apple Pencil 真机验收。
- 离线能力、跨设备策略和可访问性测试。

## 当前实现边界

当前已有 React/TypeScript 文档编辑器、Python 文档服务、Markdown 与 sidecar 存储、手写与图形编辑、PDF/EPUB 阅读、按需 marimo 计算。当前尚无课程管理、AI 教学/导读/批改、独立笔记本架、真正的本地工作区选择器或数学周报生成系统。

## 当前分支变更

本阶段只建立应用外壳和信息架构，不删除现有数据模型、存储协议或编辑器组件。后续重构必须先添加回归测试，再逐步拆分组件；禁止以重写 UI 为由破坏现有 Markdown 和资产兼容性。
