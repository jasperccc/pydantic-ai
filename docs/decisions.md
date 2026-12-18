# 决策记录（唯一）

> 所有条目都已定稿（含按推荐拍板的默认项）。想改哪条：回"编号 + 改成什么"，我改这里并在文末记一条变更。
> 编号说明：产品与技术决策用 `D1–D19`；细节默认按组编号 `A`（产品交互）、`B`（Agent 行为）、`C`（后端与数据）、`U`（前端，原 open-items 的 D 组改名避免撞号）、`E`（部署）、`F`（验收与质量）、`G`（安全）。细节的展开说明在 design.md / backend.md / frontend.md。

## 一、产品与技术（D1–D19）

| 编号 | 决策 | 说明 |
|---|---|---|
| D1 | 产品形态：通用任务工作台 | 对话 + 沙箱 + 文件产物，不是纯聊天，也不只做 coding |
| D2 | 前端：Vite + React + TypeScript | 不用 Next.js |
| D3 | 通信：Vercel AI SDK 数据流 | 前端 `useChat`；后端用 Pydantic AI 自带的 `VercelAIAdapter`（FastAPI，SSE，`sdk_version=6`） |
| D4 | 数据库：只用 PostgreSQL | 会话历史用 `PostgresConversationStore`，业务表同库 |
| D5 | 部署：nginx + Docker Compose | 同域部署，PostgreSQL 也在 Compose 里 |
| D6 | 旧的实验文件开工时删除 | `examples/`、`playground/`、`pyproject.toml`、`uv.lock`、`.venv/`、`.gitignore`，删前再列一次清单 |
| D7 | 第一版 Agent 形态 | 一个主 Agent（`Coder` + 按需能力），不做多 Agent 编排 |
| D8 | 沙箱方案 | 每会话一个 Docker 容器：harness `DockerContainer` + 自建镜像 `workbench-sandbox:local`（阶段 2 已实现，见 C10）；备选 E2B/Modal 云沙箱 |
| D9 | 审批与预算 | `Permissions(mode="auto")` 危险命令弹审批 + 关键工具 `requires_approval=True` + 每用户每日 `SpendLimits` |
| D10 | 交付物约定 | Agent 把最终产物写到工作区 `outputs/` 目录，系统自动收集展示 |
| D11 | 登录 | 阶段 1 单用户（固定 `user_id="local"`）；阶段 2 用邮箱 + 密码（已实现，见 C9） |
| D12 | 工作区粒度 | 阶段 1 先"一会话一工作区"，数据模型预留 `project_id`；阶段 4 再做项目制 |
| D13 | 默认模型 | `deepseek:deepseek-v4-pro`（`DEEPSEEK_API_KEY`）；配置预留"默认 + 1 个回退"，有别的 key 再加 |
| D14 | 长任务 | 阶段 1 只把 run 状态落库；阶段 3 做后台运行 + 取消 + 断线重连 + 检查点 |
| D15 | 沙箱联网 | 阶段 2 起默认禁网；装包/查资料走白名单（PyPI 等）或服务端代理 |
| D16 | 记忆 | 阶段 2 之后再做；先会话内，跨会话记忆更晚 |
| D17 | 数据删除 | 用户删除会话时消息、产物、沙箱、记忆一起删 |
| D18 | MCP | 阶段 4 再接 |
| D19 | 主题与移动端 | 桌面优先（≥1280px），移动端阶段 1 不做；阶段 1 亮色为主，暗色 token 备好、切换开关阶段 2 开放 |

## 二、A 产品与交互

| 编号 | 约定 |
|---|---|
| A1 | 空状态：3 个示例任务卡片（分析表格出报告、调研写报告、写个小工具）+ 一句能力边界 + 上传提示 |
| A2 | 会话标题：首条用户消息前 20 字自动命名；阶段 1 不做手动改名 |
| A3 | 重新生成/编辑消息：阶段 1 不做；阶段 2 做"重新生成"（会话存储自带分支） |
| A4 | 模型选择：阶段 1 固定 DeepSeek，界面不放下拉；阶段 2 多模型 |
| A5 | 回答语言：跟随用户语言，默认中文 |
| A6 | 产物预览：md / txt / csv / png / svg / pdf 可预览；>5MB 或 2000 行只下载 |
| A7 | 移动端/主题：见 D19 |
| A8 | 键盘：Enter 发送、Shift+Enter 换行；停止用按钮 |

