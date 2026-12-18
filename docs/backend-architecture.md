# 后端架构与分层规则

> 代码在 `backend/app/`。改后端前先看这一页；目录树见 [backend.md](backend.md) §3。

## 1. 目录与依赖方向

| 层 | 目录 | 负责 | 不负责 |
|---|---|---|---|
| 接口层 | `app/api/` | 路由、HTTP 参数解析、调 service、转响应 | 业务判断、拼 SQL、直接碰 repository |
| 依赖注入 | `app/dependencies/` | `get_db`、`current_user`、组装各 service | 业务逻辑 |
| 业务层 | `app/services/` | 用例编排、归属校验、**事务边界（唯一 commit 的地方）**、锁、流式收尾 | SQL、文件 IO、第三方 SDK 细节 |
| 数据访问 | `app/repositories/` | 一个资源一个类，构造时拿 `db`；只做查询 / `add` / `delete` / `flush`，**不 commit** | 业务规则、HTTP 概念 |
| 表结构 | `app/models/` | SQLAlchemy ORM 表（`Base` + user / conversation / run / file） | 查询逻辑 |
| 请求响应模型 | `app/schemas/` | Pydantic 模型 | 数据库 |
| 数据库连接 | `app/db/session.py` | `engine` + `SessionLocal` | — |
| 横切 | `app/core/` | `config`、`exceptions`（AppError 子类 + ErrorCode）、`exception_handlers`、`observability` | 业务逻辑 |
| 外部能力 | `app/agents/`、`app/sandbox/`、`app/storage/`、`app/harness/`、`app/locks.py` | agent 构建与缓存、Docker 沙箱、工作区存储、harness 会话存储适配、会话锁 | 业务规则 |
| 纯函数 | `app/utils/` | 命名、标题、计价、文件规则 | 任何 IO / DB / FastAPI |

依赖方向（`tests/test_architecture.py` 用 ast 守着）：

- `api → services → repositories → models`；`dependencies` 负责把 db 和外部能力注入 service。
- `services` 不 import `fastapi` / `api` / `dependencies`；`repositories` 不 import `services` / `api`；`utils` 不 import 业务层。
- `api` 不直接 import `repositories`。
- 组装只在两处：`app/main.py`（lifespan 建外部能力放进 `app.state`）和 `app/dependencies/services.py`（把 db、repo、外部能力交给 service）。
- 路由统一在 `app/api/api.py` 聚合，`main.py` 只 `include_router(api_router, prefix="/api")`。

## 2. 事务规则

- repository 不 commit；service 在用例结束时 `await self._db.commit()`，一个用例一个事务。
- 普通接口：`get_db` 每个请求一个 session（`app/dependencies/database.py`），service 构造时拿到 `db` 和需要的 repository。
- 流式对话：`on_complete` / 取消 / 失败发生在请求 session 之外，`RunService` 拿的是 `SessionLocal` 工厂，每个方法 `async with self._session_factory() as db` 自己开短事务；`complete` 把「写 run + 更新会话标题 / last_run_at + 对账 files」放在**同一个事务**提交。
- 删除会话：先删 Harness store（失败仅告警）→ drop agent / lock → 删 DB 行 → commit → 销毁沙箱容器（失败仅告警）→ 删工作区目录。

## 3. 外部能力（没有 Protocol 抽象）

| 模块 | 类 | 说明 |
|---|---|---|
| `app/storage/local.py` | `LocalStorage` | 工作区读写、产物扫描（忽略隐藏文件/`__pycache__`/`.pyc`）、打包 zip；`StoredOutput` 也定义在这里 |
| `app/sandbox/docker.py` | `DockerSandbox` | 封装 harness `DockerContainer`：按会话构造 capability（镜像、资源限额、工作区卷子路径挂载）、销毁/检查/列出容器 |
| `app/sandbox/refs.py` | `format_ref` / `parse_ref` / `ref_from_result` | 数据库 `workspace_ref` 文本（`docker:<容器名>`）与 `WorkspaceRef` 互转 |
| `app/locks.py` | `ConversationLocks` | 同一会话同一时刻只允许一个 run；忙时抛 `ConversationBusy`；`is_locked()` 供回收任务跳过正在跑的会话 |
| `app/agents/factory.py` | `build_spend_limits` / `build_agent` | 进程级 `SpendLimits`（`PostgresSpendStore`）；按 workspace capability（`DockerContainer`）与 `DailyBudget` 装配 Agent（含 `ReportToolErrors`、`BudgetWrapUp`） |
| `app/agents/budget_wrap_up.py` | `BudgetWrapUp` | 继承 `WrapUpAtLimits`，用当日剩余预算与 `BUDGET_RESERVE_USD` 软预测触发收尾 |
| `app/agents/registry.py` | `AgentRegistry` | 按会话缓存 Agent（LRU 上限 100），内部调 `factory.build_agent(sandbox.capability(cid), budget)` |
| `app/services/sandbox_reaper.py` | `SandboxReaper` | lifespan 里起的定时任务：回收闲置会话容器（清空 `workspace_ref`）与无主孤儿容器；工作区文件保留在卷里 |
| `app/harness/store.py` | `HarnessConversationHistory` | 封装 `PostgresConversationStore` 与 `VercelAIAdapter.dump_messages` |
| `app/harness/budget.py` | `DailyBudget` | 读 `SpendLimits.status()` 算当日剩余美元（`remaining_usd()`） |

