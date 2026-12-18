# Python 后端设计

> 回答"Python 这边到底怎么写"：ORM、目录结构、配置、依赖、数据库访问方式。表结构细节见 [database-design.md](database-design.md)。

## 1. 技术栈总表

| 用途 | 选择 | 说明 |
|---|---|---|
| 运行时 | Python 3.13 | 和 Harness 要求（3.11+）兼容 |
| 包管理 | uv | `pyproject.toml` + `uv.lock`，锁死版本 |
| Web 框架 | FastAPI + Uvicorn | 异步；自带依赖注入和 OpenAPI 文档 |
| 校验与配置 | Pydantic v2 + pydantic-settings | 请求/响应模型；`.env` 读配置 |
| **ORM** | **SQLAlchemy 2.0（异步）+ Alembic** | 业务表用；Alembic 管迁移 |
| **数据库驱动** | **asyncpg** | 和 Harness 的 PostgreSQL 会话存储用同一个驱动 |
| Agent | `pydantic-ai-slim` + `pydantic-ai-harness` | 锁版本；UI 适配器需要 `[ui]` extra |
| 文件上传 | `python-multipart` | FastAPI 接收上传文件用 |
| 可观测 | `logfire`（或任意 OTLP） | 追踪每次模型/工具调用 |
| 测试 | pytest + pytest-asyncio + httpx | Agent 流程用 `TestModel` / `FunctionModel` 离线测 |
| 代码质量 | ruff（格式+检查）+ pyright（类型） | 提交前跑一遍 |

## 2. ORM 为什么选 SQLAlchemy 2.0 + Alembic

| 方案 | 结论 | 原因 |
|---|---|---|
| **SQLAlchemy 2.0（异步）+ Alembic + asyncpg** | **选它** | 最主流、异步成熟、迁移工具完善；Harness 的 Postgres 存储要 asyncpg 连接池，ORM 也用 asyncpg，一个驱动两边都能用 |
| SQLModel | 不选 | 写法更少，但异步和 Pydantic v2 配合的边角问题多、资料少；业务表不多，不值得冒险 |
| 手写 SQL + asyncpg | 不选 | 表少时也行，但迁移、关联查询、改表都要自己管，越往后越乱 |
| Tortoise ORM / peewee | 不选 | 生态和迁移能力不如 SQLAlchemy + Alembic |

**重要分工：两套表，各管各的**

- **Harness 的表**（会话记录、消息、分支、媒体）：`PostgresConversationStore` 首次使用时**自动建表**（表名前缀默认 `step_persistence`），**不要用 ORM 去动它们**，Alembic 也不管。
- **我们的业务表**（用户、会话元信息、运行记录、文件、审批、审计）：SQLAlchemy 模型 + Alembic 迁移。
- 两者用**同一个 PostgreSQL 库、同一个 asyncpg 连接池**（也可以各建一个池，连同一个库）。

## 3. 目录结构（`backend/`）

```
backend/
├── pyproject.toml
├── alembic.ini
├── alembic/
│   └── versions/                 # 迁移脚本（自动生成 + 手改）
├── app/
│   ├── main.py                   # FastAPI 实例、lifespan（建连接池/Agent）、路由挂载、异常处理
│   ├── config.py                 # pydantic-settings 读 .env
│   ├── db.py                     # asyncpg 池 + SQLAlchemy async engine/session
│   ├── models.py                 # ORM 表定义（对应 database-design.md）
│   ├── schemas.py                # Pydantic 请求/响应模型
│   ├── api/
│   │   ├── chat.py               # POST /api/conversations/{id}/chat（SSE）
│   │   ├── conversations.py      # 会话增删查
│   │   ├── files.py              # 上传 inputs、列出/下载 outputs
│   │   └── health.py
│   ├── services/
│   │   ├── agent_service.py      # 装配 Agent：模型 + Coder + 各能力 + instructions
│   │   ├── conversation_service.py
│   │   ├── run_service.py        # run 开始/结束落库、用量与成本
│   │   ├── file_service.py       # 上传落盘、扫描 outputs、登记 files 表
│   │   └── workspace_service.py  # 阶段 1 本地目录；阶段 2 换 Docker 沙箱
│   ├── agents/
│   │   ├── instructions.py       # 系统指令、outputs/ 交付约定
│   │   └── tools.py              # 自定义工具（如有）
│   └── workers/                  # 阶段 3：后台运行（先留空）
└── tests/
```

分层规则：**api 只做参数校验和调 service；service 写业务逻辑；models 只管表；Agent 的装配集中在 `agents/` 和 `services/agent_service.py`，不散落在路由里。**

## 4. 请求进来后 Python 侧发生什么

```
浏览器 POST /api/conversations/{id}/chat
  → api/chat.py：认证（阶段 1 固定 local 用户）→ 校验会话归属
  → VercelAIAdapter.dispatch_request(...)：加载会话历史、运行 Agent、转成 SSE
      → Agent（Coder + 能力）在 workspace 里调工具
      → on_complete 回调：写 runs 表（tokens/成本/耗时）→ 扫描 outputs/ 登记 files 表
  → SSE 流回到浏览器
```

`app/main.py` 骨架示意：

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
import asyncpg
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from pydantic_ai_harness.conversation_store import PostgresConversationStore

