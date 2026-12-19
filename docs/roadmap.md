# 路线图（阶段 0–4）

| 阶段 | 目标 | 状态 |
|---|---|---|
| 0 · 准备 | 定稿决策、验证关键技术点、定验收任务 | 已完成 |
| 1 · 最小闭环 | 单用户本地：一个会话完成一件真任务并交付产物 | 已完成（验收通过） |
| 2 · 隔离与多用户 | 每会话 Docker 沙箱、登录、配额与审计 | 已完成（验收通过） |
| 3 · 长任务与可靠性 | 后台运行、取消、断线重连、检查点恢复 | 已完成 |
| 4 · 质量与规模化 | 评测回归、模型策略、模板、MCP、用量看板 | 已完成（MCP 接入与团队/组织未做，见 backend.md §17） |

> 阶段只写"做什么 / 不做什么 / 验收"；细节查 [design.md](design.md)、[backend.md](backend.md)、[frontend.md](frontend.md)；所有决策在 [decisions.md](decisions.md)。

## 阶段 0 · 准备（不写产品代码，1–3 天）

**做什么**

1. 决策已全部定稿（见 decisions.md）；想改先改那里。
2. 技术验证（用最小脚本或现有 playground，不搭产品）：
   - [x] FastAPI + `VercelAIAdapter` 起一个 `/api/chat`，React `useChat` 收到流式文字（`sdk_version=6`）。
   - [x] `Coder` 在 workspace 完成工具调用，前端能看到工具卡片（shell / write_file / edit_file）。
   - [x] 工具审批：v6 下弹审批卡片，批准后继续、拒绝后不执行。
   - [x] `PostgresConversationStore`：PostgreSQL 能存、能读、能续聊，刷新页面历史还在。
   - [x] 沙箱冷启动耗时：Docker 容器从创建到能执行命令要几秒（阶段 2 实测：镜像在本地时创建容器约 0.14s、首次 `exec` 约 0.07s；首次拉取/构建镜像另计）。
   - [x] 成本统计：一次 run 的 tokens 与美元成本写进数据库。
3. [x] 写 `docs/acceptance-tasks.md`：T1–T5 各自的输入文件、提示词、期望产物。
4. 删旧文件（D6）：`examples/`、`playground/`、`pyproject.toml`、`uv.lock`、`.venv/`、`.gitignore`，删前再列一次清单。

**退出标准**：技术验证 6 项至少通过 4 项（没过的写清原因和替代方案）；验收任务定稿。

## 阶段 1 · 最小闭环（单用户、本地）

**目标**：一个人、一台机器，用 Docker 起 PostgreSQL，在浏览器里完成一件真实任务并拿到产物。

**做什么**

- 后端：按 backend.md §15 的顺序（FastAPI 骨架、4 张业务表、Agent 装配、`/api/chat`、文件上传与 outputs 收集、runs 落库、Logfire）。
- 前端：按 frontend.md §8 的顺序（Vite + React + TS、三栏布局、对话流 + 工具卡片、审批卡片、产物面板、空/错状态）。
- 部署：nginx + Docker Compose（postgres / backend / nginx），本地 `LocalWorkspace`，固定 `user_id="local"`。

**明确不做**：登录与多用户、沙箱隔离、后台运行/断线重连/检查点、跨会话记忆、计划模式、多 Agent 编排、团队、计费、MCP。

**验收标准**

- [x] T1–T5 至少 3 个能端到端完成并下载产物（5/5 通过，见 [acceptance-tasks.md](acceptance-tasks.md) 验收记录）。
- [x] 触发危险命令（如 `rm`）会弹审批；拒绝后命令没有执行。
- [x] 达到步数/预算上限会体面收尾并说明未完成项。
- [x] 刷新页面后会话历史与产物仍在（PostgreSQL 生效）。
- [x] 每次 run 的 tokens、费用、耗时、trace 可查。
- [x] `docker compose up` 一条命令能起来。

**主要风险**：前端工具卡片工作量大 → 先做 4 种核心，其余 JSON 折叠；产物预览格式多 → 先支持 md/txt/csv/png/svg/pdf；上传解析不稳定 → 原文件放 `inputs/` 让 Agent 用 Python 自己读；本机目录无隔离 → 只在可信环境跑。

## 阶段 2 · 隔离与多用户

**做什么**

