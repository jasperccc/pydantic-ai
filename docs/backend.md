# 后端与部署（Python + PostgreSQL + nginx / Docker）

> 写后端、建表、部署时查这篇。Agent 行为约定见 [design.md](design.md)，界面规范见 [frontend.md](frontend.md)。

## 1. 技术栈总表

| 用途 | 选择 | 说明 |
|---|---|---|
| 运行时 | Python 3.13 | Harness 要求 3.11+ |
| 包管理 | uv | `pyproject.toml` + `uv.lock`，全程不用 pip / requirements.txt / poetry |
| Web 框架 | FastAPI + Uvicorn | 异步；自带依赖注入和 OpenAPI 文档 |
| 校验与配置 | Pydantic v2 + pydantic-settings | 请求/响应模型；`.env` 读配置 |
| ORM | SQLAlchemy 2.0（异步）+ Alembic | 业务表用；Alembic 管迁移 |
| 数据库驱动 | asyncpg | 和 Harness 的 PostgreSQL 会话存储用同一个驱动 |
| Agent | `pydantic-ai-slim` + `pydantic-ai-harness` | 锁版本；UI 适配器需要 `[ui]` extra |
| 文件上传 | `python-multipart` | FastAPI 接收上传文件 |
| 可观测 | `logfire`（或任意 OTLP） | 追踪每次模型/工具调用 |
| 测试 | pytest + pytest-asyncio + httpx | Agent 流程用 `TestModel` / `FunctionModel` 离线测 |
| 代码质量 | ruff（格式+检查）+ pyright（类型） | 提交前跑一遍 |

## 2. ORM 选型：SQLAlchemy 2.0 + Alembic + asyncpg

| 方案 | 结论 | 原因 |
|---|---|---|
| **SQLAlchemy 2.0（异步）+ Alembic + asyncpg** | **选它** | 最主流、异步成熟、迁移完善；Harness 的 PostgreSQL 会话存储要 asyncpg 连接池，ORM 也用 asyncpg，一个驱动两边通用 |
| SQLModel | 不选 | 写法更少，但异步和 Pydantic v2 配合的边角问题多、资料少 |
| 手写 SQL + asyncpg | 不选 | 表少时也行，但迁移、关联查询、改表都要自己管 |
| Tortoise ORM / peewee | 不选 | 生态和迁移能力不如 SQLAlchemy + Alembic |

**两套表，各管各的**：

- **Harness 的表**（会话记录、消息、分支、媒体）：`PostgresConversationStore` 首次使用时**自动建表**（前缀默认 `step_persistence`），**不要用 ORM 去动**，Alembic 也不管。
- **我们的业务表**（用户、会话元信息、运行记录、文件、审批、审计）：SQLAlchemy 模型 + Alembic 迁移。
- 两者用**同一个 PostgreSQL 库**；Harness 要 asyncpg 连接池，ORM 用 SQLAlchemy 自己的 asyncpg 连接池，两个池连同一个库即可。

## 3. 目录结构（`backend/`）

已按分层落地，完整规则见 [backend-architecture.md](backend-architecture.md)。

