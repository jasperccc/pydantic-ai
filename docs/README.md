# Throughline · 开发文档

> 一页纸看懂全貌。状态：**阶段 1 最小闭环已完成并通过验收**；**阶段 2 已完成**；**阶段 3 已完成**（后台运行与取消、断线重连、检查点继续/分叉、排队与通知、AskUser 卡片、失败重试与沙箱恢复）；**阶段 4 已完成**（评测回归脚本、提示词版本与灰度、任务模板、跨会话记忆、项目制工作区、反馈、用量看板与管理员总览；MCP 与团队未做）（见 [roadmap.md](roadmap.md)）。

## 这是什么

产品名「**Throughline**」（From intent to deliverable）：用户在对话框里提需求（可附文件、贴链接），一个由 Pydantic AI + Harness 驱动的 Agent 在隔离的工作区里干活——读写文件、跑命令、搜网页、写代码——前端实时展示它每一步，危险操作先问用户，干完把产物交给用户下载。

一次典型使用：

1. 新建会话，上传 `sales.csv`，说："帮我分析这份销售数据，找出下滑原因，产出一份带图表的报告。"
2. 页面出现文字回复和工具卡片：`list_files` → `read_file` → `shell`（跑 Python 分析）→ `write_file`（写报告和图表）……
3. 中途它要执行 `rm` 或装依赖，弹出审批卡片，用户点"批准"或"拒绝"。
4. 结束后右侧出现 `outputs/report.md`、`outputs/chart.png`，可预览、可下载。
5. 用户继续追问"把第三张图换成柱状图"，Agent 在同一个工作区里接着改。

核心体验：**过程看得见、能随时干预、有实际产物、会话可延续**。

## 技术方案一页纸

| 层 | 选型 |
|---|---|
| 前端 | Vite + React + TypeScript、Tailwind、TanStack Query、`useChat`（AI SDK 6）；手写组件 + Streamdown |
| 通信 | Vercel AI SDK 数据流：SSE，后端用 Pydantic AI 自带的 `VercelAIAdapter`，`sdk_version=6` |
| 后端 | Python 3.13、uv、FastAPI + Uvicorn、SQLAlchemy 2.0（async）+ Alembic + asyncpg |
| Agent | Pydantic AI + pydantic-ai-harness（0.82.x，锁版本）：`Coder` + WebSearch/WebFetch + Permissions + SpendLimits + ReportToolErrors + `BudgetWrapUp` |
| 数据库 | 只用 PostgreSQL（会话历史用 `PostgresConversationStore`，业务表同库） |
| 执行环境 | 每会话一个 Docker 沙箱容器（harness `DockerContainer` + 镜像 `workbench-sandbox:local`，默认禁网） |
| 部署 | nginx + Docker Compose（nginx / backend / postgres 三个常驻服务 + 构建沙箱镜像的 `sandbox` 服务） |
| 模型 | 默认 `deepseek:deepseek-v4-pro`（`DEEPSEEK_API_KEY`） |
| 可观测 | OpenTelemetry → Logfire |

## 现在到哪一步

- [x] 调研 Pydantic AI / Harness、定方案、写完设计文档
- [x] 清理旧实验文件（`examples/`、`playground/` 等）
- [x] 阶段 1 代码：后端（FastAPI + Harness + PostgreSQL + Alembic）、前端（Vite + React + TS + Tailwind）
- [x] 后端接口 + 真实 DeepSeek 模型验证：流式文字、`write_file` 产物、`shell rm` 审批（批准/拒绝）、历史恢复、runs 落库
- [x] 前端 `tsc` / `vite build` 通过，本地 5173 页面已截图验证
- [x] 后端单元测试 11 项通过；`Dockerfile` / `nginx.conf` / `docker-compose.yml` 已写好
- [x] Docker Compose 已在本机启动并验证 `http://localhost`（nginx / backend / postgres 走内网 `pydantic-ai`）
- [x] 用真实任务跑一遍 T1–T5 验收（5/5 通过，见 [acceptance-tasks.md](acceptance-tasks.md)）；审批、步数上限、预算上限场景均通过
- [x] 阶段 2-1：登录与多用户隔离（邮箱+密码、Cookie 会话、接口按用户校验归属、按用户每日预算）
- [x] 阶段 2-2：每会话 Docker 沙箱（`workbench-sandbox:local` 镜像、`DockerContainer` 每会话一个容器、工作区卷子路径挂载、`workspace_ref` 续用/回写、删除会话销毁、闲置/孤儿容器回收、默认禁网与资源限额）
- [x] 阶段 2 其余：权限规则细化与审批超时/记住、每用户并发上限、安全加固（Guardrails + 提示注入拦截 + 上传扫描）、产物短时效签名下载、审计日志、暗色/重新生成/多模型、HTTPS/备份/健康检查/CI（见 [roadmap.md](roadmap.md)）
- [x] 阶段 3：运行与请求解耦（RunHub 重放/续订）、真正取消并保存部分消息、断线重连、StepPersistence 检查点（继续/分叉/重试）、模型重试与回退模型、沙箱失败在新沙箱重试、每用户并发排队与位次、站内通知、长任务 UI、AskUser 选择题卡片
- [x] 阶段 4：评测回归（`scripts/eval_suite.py` + `eval_runs`）、提示词版本与灰度、任务模板、跨会话记忆（可查看可删除）、项目制工作区（共享文件）、赞/踩反馈、用量看板与管理员总览告警（MCP 接入与团队/组织未做）

## 文档地图（按这个顺序读）

| 文件 | 内容 | 什么时候看 |
|---|---|---|
| [design.md](design.md) | 产品与 Agent 设计：交互约定、能力清单、工具分级、交付物、成本、失败、安全 | 想知道"Agent 怎么干活" |
| [roadmap.md](roadmap.md) | 分期路线：阶段 0–4 的目标、做什么、不做什么、验收标准 | 想知道"下一步做什么" |
| [backend.md](backend.md) | Python 工程 + 数据库表 + 部署（nginx / Docker） | 写后端、建表、部署时查 |
| [backend-architecture.md](backend-architecture.md) | 后端分层规则：api / services / repositories / models / dependencies / core / utils、事务边界、错误、测试 | 改后端代码前必读 |
| [frontend.md](frontend.md) | 界面规范 + 前端目录结构与状态规则：设计 tokens、组件、交互、动效、质量门禁 | 写界面前必读 |
| [decisions.md](decisions.md) | **唯一决策记录**：全部已定/默认条目，想改哪条说编号 | 有异议时查 |
| archive/ | 旧版文档备份，不参与日常阅读 | 不用看 |

## 维护规则

- 一个事实只出现在一个文件里，其它地方只放链接。
- 所有拍板只记进 `decisions.md`，改了要记一条变更。
- 阶段只写"做什么 / 不做什么 / 验收"，细节链接主题文档。
- README 永远不超过一页。