- [x] 登录：邮箱 + 密码（D11）；会话、文件、产物所有接口校验归属；`conversation_scope = 用户 ID`。
- [x] 预算按用户：`SpendLimits` 的 `Budget.scope` 用 `deps.user_id` 分桶，`DailyBudget.remaining_usd(user_id)`。
- [x] 每会话 Docker 沙箱：`DockerContainer` + 自建镜像 `workbench-sandbox:local`（Python、pandas、matplotlib、openpyxl、python-docx、pypdf、beautifulsoup4、requests、node、`rg`、`git`、`fonts-noto-cjk`，非 root）；工作区目录按卷子路径挂到容器 `/workspace`；`workspace_ref` 存库（`docker:<容器名>`）、下一轮/审批 `workspace=` 传回；闲置超时与孤儿容器回收；`--memory/--cpus/--pids-limit` 限额；默认禁网（D15）。
- [x] 产物转存对象存储或持久卷；下载鉴权/短时效签名 URL；删除会话时一并清理（持久卷 `pydantic-ai_workspaces` + 登录鉴权下载 + `POST /api/files/{id}/download-url` 生成短时效 HMAC 签名链接 `/api/downloads/{id}?expires=&sig=`；对象存储留待多机/云部署；删除会话清理沙箱、目录与文件记录，签名链接随文件记录失效）。
- [x] 权限规则细化：只读命令自动放行；危险命令、装包、联网下载、`git push` 要审批；支持"本次会话内总是允许"；10 分钟无响应自动拒绝。
- [x] 预算与配额：`SpendLimits` 用 `PostgresSpendStore` 按用户每日限额（已按用户分桶）；每用户并发会话/运行上限（`UserRunLimiter`，默认 3，超出 429 `concurrency_limit`；审批超时续跑也占名额）。
- [x] 安全加固：`Guardrails` + `PromptInjectionDefender`（输入/输出/工具结果密钥脱敏，工具结果高风险提示注入拦截；`RequireVerification`/`Goal` 评估后不启用，理由见 backend.md §13）；沙箱默认禁网（D15，已实现：`SANDBOX_ALLOW_INTERNET=false` → `--network none`）；上传文件大小/类型限制（白名单 + 大小/数量配额 + 二进制文件头校验 + 文本上传注入/隐藏字符扫描）。
- [x] 体验补齐：暗色主题开关（A7，`useTheme` + 顶栏切换、localStorage 持久化、`<meta name="color-scheme">`）、"重新生成"（A3，最后一条 assistant 消息下的按钮，`regenerate({ messageId })`，服务端保留旧轮次为分支）、多模型选择（A4，`/api/config` 的 `models` + 顶栏下拉 + `PATCH /api/conversations/{id}`）。
- [x] 审计：`audit_logs` 表（迁移 0004；记录审批批准/拒绝/记住/超时、会话删除、run 完成花费与失败/取消；`GET /api/audit-logs` 查看自己的审计记录）。
- [x] 部署：HTTPS 证书（E5，`docker-compose.https.yml` + `deploy/https/nginx.conf`：80→443 跳转、TLS 1.2/1.3、HSTS、`COOKIE_SECURE`）、PostgreSQL 备份（`scripts/backup_db.sh`，pg_dump 自定义格式 + 保留份数 + crontab 说明）、健康检查（postgres/backend/nginx 三层 healthcheck，`/api/health` 含 `SELECT 1`）、CI（F3，`.github/workflows/ci.yml`：后端 ruff + pytest、前端 build + vitest）。

**明确不做**：后台长任务、断线重连（阶段 3）；团队/组织、计费、项目制工作区（阶段 4）。

**验收标准**

- [x] 两个账号互相看不到对方的会话、文件、产物（接口层面验证，不只是界面隐藏）。
- [x] A 的 Agent 无法读取 B 的沙箱或宿主机敏感文件（每个沙箱只挂载自己会话的工作区子目录，不挂宿主机目录、不注入密钥环境变量；`--scenario sandbox` 验证容器内看不到 `/data/workspaces` 与其他会话文件）。
- [x] 闲置沙箱自动回收；再次进入会话能恢复或明确提示已重置（回收后工作区文件保留在卷里，下次对话新建容器挂回同一目录；已验证手动删容器后下一轮自动新建并读回旧产物）。
- [x] 用户日预算用完后再发消息被拒绝并说明；已运行的 run 体面收尾（`--scenario limits` / `--scenario budget`：预算内首轮正常完成，剩余低于 `MIN_RUN_BUDGET_USD` 后返回 429 `budget_exhausted`；步数/预算上限触发 `WrapUpAtLimits` 总结收尾无 error）。
- [x] 危险命令审批、拒绝、"总是允许"三种路径都正确（`--scenario approval` 13 项全 PASS）。
- [x] 删除会话后消息、产物、沙箱、记忆都清理干净（删除会话销毁容器并删除工作区目录；`--scenario sandbox` 验证）。