```
backend/
├── pyproject.toml
├── Dockerfile
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/                 # 迁移脚本（自动生成 + 手改）
├── app/
│   ├── main.py                   # create_app、lifespan 建外部能力、注册路由与异常处理器
│   ├── core/                     # 横切关注点
│   │   ├── config.py             # Settings（读 .env）
│   │   ├── exceptions.py         # AppError + 子类 + ErrorCode
│   │   ├── exception_handlers.py # 统一 {"code", "message"} 错误响应
│   │   └── observability.py      # Logfire 初始化
│   ├── api/                      # 接口层：只做 HTTP
│   │   ├── api.py                # 聚合所有 router
│   │   ├── auth.py               # POST /api/auth/register|login|logout、GET /api/auth/me（Cookie 会话）
│   │   ├── chat.py               # POST /api/conversations/{id}/chat（SSE）
│   │   ├── conversations.py      # 会话增删查 + messages
│   │   ├── files.py              # 上传 inputs、列出/下载 outputs
│   │   └── health.py             # /health、/config
│   ├── dependencies/             # 依赖注入：db / 当前用户 / 各 service
│   │   ├── database.py           # get_db（请求级 session）
│   │   ├── auth.py               # current_user（校验 Cookie 会话）
│   │   └── services.py           # get_auth_service / get_conversation_service / get_file_service / get_chat_service / get_sandbox
│   ├── schemas/                  # HTTP 请求/响应模型
│   │   ├── auth.py
│   │   ├── conversation.py
│   │   ├── file.py
│   │   └── config.py
│   ├── services/                 # 业务层：用例编排 + 事务边界（唯一 commit 的地方）
│   │   ├── auth_service.py       # 注册、登录、会话校验、退出（密码/会话 token 只存哈希）
│   │   ├── chat_service.py       # 会话锁、预算预检、run 开始、沙箱 ref 校验、流包装、结束/取消
│   │   ├── conversation_service.py
│   │   ├── file_service.py       # 上传配额、outputs 对账（reconcile_outputs）
│   │   ├── run_service.py        # run 状态机与落库（流式收尾用 SessionLocal 工厂）
│   │   └── sandbox_reaper.py     # 定时回收闲置/孤儿沙箱容器（清空 workspace_ref）
│   ├── repositories/             # 数据访问：构造拿 db，不 commit
│   │   ├── auth_session_repository.py
│   │   ├── user_repository.py
│   │   ├── conversation_repository.py
│   │   ├── run_repository.py     # 含 UsageTotals
│   │   └── file_repository.py
│   ├── models/                   # SQLAlchemy ORM 表
│   │   ├── base.py
│   │   ├── user.py
│   │   ├── auth_session.py
│   │   ├── conversation.py
│   │   ├── run.py
│   │   └── file.py
│   ├── db/
│   │   └── session.py            # engine + SessionLocal
│   ├── agents/
│   │   ├── instructions.py       # 系统指令（design.md B1）
│   │   ├── factory.py            # build_model / build_spend_limits / build_agent（capability 含 DockerContainer）
│   │   ├── budget_wrap_up.py     # BudgetWrapUp（按当日剩余预算软预测触发 WrapUpAtLimits 收尾）
│   │   └── registry.py           # AgentRegistry（按会话缓存，有上限）
│   ├── sandbox/
│   │   ├── docker.py             # DockerSandbox：DockerContainer 能力、销毁/检查/列出容器
│   │   └── refs.py               # WorkspaceRef 与库里的 workspace_ref 文本（docker:<容器名>）互转
│   ├── storage/
│   │   └── local.py              # LocalStorage（每会话目录 inputs/ 与 outputs/，卷挂进沙箱；阶段 2 之后可换对象存储）
│   ├── harness/
│   │   ├── store.py              # HarnessConversationHistory（包装 PostgresConversationStore）
│   │   └── budget.py             # DailyBudget（读 SpendLimits.status() 算当日剩余预算）
│   ├── locks.py                  # ConversationLocks（进程内；阶段 3 换 DB 锁）
│   └── utils/                    # 纯函数，不碰 IO / DB
│       ├── naming.py             # 文件名清洗、去重命名
│       ├── files.py              # 允许的后缀、MIME 判断、产物大小上限
│       ├── passwords.py          # scrypt 密码哈希与校验
│       ├── tokens.py             # 会话 token 生成与 SHA-256
│       ├── pricing.py            # usage → 美元成本
│       └── title.py              # 首条消息生成标题
└── tests/                        # 纯函数 / service（假实现）/ 外部能力 / 分层约束测试
```

分层规则（详见 [backend-architecture.md](backend-architecture.md)）：**api 只做 HTTP 参数解析和调用 service；service 负责用例编排与事务（只有这里 commit）；repository 只做数据访问（不 commit）；models 是表结构；utils 是纯函数；外部能力放 agents / storage / harness / locks；依赖方向 `api → services → repositories → models`，组装只在 `main.py` 与 `dependencies/services.py`；`tests/test_architecture.py` 用 ast 守着这条方向**。

## 4. 请求流程与骨架代码

```
浏览器 POST /api/conversations/{id}/chat
  → api/chat.py：认证（Cookie 会话校验，未登录 401）→ chat_service.begin() 校验会话归属、加锁、查剩余预算（不足抛 429）、建 run、取 Agent
  → VercelAIAdapter.dispatch_request(..., workspace=ref)：加载会话历史、运行 Agent、转成 SSE
      → Agent（Coder + DockerContainer 等能力）在每会话沙箱容器里调工具（工作区目录挂到容器 /workspace）
      → on_complete 回调：写 runs 表（tokens/成本/耗时）→ 回写 conversations.workspace_ref → 扫描 outputs/ 登记 files 表
  → SSE 流回到浏览器
```

`app/main.py` 骨架：