from app.config import settings
from app.api import chat, conversations, files, health
from app.services.agent_service import build_agent

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await asyncpg.create_pool(settings.database_dsn)          # 给 Harness 会话存储用
    engine = create_async_engine(settings.sqlalchemy_url)            # 给 SQLAlchemy ORM 用
    app.state.pg_pool = pool
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.state.conversation_store = PostgresConversationStore(pool=pool)
    app.state.agent = build_agent(settings)                          # 模型 + Coder + 能力
    yield
    await pool.close()
    await engine.dispose()

app = FastAPI(lifespan=lifespan)
for r in (chat.router, conversations.router, files.router, health.router):
    app.include_router(r, prefix="/api")
```

`app/api/chat.py` 骨架示意：

```python
@router.post("/conversations/{conversation_id}/chat")
async def chat(conversation_id: str, request: Request, user=Depends(current_user)):
    return await VercelAIAdapter.dispatch_request(
        request,
        agent=request.app.state.agent,
        sdk_version=6,
        conversation_store=request.app.state.conversation_store,
        conversation_scope=str(user.id),
        conversation_id=conversation_id,
        usage_limits=UsageLimits(request_limit=settings.request_limit),
        on_complete=record_run_and_files,     # services/run_service.py
    )
```

## 5. 数据库访问方式

- **依赖注入**：`get_session()` 每个请求给一个 `AsyncSession`；service 接收 session 参数，不自己 new 连接。
- **事务**：一次写操作一个事务（例如"写 run 结果 + 登记产物"放一起提交）；出错自动回滚。
- **迁移**：改表 = 改 `models.py` → `alembic revision --autogenerate` → 检查生成的脚本 → `alembic upgrade head`。**启动应用时不自动改表**，部署步骤里单独跑迁移。
- **URL 约定**：`DATABASE_URL=postgresql+asyncpg://app:app@postgres:5432/workbench`；Harness 用的 asyncpg DSN 由同一个地址转换而来（去掉 `+asyncpg`）。
- **时间**：统一 UTC，字段用 `timestamptz`；前端按本地时区显示。

## 6. 配置与密钥（`.env`）

用 `pydantic-settings` 定义一个 `Settings` 类，启动时校验必填项，缺了直接报"缺哪个变量"。

| 变量 | 示例 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | `sk-...` | 模型 key，只留在后端 |
| `DATABASE_URL` | `postgresql+asyncpg://app:app@postgres:5432/workbench` | 数据库连接 |
| `DEFAULT_MODEL` | `deepseek:deepseek-chat` | 默认模型 |
| `REQUEST_LIMIT` | `200` | 单次运行最多请求模型的次数（别用默认 50） |
| `DAILY_BUDGET_USD` | `2.0` | 每用户每日预算 |
| `WORKSPACE_ROOT` | `/data/workspaces` | 阶段 1 本地工作区根目录 |
| `MAX_UPLOAD_MB` | `20` | 上传大小上限 |

规则：`.env` 不进 git；代码里不出现任何 key；日志不打印 key。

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
    "pydantic-ai-slim[openai,ui]",              # openai 包同时支撑 DeepSeek 兼容接口；ui 提供 VercelAIAdapter
    "pydantic-ai-harness[coder,researcher,skills,cli]",  # 锁版本
    "logfire",
]

[dependency-groups]
dev = ["pytest", "pytest-asyncio", "httpx", "ruff", "pyright"]
```

## 8. Docker 里也用 uv

镜像构建不用 `pip install`，直接 `uv sync --frozen` 按 `uv.lock` 装：

```dockerfile
FROM ghcr.io/astral-sh/uv:latest AS uv
FROM python:3.13-slim
COPY --from=uv /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
CMD ["uv", "run", "--no-sync", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

> 说明：`uv` 负责装包和锁版本；它创建的隔离目录就是项目里的 `.venv/`（venv 是目录格式，不是另一个工具）。本机开发 `uv sync` / `uv add`，容器里 `uv sync --frozen`，全程不出现 `pip`、`requirements.txt`、`poetry`。

## 9. 测试与代码质量

- **单元测试**：service 层逻辑；Agent 流程用 `TestModel(custom_output_text=...)` 或 `FunctionModel` 离线跑，不花 API key。
- **接口测试**：`httpx.AsyncClient(transport=ASGITransport(app=app))` 调 `/api/*`。
- **数据库测试**：同一个 PostgreSQL 里建 `workbench_test` 库，每个用例用事务回滚；不 mock 数据库。
- **常用命令**：`uv sync`、`uv run uvicorn app.main:app --reload`、`uv run pytest`、`uv run ruff check . && uv run ruff format .`、`uv run pyright`。
- **日志**：标准 `logging`，Logfire 自动接管；关键打点：run 开始/结束、审批、工具错误、预算超限。

## 10. 阶段 1 的 Python 侧任务顺序

1. `backend/` 骨架 + `config.py` + `db.py`（asyncpg 池、SQLAlchemy engine、会话依赖）。
2. `models.py` + 第一版 Alembic 迁移（建 users / conversations / runs / files 四张表，插入 local 用户）。
3. `agents/instructions.py` + `services/agent_service.py`（DeepSeek + Coder + WebSearch + Permissions + SpendLimits）。
4. `api/conversations.py`、`api/chat.py`（接 `VercelAIAdapter`，先验证流式文字跑通）。
5. `api/files.py`（上传到 `inputs/`；列出/下载 `outputs/`）+ `run_service.py` 落库。
6. `docker-compose.yml`（postgres + backend + frontend/nginx）。