## 三、B Agent 行为

| 编号 | 约定 |
|---|---|
| B1 | 系统指令初稿：见 design.md §4 |
| B2 | 目录约定：`inputs/`（只读上传）、`outputs/`（交付物）、其余草稿；建会话时自动建好 |
| B3 | 工具终版（阶段 1）：Coder 自带 7 个（read_file / write_file / edit_file / list_files / grep / shell / delegate_task）+ WebSearch + WebFetch |
| B4 | 预装库：`uv add` 进 backend 依赖——pandas、matplotlib、openpyxl、python-docx、pypdf、beautifulsoup4、requests；阶段 2 沙箱镜像同样装 + `fonts-noto-cjk` |
| B5 | 子 Agent 展示：阶段 1 只显示可折叠的"委派子任务"卡片，不展开内部 |
| B6 | 需要用户补充信息：阶段 1 在回复里提问并结束本轮；AskUser 选择题卡片阶段 3 再做 |
| B7 | 产物收集：递归 `outputs/`、忽略隐藏文件、`__pycache__` 与 `.pyc/.pyo`、单文件 ≤100MB、同名覆盖、不做历史版本 |
| B8 | 上下文提示：沿用 Coder 默认压缩；前端显示占用，>80% 提示开新会话 |

## 四、C 后端与数据

| 编号 | 约定 |
|---|---|
| C1 | 错误格式：REST 统一 `{"code": "...", "message": "..."}` + HTTP 状态码；SSE 流内错误走协议错误块 |
| C2 | 新建会话：立刻建空会话拿 UUID；发首条消息后自动改标题；空会话可删 |
| C3 | 上传规则：pdf / csv / xlsx / txt / md / png / jpg；单文件 ≤20MB；每会话 ≤10 个、累计 ≤200MB；重名加 `-2`；上传即登记 files |
| C4 | 同会话并发：同时只允许一个 run；前端发送中禁用输入，后端内存锁兜底（单进程） |
| C5 | 阶段 1 的"停止"：断开连接；runs 标 `cancelled`；本轮历史不保存，用户可重发 |
| C6 | 成本记录：`on_complete` 用 `result.usage()` + genai-prices 写 runs；算不出记 0 并打日志 |
| C7 | 启动顺序：postgres 健康检查通过 → backend 先 `alembic upgrade head` 再起 uvicorn |
| C8 | 后端目录：按层扁平命名 `api · core · schemas · services · repositories · models · db · dependencies · agents · storage · harness · locks.py · utils`；repository 不 commit、service 管事务、错误统一在 `core/exceptions.py`；不引入 Protocol 端口与 UnitOfWork；依赖方向由 `tests/test_architecture.py` 守护 |
| C9 | 认证与会话：邮箱 + 密码（密码用标准库 scrypt 加盐哈希）；`auth_sessions` 表只存会话 token 的 SHA-256 哈希与过期时间（默认 30 天）；登录态用 HttpOnly + SameSite=Lax Cookie（`wb_session`，HTTPS 后开 `COOKIE_SECURE`）；所有会话/文件/聊天接口按 `current_user` 的 `user_id` 校验归属，越权统一返回 404 |
| C10 | 沙箱：每会话一个 Docker 容器（`DockerContainer`，镜像 `workbench-sandbox:local`：Python 3.13 + B4 库 + node/rg/git + `fonts-noto-cjk`，非 root uid 1000）；会话工作区目录通过工作区命名卷的 `volume-subpath=<conversation_id>` 挂到容器 `/workspace`（容器只看到自己会话的 inputs/outputs，后端读写同一份文件）；`conversations.workspace_ref` 存 `docker:<容器名>`，下一轮/审批 `workspace=ref` 挂回旧容器；run 结束后回写 `result.workspace.ref`；删除会话销毁容器并删目录；闲置（默认 30 分钟）与孤儿容器定时回收（工作区文件保留，下次对话新建容器挂回同一目录）；默认 `--network none`（D15），加 `--memory/--cpus/--pids-limit` 限额 |