```python
from contextlib import asynccontextmanager
from decimal import Decimal
from fastapi import FastAPI
import asyncpg
from pydantic_ai_harness.conversation_store import PostgresConversationStore
from pydantic_ai_harness.spend_limits import PostgresSpendStore

from app.agents.factory import build_spend_limits
from app.agents.registry import AgentRegistry
from app.api.api import api_router
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.harness.budget import DailyBudget
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks
from app.services.run_service import RunService
from app.storage.local import LocalStorage

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await asyncpg.create_pool(settings.database_dsn)          # 给 Harness 会话存储用
    conversation_store = PostgresConversationStore(pool=pool)
    spend_store = PostgresSpendStore(pool)
    storage = LocalStorage(settings.workspace_root)
    spend_limits = build_spend_limits(spend_store)
    budget = DailyBudget(spend_limits, Decimal(str(settings.daily_budget_usd)))
    sandbox = DockerSandbox.from_settings()
    locks = ConversationLocks()
    app.state.storage = storage
    app.state.sandbox = sandbox
    app.state.history = HarnessConversationHistory(conversation_store)
    app.state.locks = locks
    app.state.spend_limits = spend_limits
    app.state.budget = budget
    app.state.agents = AgentRegistry(storage, budget, sandbox)
    app.state.run_service = RunService(SessionLocal, storage)        # 流式收尾自己开 session
    reaper_task = asyncio.create_task(SandboxReaper(session_factory=SessionLocal, sandbox=sandbox, locks=locks, ...).run())
    yield
    reaper_task.cancel()
    await pool.close()
    await engine.dispose()

app = FastAPI(lifespan=lifespan)
app.include_router(api_router, prefix="/api")
```

`app/api/chat.py` 骨架：

```python
@router.post("/conversations/{conversation_id}/chat")
async def chat(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    session = await chat_service.begin(conversation_id, user.id)   # 锁 + run + agent
    response = await VercelAIAdapter.dispatch_request(
        request,
        agent=session.agent,
        sdk_version=6,
        conversation_store=session.conversation_store,
        conversation_scope=str(user.id),
        conversation_id=str(conversation_id),
        workspace=session.workspace,   # 有旧容器 ref 就挂回去，没有就由 DockerContainer 新建
        usage_limits=UsageLimits(request_limit=chat_service.request_limit),
        on_complete=lambda result: chat_service.complete(session, result),
    )
    response.body_iterator = chat_service.wrap_stream(session, response.body_iterator)
    return response
```

## 5. 关键行为约定（C 组）

| 编号 | 事项 | 约定 |
|---|---|---|
| C1 | 错误格式 | REST 统一返回 `{"code": "...", "message": "..."}` + HTTP 状态码；SSE 流内错误走协议错误块 |
| C2 | 新建会话时机 | 点"新建会话"立刻建空会话拿到 UUID；发首条消息后自动改标题；空会话可删 |
| C3 | 文件上传规则 | 白名单 pdf / csv / xlsx / txt / md / png / jpg；单文件 ≤20MB；每会话 ≤10 个、累计 ≤200MB；存 `inputs/文件名`，重名加 `-2`；上传即登记 files 表 |
| C4 | 同一会话并发 | 同时只允许一个 run：前端发送中禁用输入，后端内存锁兜底（单进程）；阶段 2 换 Redis/数据库锁 |
| C5 | 阶段 1 的"停止" | 断开连接；runs 表标记 `cancelled`；本轮历史不保存，用户可重发 |

> C6 成本记录见 design.md §8；C7 启动顺序见本文 §10.5。

## 6. 配置与密钥（`.env`）

用 `pydantic-settings` 定义 `Settings` 类，启动时校验必填项，缺了直接报"缺哪个变量"。