service 构造参数直接标注这些具体类；测试传入 `tests/fakes.py` 里的假对象（鸭子类型），不需要 Protocol 文件。

认证相关：`services/auth_service.py`（注册/登录/会话校验/退出）配 `repositories/auth_session_repository.py`；`dependencies/auth.py` 的 `current_user` 从 HttpOnly Cookie 取 token 调 `AuthService.authenticate`，失败抛 `Unauthenticated`（401）。所有会话/文件/聊天 service 都按传入的 `user_id` 校验归属，越权统一 404。

## 4. 错误处理

- 所有业务错误都在 `app/core/exceptions.py`：`AppError` 基类（`code / message / status_code`）+ 子类（`ConversationNotFound`、`ConversationBusy`、`FileTooLarge` …）+ `ErrorCode`。
- `app/core/exception_handlers.py` 把 `AppError`、`StarletteHTTPException`、`RequestValidationError`、未捕获异常统一转成 `{"code", "message"}`。

## 5. 对话流（chat）的职责划分

- `api/chat.py`：只做「取 session → 调 `VercelAIAdapter.dispatch_request` → 失败时 `abort` → 包装 `body_iterator`」。
- `services/chat_service.py`：
  - `begin()`：校验会话归属 → 加会话锁 → 查当日剩余预算，低于 `MIN_RUN_BUDGET_USD` 抛 `BudgetExhausted`（429，不建 run，释放锁）→ 建 run → 取 agent → 解析 `conversations.workspace_ref` 并检查沙箱容器是否还在（在就传 ref 续用；没有/不在了传 `'new'` 强制新建，不能传 `None`，否则会沿用历史消息里的旧 ref）；任一步失败释放锁并标记 run 失败。
  - `complete()`：转交 `RunService.complete`。
  - `abort()`：dispatch 失败时标记 run 失败并释放锁。
  - `wrap_stream()`：流正常结束 / 异常 / 取消 / 断连分别落 run 状态；**先释放锁再做落库**，避免客户端收到 `finish` 后立刻发审批 / 追问被误判 409。

## 6. 测试分层

| 层 | 方式 | 例子 |
|---|---|---|
| utils / 纯函数 | 纯函数单测 | `tests/test_utils.py` |
| services | `tests/fakes.py` 的 `FakeDb` + 假 repo / history / agents，不连库 | `test_file_service.py`、`test_conversation_service.py`、`test_chat_service.py` |
| 外部能力 | 单测（阶段 2 补 repository 集成测试） | `test_locks.py`、`test_budget.py`、`test_budget_wrap_up.py`、`test_storage.py`、`test_auth_service.py`、`test_passwords.py`、`test_sandbox.py`、`test_sandbox_reaper.py` |
| 分层约束 | ast 检查 import 方向 | `test_architecture.py` |

命令：`cd backend && uv run pytest`、`uv run ruff check app tests alembic`、`uv run ruff format app tests alembic`。

## 7. 新增一个功能的清单

1. 纯规则 / 常量 → `utils/`；新错误 → `core/exceptions.py`（加 `ErrorCode` + `AppError` 子类）。
2. 表 → `models/`，改表加 alembic 迁移（`uv run alembic revision --autogenerate -m "..."`）。
3. 数据访问 → `repositories/xxx_repository.py`（构造拿 `db`，不 commit）。
4. 用例 → `services/xxx_service.py`（构造拿 `db` + repo + 需要的外部能力，自己 commit）。
5. 请求 / 响应 → `schemas/xxx.py`；路由 → `api/xxx.py`，在 `api/api.py` 注册。
6. 依赖组装 → `dependencies/services.py` 加一个 `get_xxx_service`。
7. 测试：纯函数 + service 假实现 + `uv run pytest`；最后 `docker compose up -d --build` 回归。