## 五、U 前端（原 D 组）

| 编号 | 约定 |
|---|---|
| U1 | 渲染依赖：streamdown（+ remark-gfm + Shiki）、motion、lucide、Geist 字体 |
| U2 | 工具卡片 6 类：shell、write_file、edit_file（diff）、read_file+grep、web_search+web_fetch、delegate_task；其余 JSON 折叠 |
| U3 | 审批卡片：命令 + 参数 + 原因 + 批准 / 拒绝 / 本次会话总是允许 + 10 分钟倒计时自动拒绝 |
| U4 | 产物面板：列表 + 预览 + 单个下载 + "全部下载"（后端打 zip） |
| U5 | 断线处理：阶段 1 显示"连接断开，点此重试"并重发上一条；阶段 3 自动重连 |
| U6 | 前端类型：手写少量 TS 类型，不引入 OpenAPI 代码生成 |
| U7 | 前端目录与状态：`api · queries · hooks · lib · components/{ui,layout,chat,workspace}`，`@/` 指向 `src/`；服务端状态只走 TanStack Query（queryKey 在 `queries/keys.ts`），流式对话只走 `useChat`（`hooks/useChatSession.ts`），`onFinish` 只刷新会话列表/详情/文件、不刷新 messages；UI 状态留组件局部，当前会话 ID 同步 URL `?c=`；`lib/` 纯函数配 vitest 单测；不引入 shadcn/ui、AI Elements、motion、react-resizable-panels |

## 六、E 部署

| 编号 | 约定 |
|---|---|
| E1 | Compose 服务都在自定义内网 `pydantic-ai`（compose 里 `name: pydantic-ai` 固定网络名）：nginx（唯一对外，映射 80；443 阶段 2 上 HTTPS 再加，静态 + 反代 `/api`）、backend（8000 仅内网，挂 `/var/run/docker.sock` 调宿主机 Docker 起每会话沙箱容器）、postgres（5432 仅内网，不映射宿主端口）；另有只跑 `true` 就退出的 `sandbox` 服务，仅用于让 `docker compose up --build` 顺带构建 `workbench-sandbox:local` 镜像（backend `depends_on` 等它完成）；账号密码统一放 `.env` 的 `POSTGRES_*`；backend/nginx 有 healthcheck，nginx 等 backend 健康后再启动；日志 json-file 10m×3；基础镜像固定小版本 |
| E2 | nginx：`proxy_buffering off`、`proxy_read_timeout 3600s`、`client_max_body_size 25m`、HTTP/1.1 |
| E3 | 镜像：`backend/Dockerfile`（`python:3.13.18-slim` + `uv:0.14.0` 多阶段 + apt 装 `docker-cli`）、`frontend/Dockerfile`（`node:22.24-alpine` 构建 `dist/` 后拷进 `nginx:1.31.11-alpine`，同时托管静态文件并反代 `/api`）、`sandbox/Dockerfile`（`python:3.13.18-slim` + B4 库 + node/rg/git + `fonts-noto-cjk`，非 root `sandbox` uid 1000）；nginx 配置放 `deploy/nginx/nginx.conf`，compose 只读挂载整个 `deploy/nginx` 目录 |
| E4 | 卷与配置：命名卷 `pgdata`、`workspaces`（固定名 `pydantic-ai_pgdata`、`pydantic-ai_workspaces`）；backend 用 `SANDBOX_WORKSPACE_VOLUME=pydantic-ai_workspaces` 让沙箱容器按卷子路径挂工作区（本机直接跑 backend 时留空，改为 bind mount `WORKSPACE_ROOT/<会话 ID>`）；`.env` 用 env_file 注入，不进镜像 |
| E5 | 访问：本地 `http://localhost`（80），不做 HTTPS；阶段 2 上线再加 443 映射与证书 |