| 变量 | 示例 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | `sk-...` | 模型 key，只留在后端 |
| `DATABASE_URL` | `postgresql+asyncpg://app:app@postgres:5432/workbench` | 数据库连接（Harness 的 asyncpg DSN 由它去掉 `+asyncpg` 得到） |
| `DEFAULT_MODEL` | `deepseek:deepseek-v4-pro` | 默认模型 |
| `REQUEST_LIMIT` | `200` | 单次运行最多请求模型的次数（别用默认 50） |
| `DAILY_BUDGET_USD` | `2.0` | 每用户每日预算 |
| `MIN_RUN_BUDGET_USD` | `0.01` | 当日剩余预算低于此值时不建新 run，直接返回 429 `budget_exhausted` |
| `BUDGET_RESERVE_USD` | `0.01` | 预算收尾预留：预计花费超过「剩余预算 - 预留」时让模型总结收尾 |
| `WORKSPACE_ROOT` | `/data/workspaces` | 工作区根目录（每会话一个子目录，`inputs/` 与 `outputs/`） |
| `MAX_UPLOAD_MB` | `20` | 上传大小上限 |
| `SESSION_TTL_DAYS` | `30` | 登录会话有效天数 |
| `COOKIE_SECURE` | `false` | Cookie 是否只走 HTTPS（上线后设 `true`） |
| `SANDBOX_IMAGE` | `workbench-sandbox:local` | 每会话沙箱镜像（由 `sandbox/Dockerfile` 构建） |
| `SANDBOX_WORKSPACE_VOLUME` | `pydantic-ai_workspaces` | 工作区命名卷名（compose 设置）；留空时改为 bind mount `WORKSPACE_ROOT/<会话 ID>`（本机直接跑 backend） |
| `SANDBOX_ALLOW_INTERNET` | `false` | 沙箱是否联网（false 时 `--network none`，D15） |
| `SANDBOX_MEMORY` / `SANDBOX_CPUS` / `SANDBOX_PIDS_LIMIT` | `2g` / `1` / `512` | 沙箱容器资源限额 |
| `SANDBOX_IDLE_MINUTES` / `SANDBOX_REAP_INTERVAL_SECONDS` | `30` / `300` | 闲置多久回收容器；回收任务运行间隔 |

规则：`.env` 权限 600、进 `.gitignore`、不进镜像、不打印日志、代码里不出现 key（G2）。

## 7. 依赖清单（`backend/pyproject.toml`）

```toml
[project]
requires-python = ">=3.13"
dependencies = [
    "fastapi",
    "uvicorn[standard]",
    "pydantic-settings",
    "sqlalchemy[asyncio]",
    "asyncpg",
    "alembic",
    "python-multipart",
    "pydantic-ai-slim[openai,ui]",                       # openai 包同时支撑 DeepSeek 兼容接口；ui 提供 VercelAIAdapter
    "pydantic-ai-harness[coder,researcher,skills,cli]",  # 锁版本（0.82.x）
    "logfire",
    # B4：给 Agent 干活用的常用库
    "pandas", "matplotlib", "openpyxl", "python-docx", "pypdf", "beautifulsoup4", "requests",
]

[dependency-groups]
dev = ["pytest", "pytest-asyncio", "httpx", "ruff", "pyright"]
```

## 8. Docker 里也用 uv

镜像文件放回各自目录：`backend/Dockerfile`、`frontend/Dockerfile`；只有 nginx 配置放 `deploy/nginx/nginx.conf`（由 compose 以只读卷整目录挂载进 nginx 容器，改完 `docker compose restart nginx` 生效）。根目录 `docker-compose.yml` 统一编排。

镜像构建不用 `pip install`，直接 `uv sync --frozen` 按 `uv.lock` 装：

```dockerfile
FROM ghcr.io/astral-sh/uv:0.14.0 AS uv
FROM python:3.13.18-slim
COPY --from=uv /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
```

> `uv` 负责装包和锁版本；它创建的隔离目录就是项目里的 `.venv/`（venv 是目录格式，不是另一个工具）。本机 `uv sync` / `uv add`，容器里 `uv sync --frozen`。

## 9. 数据库设计（PostgreSQL）

### 9.1 总原则

- 主键统一 UUID（`gen_random_uuid()`，PostgreSQL 13+ 内置）；时间统一 `timestamptz`（UTC）；金额 `numeric(12,6)` 美元。
- 状态用 `text + CHECK`，不用数据库 enum；表名小写下划线、复数；JSONB 只用在确实不固定的地方（审批参数、审计详情）。

### 9.2 Harness 自动管理的表（不要用 ORM 动）

`PostgresConversationStore(pool=..., table="step_persistence")` 首次使用时自动建表：

- `step_persistence_conv_records` —— 会话记录（conversation_id、scope、title、metadata、revision、head_id）
- `step_persistence_conv_entries` —— 消息树节点（分支结构）
- `step_persistence_conv_messages` —— 消息正文（按内容去重）
- `step_persistence_conv_branches` —— 各分支末端
- `step_persistence_media` —— 大块媒体外置存储

阶段 3 的 `PostgresStepStore`、预算的 `PostgresSpendStore` 也各自建表。**Alembic 不管这些表，ORM 也不映射它们。**

### 9.3 业务表（阶段 1 建 4 张）

