# 阶段 1 · 最小闭环（单用户、本地）

**目标**：一个人、一台机器，用 Docker 起 PostgreSQL，在浏览器里完成一件真实任务并拿到产物。

**验收一句话**：把 `sales.csv` 传上去，说"帮我分析并做一份带图表的报告"，能拿到 `outputs/report.md` 和图表；危险命令会先问；刷新页面记录还在。

## 做什么

### 后端（`backend/`）
- 工程结构与依赖见 [backend-python.md](backend-python.md)，表结构见 [database-design.md](database-design.md)。
- FastAPI 项目骨架，uv 管理依赖，锁死 `pydantic-ai` / `pydantic-ai-harness` 版本。
- `POST /api/chat`：`VercelAIAdapter.dispatch_request()`，`sdk_version=6`，`conversation_store=PostgresConversationStore`，`conversation_scope` 先用固定 `"local"`，`usage_limits` 显式设置（别用默认 50）。
- Agent 装配：`Agent(model, capabilities=[LocalWorkspace(...), Coder(), WebSearch(), Permissions(mode="auto"), SpendLimits(...), 自定义 instructions])`；默认模型与回退可配置。
- 文件上传：`POST /api/files` → 存到 workspace 的 `inputs/`；前端展示已上传文件。
- 产物收集：扫描 workspace 的 `outputs/`，提供列表、预览、下载接口。
- `runs` 表：每次运行记录会话、模型、状态、步数、tokens、成本、耗时、trace id（同步执行也照记）。
- 错误统一格式；日志只记必要信息，不打印密钥。
- 可观测：接入 Logfire（或任意 OTLP），每次 run 可查 trace。

### 前端（`frontend/`）
- Vite + React + TypeScript + Tailwind + shadcn/ui；`useChat` + `DefaultChatTransport` 接 `/api/chat`。
- 会话列表（新建/切换/删除）、对话流。
- 工具卡片（先做核心几种）：`shell`（终端输出）、`write_file`/`edit_file`（diff）、`read_file`/`grep`（折叠摘要）、`web_search`/`web_fetch`（来源列表）、`delegate_task`（折叠子任务）、未知工具 JSON 折叠。
- 审批卡片：批准 / 拒绝 / 本次会话内总是允许。
- 右侧产物面板：`outputs/` 文件列表，Markdown/文本/图片/CSV 预览，下载。
- 停止按钮（断开连接，本轮不保存）、错误提示、重试。
- 用量显示：本会话 tokens / 费用 / 上下文占用（估算）。

### 部署（本地）
- `docker-compose.yml`：`postgres` + `backend` + `frontend`（构建静态文件，nginx 提供页面并把 `/api` 反代到后端）。
- nginx 配置：同域；SSE 关闭缓冲（`proxy_buffering off`）、加长超时。

## 明确不做

- 登录与多用户（固定 `user_id="local"`）。
- 沙箱隔离（用本机目录 `LocalWorkspace`，只在可信环境用）。
- 后台运行、断线重连、检查点恢复。
- 跨会话记忆、计划模式、多 Agent 编排、团队、计费、MCP。

## 验收标准

- [ ] 5 个验收任务（T1–T5）至少 3 个能端到端完成并下载产物。
- [ ] 触发危险命令（如 `rm`）会弹审批；拒绝后命令没有执行。
- [ ] 达到步数/预算上限会体面收尾并说明未完成项。
- [ ] 刷新页面后会话历史与产物仍在（PostgreSQL 生效）。
- [ ] 每次 run 的 tokens、费用、耗时、trace 可查。
- [ ] `docker compose up` 一条命令能起来。

## 主要风险

- 前端工具卡片工作量大 → 先做 4 种核心，其余 JSON 折叠兜底。
- 产物预览格式多 → 先支持 md / txt / csv / png / svg / pdf，其余只给下载。
- 上传解析（PDF/Excel）不稳定 → 先把原文件放进 `inputs/` 让 Agent 自己用 Python 读，不追求完美解析。
- 本机目录没有隔离，只在本机可信环境跑。
