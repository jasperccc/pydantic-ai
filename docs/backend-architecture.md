# 后端架构与分层规则

> 代码在 `backend/app/`。改后端前先看这一页；目录树见 [backend.md](backend.md) §3。

## 1. 五层与依赖方向

| 层 | 目录 | 负责 | 不负责 |
|---|---|---|---|
| 接口层 | `app/api/` | 路由、HTTP 参数解析、`Depends` 组装、请求/响应模型、调用用例 | 业务判断、直接查库、拼 SQL |
| 应用层 | `app/application/` | 用例编排、权限归属校验、**事务边界（唯一 commit 的地方）**、端口定义 | 具体 SQL、文件 IO、第三方 SDK 细节 |
| 领域层 | `app/domain/` | 纯规则：命名、配额、标题、计价、领域异常 | 任何 IO / DB / FastAPI |
| 适配层 | `app/infra/` | 实现端口：SQLAlchemy repository、UnitOfWork、LocalStorage、AgentFactory、Harness 适配、会话锁 | 业务规则、HTTP 概念 |
| 横切 | `app/core/` | 配置、错误码与异常处理器、可观测性 | 业务逻辑 |

依赖规则：

- `api → application → domain`；`infra → application.ports / domain`。
- `api` 不直接 import `infra.db.models` 以外的 infra 实现；**`infra` 不许 import `api`**。
- 组装只发生在 `app/main.py`（lifespan 建基础设施放进 `app.state`）和 `app/api/deps.py`（把实现注入用例服务）。
- 领域/应用层需要 ORM 类型时只在 `TYPE_CHECKING` 下引用，运行时不依赖 `infra`。

## 2. 端口与实现（`app/application/ports.py`）

| 端口（Protocol） | 实现（infra） | 说明 |
|---|---|---|
| `UnitOfWork`（含 `users / conversations / runs / files` repository） | `infra/db/uow.py` → `SqlAlchemyUnitOfWork` | 一次工作单元；repository 只 `add/get/list/delete/flush`，**不 commit** |
| `Storage` | `infra/storage/local.py` → `LocalStorage` | 工作区读写、产物扫描、打包 zip；返回字节/元数据，**不暴露本地路径给 api** |
| `Locks` | `infra/locks.py` → `ConversationLocks` | 同一会话同一时刻只允许一个 run；忙时抛 `ConversationBusy` |
| `AgentFactory` | `infra/agents/registry.py` → `AgentRegistry` | 按会话缓存 Agent（LRU 上限 100），内部调 `factory.build_agent` |
| `ConversationHistory` | `infra/harness/store.py` → `HarnessConversationHistory` | 封装 `PostgresConversationStore` 与 `VercelAIAdapter.dump_messages` |

## 3. 事务规则

- repository 方法不 commit；用例在 `application/` 里显式 `await uow.commit()`，一个用例一个事务。
- 请求级用例用 `deps.get_uow()` 提供的 UoW（请求结束自动关闭）。
- 流式对话的 `on_complete` / 取消 / 失败发生在请求 session 之外，由 `RunService` 自己开 UoW（`lambda: SqlAlchemyUnitOfWork(SessionLocal)`），并且 `complete` 把「写 run + 更新会话标题/last_run_at + 对账 files」放在**同一个事务**提交。
- 删除会话：先删 Harness store（失败仅告警）→ drop agent/lock → 删 DB 行 → commit → 删工作区目录。

## 4. 错误处理

- 业务错误统一抛 `app/domain/errors.py` 里的 `AppError` 子类（带 `code / message / status_code`），由 `core/errors.py` 注册的处理器转成 `{"code", "message"}`。
- 路由里不再手写 `HTTPException(detail={"code": ...})`；`StarletteHTTPException`、`RequestValidationError`、未捕获异常也统一成同一格式。
- 错误码集中在 `core/errors.py::ErrorCode`。

## 5. 对话流（chat）的职责划分

- `api/routers/chat.py`：只做「取 session → 调 `VercelAIAdapter.dispatch_request` → 失败时 `abort` → 包装 `body_iterator`」。
- `application/chat_service.py`：
  - `begin()`：校验会话归属 → 加会话锁 → 建 run → 取 agent；任一步失败回滚锁并标记 run 失败。
  - `complete()`：转交 `RunService.complete`。
  - `abort()`：dispatch 失败时标记 run 失败并释放锁。
  - `wrap_stream()`：流正常结束/异常/取消/断连分别落 run 状态；**先释放锁再做落库**，避免客户端收到 `finish` 后立刻发审批/追问被误判 409。

## 6. 测试分层

| 层 | 方式 | 例子 |
|---|---|---|
| domain | 纯函数单测 | `tests/test_domain.py` |
| application | 用 `tests/fakes.py` 的内存假 UoW/History/Agents，不连库 | `test_file_service.py`、`test_conversation_service.py`、`test_chat_service.py` |
| infra | 真实 PostgreSQL（阶段 2 补 repository 集成测试） | 目前锁用单测覆盖：`test_locks.py` |

命令：`cd backend && uv run pytest`、`uv run ruff check app tests alembic`、`uv run ruff format app tests alembic`。

## 7. 新增一个功能的清单

1. 规则/错误 → `domain/`；新错误码 → `core/errors.py::ErrorCode`。
2. 需要新数据访问 → 先在 `application/ports.py` 加 repository 方法，再在 `infra/db/repositories/` 实现。
3. 用例 → `application/xxx_service.py`，通过构造函数拿 UoW 与端口，自己 `commit`。
4. 新基础设施 → `infra/` 实现对应 Protocol，在 `main.py` 的 lifespan 创建、放进 `app.state`。
5. 路由 → `api/routers/`，只做参数解析和调用；新依赖在 `api/deps.py` 提供。
6. 测试：domain 纯函数 + application 假实现；最后 `docker compose up -d --build` 回归。