```sql
CREATE TABLE users (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email         text UNIQUE,                               -- 阶段 1 可空
    password_hash text,                                      -- 阶段 2 起必填
    display_name  text NOT NULL DEFAULT '',
    role          text NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    is_active     boolean NOT NULL DEFAULT true,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE conversations (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),   -- 同时作为 Harness store 的 conversation_id
    user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    project_id    uuid,                                         -- 预留：阶段 4 项目制
    title         text NOT NULL DEFAULT '新会话',
    model         text NOT NULL,                                -- 如 deepseek:deepseek-v4-pro
    agent_kind    text NOT NULL DEFAULT 'general' CHECK (agent_kind IN ('general')),
    workspace_ref text,                                         -- 阶段 1：本地目录名；阶段 2：沙箱引用
    status        text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    last_run_at   timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_conversations_user ON conversations (user_id, updated_at DESC);

CREATE TABLE runs (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status          text NOT NULL DEFAULT 'running'
                    CHECK (status IN ('running', 'succeeded', 'failed', 'cancelled')),
    model           text NOT NULL,
    steps           integer NOT NULL DEFAULT 0,                 -- 模型请求次数
    input_tokens    bigint NOT NULL DEFAULT 0,
    output_tokens   bigint NOT NULL DEFAULT 0,
    cost_usd        numeric(12,6) NOT NULL DEFAULT 0,
    duration_ms     integer,
    error_code      text,                                       -- model_timeout / budget_exceeded / tool_error ...
    error_message   text,
    trace_id        text,                                       -- Logfire / OTel trace
    created_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz
);
CREATE INDEX idx_runs_conversation ON runs (conversation_id, created_at DESC);
CREATE INDEX idx_runs_user_time ON runs (user_id, created_at DESC);   -- 算每日花费

CREATE TABLE files (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    run_id          uuid REFERENCES runs(id) ON DELETE SET NULL,   -- 产出文件属于哪次 run
    kind            text NOT NULL CHECK (kind IN ('input', 'output')),
    path            text NOT NULL,                                 -- inputs/a.csv / outputs/report.md
    filename        text NOT NULL,                                 -- 展示名
    mime            text NOT NULL DEFAULT 'application/octet-stream',
    size_bytes      bigint NOT NULL DEFAULT 0,
    sha256          text,
    storage_key     text,                                          -- 阶段 2 对象存储 key；阶段 1 为 NULL
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (conversation_id, kind, path)
);
CREATE INDEX idx_files_conversation ON files (conversation_id, kind, created_at);
```

### 9.4 阶段 2 加的表

```sql
-- 登录会话（迁移 0002）：客户端拿随机 token（HttpOnly Cookie），库里只存 SHA-256
CREATE TABLE auth_sessions (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  text NOT NULL UNIQUE,
    expires_at  timestamptz NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_auth_sessions_user ON auth_sessions (user_id);

CREATE TABLE approvals (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    run_id          uuid REFERENCES runs(id) ON DELETE SET NULL,
    tool_call_id    text NOT NULL,
    tool_name       text NOT NULL,
    tool_args       jsonb NOT NULL DEFAULT '{}'::jsonb,
    decision        text NOT NULL CHECK (decision IN ('approved', 'denied', 'expired')),
    decided_by      uuid REFERENCES users(id) ON DELETE SET NULL,
    decided_at      timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tool_call_id)
);
CREATE INDEX idx_approvals_conversation ON approvals (conversation_id, created_at DESC);

CREATE TABLE audit_logs (
    id              bigserial PRIMARY KEY,
    user_id         uuid REFERENCES users(id) ON DELETE SET NULL,
    conversation_id uuid,
    action          text NOT NULL,                 -- conversation.delete / approval.approved / file.download ...
    detail          jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_user_time ON audit_logs (user_id, created_at DESC);
CREATE INDEX idx_audit_action_time ON audit_logs (action, created_at DESC);
```

### 9.5 阶段 4 预留（现在不建）

- `projects(id, user_id, name, created_at, updated_at)`；`conversations.project_id` 到时候加外键。
- `feedback(id, conversation_id, run_id, message_id, rating, comment, created_at)`。

### 9.6 关系图

```mermaid
erDiagram
    users ||--o{ conversations : owns
    conversations ||--o{ runs : has
    conversations ||--o{ files : has
    runs ||--o{ files : produces
    conversations ||--o{ approvals : has
    users ||--o{ approvals : decides
    users ||--o{ audit_logs : triggers
```

### 9.7 和 Harness 表的衔接

