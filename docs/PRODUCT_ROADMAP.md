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

1. Home — 今日任务、继续学习、当前本地项目概况。\n2. Workbench — 三栏学习工作台：Markdown/LaTeX 笔记、今日课程与手写作业、上下文助教和教材联动。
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

**已在 `workbench/phase-02-academy` 开始实现：**
- Academy 课程服务将课程写入当前项目目录下的 `.mathnb/academy/courses/`。
- 每门课程有独立 `course.md`，每日学习单元有独立 Markdown 文件。
- 课程创建、读取、更新、归档 API 已加入，并沿用工作台访问认证。
- Academy 页面支持创建课程/竞赛项目、编辑学习目标与书目、维护大纲、添加逐日单元和更新状态。
- 考纲文本导入：原文按独立 Markdown 来源文件保存，结构化解析结果可预览并由用户确认后加入课程大纲；解析器不使用 LLM、不补造知识点，并保留来源行号。
- Classroom 页面读取逐日课程，呈现学习目标、教材阅读、Assignment 与个人学习记录；支持更新学习状态和保存记录。
- 归档不删除原始文件；课程与来源文件可在 Obsidian 中直接打开。
- 已添加服务层、HTTP 层、考纲解析器测试，并加入 GitHub Actions 前后端 CI。

**仍待完成：**
- OCR 扫描版 PDF 考纲识别（当前支持可选中文字的 PDF；扫描版需要先 OCR）。
- 用户可选择的独立工作区根目录（当前课程数据位于启动时指定的项目根目录内）。
- 文件监视与 Obsidian 外部编辑冲突处理。
- AI 大纲生成、教材 PDF/EPUB 章节与页码映射。
- 大纲版本审核、拖动排序与课程日历视图。

### Phase 03 — Classroom, Handwriting & Review

**已开始实现：**
- 每日课堂读取 Academy 的逐日学习单元，展示知识点、阅读、Assignment 和学习记录。
- 支持保存学习记录与更新学习日状态。

**仍待完成：**
- 手写作业画布支持分页、纸张模板、自动本地保存和不可变提交版本。
- 教学讲义与个人笔记分离。
- AI 批改输出结构化反馈；不修改原始笔迹。
- 错题与知识点关联，形成复习队列。

### Phase 04 — Handwriting Submission & Review\n\n- 手写作业支持分页、纸张模板、自动本地保存和不可变提交版本。\n- 教学讲义与个人笔记分离。\n- AI 批改输出结构化反馈；不修改原始笔迹。\n- 错题与知识点关联，形成复习队列。\n\n### Phase 05 — Embedded Laboratory

- 首选复用现有 marimo worker。
- 在每日作业中嵌入 Python 单元、输出、图表和实验记录。
- 代码、运行输出、依赖环境和文字结论可一起提交。
- 加强执行隔离、超时、输出限制和工作区访问边界。

### Phase 06 — Library, AI Reading & Math Journal

- 教材阅读位置、书目元数据和引用可持久化。
- 选区术语解释、段落导读、证明拆解和公式解释。
- AI 导读必须区分教材原文与模型补充解释。
- 数学周报经过来源核验后保存为本地 Markdown，再按设置发送邮件。
- 发送使用唯一期刊 ID 和状态记录，支持失败重试且避免重复发送。

### Phase 07 — Integration & Reliability

- 全局搜索和反向关联。
- 文件监视、外部编辑检测、冲突副本。
- 工作区备份与恢复。
- iPad + Apple Pencil 真机验收。
- 离线能力、跨设备策略和可访问性测试。

## 当前实现边界

当前已有 React/TypeScript 文档编辑器、Python 文档服务、Markdown 与 sidecar 存储、手写与图形编辑、PDF/EPUB 阅读、按需 marimo 计算。当前尚无课程管理、AI 教学/导读/批改、独立笔记本架、真正的本地工作区选择器或数学周报生成系统。

## 当前分支变更

本阶段只建立应用外壳和信息架构，不删除现有数据模型、存储协议或编辑器组件。后续重构必须先添加回归测试，再逐步拆分组件；禁止以重写 UI 为由破坏现有 Markdown 和资产兼容性。