**主要风险**：Docker 资源限制与僵尸容器清理；沙箱冷启动延迟（预热池或先回文字）；镜像体积与构建时间；多用户并发下 PostgreSQL 连接池与沙箱配额。

## 阶段 3 · 长任务与可靠性

**做什么**

- 运行与请求解耦：run 放后台任务（进程内 task 起步，或独立 worker + 队列）；SSE 只负责把事件转发给页面。
- 取消：`POST /api/conversations/{id}/cancel` → `CancellationToken`；`on_cancel` 保存 `cancelled.all_messages()`；前端"停止"变真正的取消。
- 断线重连：事件写入 run 事件表或 Redis Stream；重新打开会话能恢复当前 run 进度（重放或快照 + 续订）。
- 检查点与恢复：`StepPersistence`（PostgreSQL）保存每一步；支持继续、分叉、失败后从检查点重试。
- 失败重试：模型超时/限流自动重试；工具失败让 Agent 换方案；沙箱挂掉标记失败并允许"在新沙箱重试"。
- 并发与排队：每用户同时运行数上限；超出排队并展示队列位置。
- 通知：长任务完成时站内提醒（可选邮件/Webhook）。
- 体验补齐：长任务 UI（后台运行提示、进度、回来后状态恢复、多 run 历史）；`AskUser` 选择题卡片（B6）。

**明确不做**：分布式多机 worker 调度（单机多进程先够用）；Temporal/DBOS 等重型引擎（除非单机方案撑不住）。

**验收标准**

- [x] 跑 10 分钟以上的任务，中途关页面再回来，能看到完整结果或实时进度（run 在后台执行、事件进 `RunHub`；前端刷新后 `resumeStream()` 重连 `/stream` 重放+续订，`pending_user_text` 补回未落库的用户消息，`run_state` 每 1.5s 轮询进度）。
- [x] 点"停止"后当前轮次被取消，已完成步骤和部分消息保留，可继续对话（`POST /cancel` → `CancellationToken`；`on_cancel` 保存部分消息与用量）。
- [x] 后端进程重启后，运行中的 run 能恢复或明确标记失败并可一键重试（启动时 `fail_orphan_runs` 标 `server_restarted`；失败横幅支持"重试"与"从检查点继续"）。
- [x] 同一会话并发发送被阻止并提示；三个会话同时运行互不影响（会话锁 + `UserRunLimiter` 每用户 3 并发、超出排队并展示位次）。
- [x] 取消/失败/重试的计费记录准确，不重复计费（取消保存已用 usage；run 只在收尾写一次；每次重试新建独立 run 记录）。

**主要风险**：多 worker 下取消与事件路由（Redis pub/sub 或 sticky session）；事件重放一致性、工具重复执行（幂等）；后台任务内存/超时管理。

## 阶段 4 · 质量与规模化

**做什么**

- 评测回归：用 Pydantic Evals 把 T1–T5 和线上失败案例固化成评测集；每次改模型/提示词/能力前跑分对比；线上抽样评估。
- 模型策略：默认 + 回退；按任务难度分级；模型升级/弃用提前评估。
- 任务模板：常见任务（数据分析、调研报告、文件整理、小工具）做成模板/示例。
- 记忆与个性化：跨会话记忆、用户偏好、项目背景；可查看可删除。
- 项目制工作区：`projects` 表 + `conversations.project_id`（一个项目多个会话共享文件）；团队/组织与共享。
- 扩展能力：MCP 接入、更多工具、第三方 capability。
- 用量看板与计费：用户用量页、管理员看板、告警、套餐/额度。
- 运营：提示词版本管理、灰度发布、反馈按钮（赞/踩进评测集）、内容安全。

**验收标准**

- [x] 改模型或提示词有评测分数对比，不靠感觉上线（`scripts/eval_suite.py` 复用 T1–T5 检查，按 `--label/--model/--prompt-version` 记录得分/成本/耗时到 `eval_runs`；`runs.prompt_version` 记录每次 run 的提示词版本，`PROMPT_CANARY_VERSION/PERCENT` 支持按用户灰度）。
- [x] 单任务平均成本与耗时可按版本对比（`/api/usage/me` 与 `/api/admin/overview` 的 `breakdown` 按 `model + prompt_version` 聚合 `avg_cost_usd/avg_duration_ms`）。
- [x] 新用户不看文档也能用模板完成第一个任务（`GET /api/templates` 5 个模板，空状态卡片一键预填提示词，上传提示）。
- [x] 用户能看到自己的用量与费用，管理员能看到平台总览（侧栏「用量」面板：个人 totals/breakdown/daily；管理员额外显示平台总览、Top 用户、告警与评测记录；`ADMIN_EMAILS` 或 `role=admin`）。