- **新建会话**：`INSERT INTO conversations` 拿 UUID → 前端拿它当会话 `id` → 发消息时作为 `conversation_id`，并传 `conversation_scope = user_id` 给 `VercelAIAdapter`。会话正文/分支由 store 自动保存。
- **一轮结束（`on_complete`）**：`result.usage()` 写进 `runs`；把 `result.workspace.ref` 回写成 `conversations.workspace_ref`（`docker:<容器名>`）；扫描 workspace 的 `outputs/` 与 `files` 对账（新增/更新/删除）；更新 `conversations.last_run_at`。
- **标题**：阶段 1 用 `conversations.title`（默认"新会话"，发首条消息后取前 20 字）；之后可用适配器 `infer_name` 自动起标题再回写。
- **删除会话**：删 `conversations`（级联 runs / files / approvals）→ 调 `store.delete` 删 Harness 表 → 销毁沙箱容器（`DockerContainer.destroy`）→ 删 workspace 目录。
- **预算**：`SpendLimits` 用 `PostgresSpendStore`（自己建表 `spend_counters` / `spend_dedup`）做每日硬闸门；`runs.cost_usd` 只用于展示和统计，不参与扣减。`DailyBudget` 从 `SpendLimits.status()` 读当日剩余额度：`ChatService.begin()` 在剩余 < `MIN_RUN_BUDGET_USD` 时抛 `BudgetExhausted`（429）；`BudgetWrapUp` 在 run 内做软预测触发 `WrapUpAtLimits` 体面收尾（不用 `UsageLimits.cost_limit`，原因见 design.md §8）。

### 9.8 SQLAlchemy 模型示例（conversations）

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Text, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    title: Mapped[str] = mapped_column(Text, default="新会话")
    model: Mapped[str] = mapped_column(Text)
    agent_kind: Mapped[str] = mapped_column(Text, default="general")
    workspace_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, default="active")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
```

其余三张表（`User`、`Run`、`File`）按上面 DDL 一一对应写。

### 9.9 常用查询

```sql
-- 会话列表
SELECT id, title, model, last_run_at, updated_at
FROM conversations
WHERE user_id = $1 AND status = 'active'
ORDER BY updated_at DESC
LIMIT 50;

-- 用户今天花了多少
SELECT COALESCE(SUM(cost_usd), 0) AS today_cost
FROM runs
WHERE user_id = $1 AND created_at >= date_trunc('day', now() AT TIME ZONE 'UTC');

-- 某个会话的交付物
SELECT id, filename, path, mime, size_bytes, created_at
FROM files
WHERE conversation_id = $1 AND kind = 'output'
ORDER BY path;
```

**数据库访问方式**：`get_session()` 依赖注入给每个请求一个 `AsyncSession`；一次写操作一个事务；改表流程 = 改 `models.py` → `alembic revision --autogenerate` → 检查脚本 → `alembic upgrade head`；启动应用时不自动改表（部署时跑）。

## 10. 部署（nginx + Docker Compose）

### 10.1 服务清单（E1）

| 服务 | 端口 | 作用 |
|---|---|---|
| nginx | 对外 80（443 阶段 2 再加） | 托管前端静态文件（`dist/`）+ 把 `/api/` 反代到 `backend:8000`；**唯一对外暴露端口的服务** |
| backend | 8000（仅 Docker 内网） | FastAPI + Uvicorn；挂 `/var/run/docker.sock` 调宿主机 Docker 管理沙箱容器 |
| postgres | 5432（仅 Docker 内网） | 唯一数据库 |
| sandbox | 无（跑 `true` 即退出） | 只用于让 `docker compose up --build` 构建沙箱镜像 `workbench-sandbox:local`，backend 等它完成后启动 |

服务都在自定义 bridge 网络 `pydantic-ai` 里（compose 里用 `name: pydantic-ai` 固定网络名，不带项目前缀），互相用服务名访问（`postgres:5432`、`backend:8000`），`postgres` / `backend` 不映射宿主端口。HTTPS 配置以注释形式放在 `deploy/nginx/nginx.conf` 里，阶段 2 启用 443 时再把端口映射加回来。

命名卷：`pgdata`（固定名 `pydantic-ai_pgdata`，数据库数据）、`workspaces`（固定名 `pydantic-ai_workspaces`，工作区目录；沙箱容器按 `volume-subpath=<会话 ID>` 挂子目录）（E4）。

规范要点（都已落到 `docker-compose.yml`）：顶层 `name: pydantic-ai`；数据库账号密码只放 `.env` 的 `POSTGRES_*`，`DATABASE_URL` 用变量拼接；backend 有 healthcheck（Python 探 `/api/health`），nginx 等 backend 健康后再启动，自身 healthcheck 探 `/api/health`；三个服务日志 `json-file` 限 10m×3；基础镜像固定小版本；nginx 挂载整个 `deploy/nginx` 目录而不是单个文件；构建镜像显式命名 `pydantic-ai-backend:local` / `pydantic-ai-frontend:local`。

### 10.2 docker-compose 示意

```yaml
name: pydantic-ai
x-logging: &default-logging
  driver: json-file
  options: { max-size: "10m", max-file: "3" }