## 七、F 验收与质量

| 编号 | 约定 |
|---|---|
| F1 | 验收任务：阶段 0 写 `docs/acceptance-tasks.md`（T1–T5 的输入文件、提示词、期望产物） |
| F2 | 自动验收：阶段 1 写 `scripts/acceptance.py` 半自动跑 T1–T5 并打印结果 |
| F3 | 测试分层：单测/接口用 TestModel 离线跑；真模型只用于验收任务；CI 阶段 2 再加 |
| F4 | 日志：stdout + Logfire；阶段 1 不建 audit_logs 表 |

## 八、G 安全

| 编号 | 约定 |
|---|---|
| G1 | 上传与路径：文件名清洗；文件接口只接受 workspace 内相对路径，规范化后校验前缀，防路径穿越 |
| G2 | 密钥：`.env` 权限 600、进 `.gitignore`、不进镜像、不打印日志 |
| G3 | 阶段 1 只在本机可信环境跑（LocalWorkspace 不是沙箱），不暴露公网；对外开放必须先做完阶段 2 |
| G4 | 提示注入/内容安全：阶段 2 上 PromptInjectionDefender + Guardrails；阶段 1 靠本机可信 + 危险操作审批 |

## 变更记录

- 2026-12-18 初版：合并原 decisions.md 与 open-items.md；前端组 D 改名 U；A7/D19 明确"阶段 1 亮色为主、暗色 token 备好、开关阶段 2"。
- 2026-12-18 后端分层调整（C8）：由 `api/application/domain/infra/core` + ports + UnitOfWork 改为按层扁平目录（参照课程项目），删掉 Protocol 端口与 UoW，service 直接拿 db 与 repo；API 路径、表结构、前端行为不变。
- 2026-12-18 后端去掉 `api/v1` 中间层：路由直接放 `app/api/`，`api_router` 挂 `/api` 前缀。
- 2026-12-18 前端架构调整（U7）：拆 `App.tsx` 为 `QueryClientProvider + ErrorBoundary + AppShell`，新增 `api / queries / hooks / ui / layout / chat / workspace` 分层；引入 `@tanstack/react-query` 与 `vitest`，移除未使用的 `motion`、`react-resizable-panels`；会话 ID 同步 URL `?c=`；`docs/frontend.md` §3/§4 已同步。
- 2026-12-18 去掉 `vite.config.ts` 的 `server.proxy`：接口统一走同源 `/api/...`，由 `deploy/nginx/nginx.conf` 反代到 Docker 内网 `backend:8000`；vite 配置只保留构建相关（插件 + `@` 别名）。
- 2026-12-18 部署拆分为独立 frontend 容器（E1/E3 更新）：入口 nginx 改用官方 `nginx:1.31.11-alpine` 只做反代（`/` → `frontend:80`、`/api/` → `backend:8000`），frontend 容器由 `frontend/Dockerfile` 构建、只托管静态文件；配置拆成 `deploy/nginx/gateway/nginx.conf` 与 `deploy/nginx/frontend/nginx.conf`，分别整目录只读挂载。
- 2026-12-18 改回三容器（E1/E3 恢复）：纯前端 SPA + 单后端 + 单域名，独立 frontend 容器只多一跳转发和一份配置，收益不大；nginx 容器继续由 `frontend/Dockerfile` 构建，一份 `deploy/nginx/nginx.conf` 同时托管 `dist/` 并反代 `/api/`。保留 `resolver 127.0.0.11` + 变量 `proxy_pass` 的动态解析写法，backend 容器重建换 IP 后不必重启 nginx。
- 2026-12-18 阶段 1 验收完成：T1–T5 端到端 5/5 通过，审批（拒绝不执行/批准执行）、步数上限与预算上限体面收尾均通过（记录见 `docs/acceptance-tasks.md`）。为此补充：
  - 预算收尾不用 `UsageLimits.cost_limit`（core 会在最终答复后按实际花费抛 `UsageLimitExceeded`，丢掉答复），改为 `BudgetWrapUp`（继承 `WrapUpAtLimits`，按剩余预算 - `BUDGET_RESERVE_USD` 软预测收尾）；新增 `DailyBudget` 与 `MIN_RUN_BUDGET_USD`（剩余不足时新消息 429 `budget_exhausted`），`SpendLimits` 仍是每日硬闸门。
  - 启用 `ReportToolErrors()`：工具异常（如联网搜索超时）变成失败结果交还模型换方案，不中断整轮 run。
  - 产物扫描忽略 `__pycache__` 与 `.pyc/.pyo`（B7 同步）。
  - 前端对话请求改用 `chatFetch`：把后端非 2xx 的 `{"code","message"}` 解析成 `Error(message)`，避免页面直接显示 JSON 原文。
  - 默认模型同步为实际配置 `deepseek:deepseek-v4-pro`（D13）。