services:
  postgres:
    image: postgres:18.7
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-app}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-app}
      POSTGRES_DB: ${POSTGRES_DB:-workbench}
    volumes:
      - pgdata:/var/lib/postgresql  # postgres:18 的 PGDATA 在下一级目录
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-app} -d ${POSTGRES_DB:-workbench}"]
      interval: 5s
      retries: 12
    networks: [workbench]
    expose: ["5432"]
    logging: *default-logging

  backend:
    build: ./backend
    image: pydantic-ai-backend:local
    env_file: .env
    environment:
      DATABASE_URL: postgresql+asyncpg://${POSTGRES_USER:-app}:${POSTGRES_PASSWORD:-app}@postgres:5432/${POSTGRES_DB:-workbench}
      WORKSPACE_ROOT: /data/workspaces
      SANDBOX_WORKSPACE_VOLUME: pydantic-ai_workspaces
    volumes:
      - workspaces:/data/workspaces
      - /var/run/docker.sock:/var/run/docker.sock   # 调宿主机 Docker 起沙箱容器；仅本机/可信内网
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]
      interval: 5s
      retries: 12
      start_period: 20s
    depends_on:
      postgres:
        condition: service_healthy
      sandbox:
        condition: service_completed_successfully
    networks: [workbench]
    expose: ["8000"]
    logging: *default-logging

  sandbox:
    build: ./sandbox
    image: workbench-sandbox:local
    command: ["/bin/sh", "-c", "true"]
    restart: "no"
    networks: [workbench]
    logging: *default-logging

  nginx:
    build: ./frontend
    image: pydantic-ai-frontend:local
    ports:
      - "80:80"          # 443 阶段 2 上 HTTPS 时再加
    volumes:
      - ./deploy/nginx:/etc/nginx/conf.d:ro
    depends_on:
      backend:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://127.0.0.1/api/health >/dev/null 2>&1 || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks: [workbench]
    logging: *default-logging

networks:
  workbench:
    name: pydantic-ai
    driver: bridge

volumes:
  pgdata:
    name: pydantic-ai_pgdata
  workspaces:
    name: pydantic-ai_workspaces
```

### 10.3 nginx 关键配置（E2）

`deploy/nginx/nginx.conf`（挂进 nginx 容器，一份配置同时管静态文件与 `/api/` 反代）：

```nginx
# Docker 内置 DNS；配合变量形式的 proxy_pass，backend 容器重建换 IP 后能自动重新解析
resolver 127.0.0.11 valid=10s ipv6=off;