- 2026-12-19 阶段 2 开始（登录与多用户隔离）：
  - 认证按 D11/C9 落地：`/api/auth/register|login|logout|me`，`auth_sessions` 表（迁移 0002），`current_user` 从 Cookie 校验会话；密码 scrypt 哈希、会话 token 只存 SHA-256。
  - `SpendLimits` 的每日预算改为按用户分桶（`Budget.scope=lambda ctx: ctx.deps.user_id`，`dispatch_request(deps=AgentDeps(user_id=...))`）；`DailyBudget.remaining_usd(user_id)` 与 `ChatService.begin`、`BudgetWrapUp` 同步按用户读取。
  - 前端新增 `AuthPage`（登录/注册切换）、`useMe/useLogin/useRegister/useLogout`、401 自动回登录页、侧栏账号信息与退出登录。
  - `scripts/acceptance.py` 适配登录（每次注册临时账号 + Cookie），新增 `--scenario isolation`（账号 B 看不到 A 的会话/文件，未登录 401）。
- 2026-12-19 阶段 2 每会话 Docker 沙箱（D8/C10/E1/E3/E4 更新）：
  - 新增 `sandbox/Dockerfile`（`workbench-sandbox:local`：Python 3.13 + B4 库 + node/rg/git + `fonts-noto-cjk`，非 root uid 1000），apt 默认换清华镜像源（`ARG APT_MIRROR` 可改回）；compose 增加只跑 `true` 的 `sandbox` 构建服务。
  - `backend` 换用 `DockerContainer`（`app/sandbox/docker.py` 封装）：每会话一个容器，工作区目录用命名卷 `volume-subpath=<会话 ID>` 挂到 `/workspace`（本机开发无卷时 bind mount），`--memory/--cpus/--pids-limit` 限额，默认 `--network none`。
  - `conversations.workspace_ref` 存 `docker:<容器名>`：`ChatService.begin` 校验容器是否还在（不在就新建），`dispatch_request(workspace=ref)` 续用旧容器，`RunService.complete` 回写 `result.workspace.ref`。
  - `LocalStorage.ensure_workspace` 把会话目录与 `outputs/` 设为 0777、`inputs/` 0755（沙箱非 root 用户可写产物、只读输入）；上传/产物/下载仍走本地卷，无需同步。
  - 删除会话销毁容器（`DockerContainer.destroy`）并删目录；`SandboxReaper` 定时回收闲置会话容器与无主孤儿容器，清空 `workspace_ref`（工作区文件保留，下次对话新容器挂回同一目录）。
  - backend 镜像装 `docker-cli`，compose 挂 `/var/run/docker.sock`（能访问 socket 即拥有宿主机 Docker 管理权限，仅本机/可信内网；Docker 容器不是强安全边界）。
  - 新增 `tests/test_sandbox.py`、`tests/test_sandbox_reaper.py` 并适配 `test_chat_service` / `test_conversation_service` / `test_storage`；`scripts/acceptance.py` 新增 `--scenario sandbox`。