server {
    listen 80;
    client_max_body_size 25m;

    root /usr/share/nginx/html;
    index index.html;

    set $backend http://backend:8000;

    location /api/ {
        proxy_pass $backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_buffering off;          # SSE 必须关，否则打字机效果会消失
        proxy_read_timeout 3600s;
    }

    location /assets/ {
        expires 30d;
        add_header Cache-Control "public, immutable";
        try_files $uri =404;
    }

    location = /index.html {
        add_header Cache-Control "no-cache";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

注意 `proxy_pass` 用了变量 + `resolver`：如果写成 `proxy_pass http://backend:8000;`，nginx 只在启动时解析一次服务名，单独重建 backend 容器换 IP 后会 502 到 nginx 重启；变量写法按 `valid=10s` 重新解析，重建容器后自动恢复。

### 10.4 镜像与配置（E3–E5）

- backend 镜像：`backend/Dockerfile`，`python:3.13.18-slim` + `uv:0.14.0` 多阶段（见 §8），apt 装 `docker-cli` 调宿主机 Docker。
- sandbox 镜像：`sandbox/Dockerfile`，`python:3.13.18-slim` + B4 库 + node/rg/git + `fonts-noto-cjk`，非 root 用户 `sandbox`（uid 1000）；apt 默认用清华镜像源（`ARG APT_MIRROR` 可改）。
- frontend 镜像：`frontend/Dockerfile`，`node:22.24-alpine` 构建 `dist/` → 拷进 `nginx:1.31.11-alpine`；nginx 配置由 compose 只读挂载整个 `deploy/nginx` 目录（E3）。
- `.env` 用 `env_file` 注入，不进镜像（E4）。
- 本地访问 `http://localhost`，不做 HTTPS；阶段 2 上线再加 443 端口映射与证书（E5）。

### 10.5 启动顺序（C7）

postgres 健康检查通过 → `sandbox` 服务构建完镜像并退出 → backend 启动脚本先 `alembic upgrade head` 再起 uvicorn（已写进 §8 的 CMD）→ nginx 依赖 backend 健康后启动。

## 11. 沙箱（阶段 2）

- **镜像**：`sandbox/Dockerfile` 构建 `workbench-sandbox:local`；预装 B4 的 Python 库（pandas/matplotlib/openpyxl/python-docx/pypdf/beautifulsoup4/requests + lxml）、`nodejs`（20）、`rg`、`git`、`fonts-noto-cjk`；`MPLBACKEND=Agg`、`LANG=C.UTF-8`；非 root `sandbox`（uid 1000）。
- **每会话一个容器**：`app/sandbox/docker.py::DockerSandbox` 封装 harness `DockerContainer`，`AgentRegistry` 给每个会话装配 capability；`docker_args` 带 `--memory/--cpus/--pids-limit` 与 `--mount`，默认 `allow_internet_access=False`（`--network none`，D15）。
- **工作区挂载**：compose 里用命名卷子路径 `type=volume,source=pydantic-ai_workspaces,target=/workspace,volume-subpath=<会话 ID>`（本机直接跑 backend 且没配卷时 bind mount `WORKSPACE_ROOT/<会话 ID>`）；容器只看到自己会话的 `inputs/` 与 `outputs/`，后端读写同一份卷文件，上传/产物/下载无需同步。`LocalStorage.ensure_workspace` 把会话根目录与 `outputs/` 设为 0777、`inputs/` 设为 0755，让容器里的非 root 用户能写产物、只读输入。
- **续用与回写**：`conversations.workspace_ref` 存 `docker:<容器名>`；`ChatService.begin` 解析 ref 并检查容器是否还在（不在就当作新会话，新建容器后挂回同一工作区目录），`dispatch_request(..., workspace=ref)` 续用旧容器（审批回传也走同一容器），`RunService.complete` 把 `result.workspace.ref` 回写库。
- **回收**：`SandboxReaper` 随 lifespan 启动定时任务，回收超过 `SANDBOX_IDLE_MINUTES`（默认 30）未运行且未加锁的会话容器并清空 `workspace_ref`，同时清理带 harness 标签 `ai.pydantic.workspace=true`、不在任何会话 ref 里且创建超过同样时长的孤儿容器；工作区文件保留在卷里，下次对话新建容器挂回同一目录即可恢复。
- **删除**：删除会话时 `DockerContainer.destroy(ref)` 删容器（含匿名卷）再删工作区目录（D17）。
- **安全边界**：Docker 容器共享宿主机内核，不是强安全边界；backend 挂 `/var/run/docker.sock` 等于拥有宿主机 Docker 管理权限，只适合本机/可信内网（D8/G3）。沙箱不挂宿主机目录、不注入环境变量（密钥不进沙箱，G2），默认禁网。

## 12. 测试与代码质量

- **单元测试**：service 层逻辑；Agent 流程用 `TestModel(custom_output_text=...)` 或 `FunctionModel` 离线跑，不花 API key。
- **接口测试**：`httpx.AsyncClient(transport=ASGITransport(app=app))` 调 `/api/*`。
- **数据库测试**：同一个 PostgreSQL 里建 `workbench_test` 库，每个用例事务回滚；不 mock 数据库。
- **常用命令**：`uv sync`、`uv run uvicorn app.main:app --reload`、`uv run pytest`、`uv run ruff check . && uv run ruff format .`、`uv run pyright`。

## 13. 阶段 1 后端任务顺序

1. `backend/` 骨架 + `config.py` + `db.py`（asyncpg 池、SQLAlchemy engine、会话依赖）。
2. `models.py` + 第一版 Alembic 迁移（建 users / conversations / runs / files，插入 local 用户）。
3. `agents/instructions.py` + `agents/factory.py`（DeepSeek + `Coder` + WebSearch/WebFetch（本地）+ Permissions + `ReportToolErrors` + `SpendLimits` + `BudgetWrapUp`）+ `agents/budget_wrap_up.py` + `harness/budget.py`。
4. `api/conversations.py`、`api/chat.py`（接 `VercelAIAdapter`，先跑通流式文字）。
5. `api/files.py`（上传到 `inputs/`；列出/下载 `outputs/`，含 zip 打包）+ `run_service.py` 落库。
6. `docker-compose.yml` + nginx 配置 + 前端镜像（postgres + backend + nginx）。
