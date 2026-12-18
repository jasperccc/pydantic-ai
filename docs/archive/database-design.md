# 数据库设计（PostgreSQL）

> 只用 PostgreSQL 一个库。**两套表互不越界**：会话正文/分支由 Harness 的 `PostgresConversationStore` 自动建表管理；业务数据由 SQLAlchemy + Alembic 管理。

## 0. 总原则

- 主键统一 UUID（`gen_random_uuid()`，PostgreSQL 13+ 内置）。
- 时间统一 `timestamptz`（UTC）。
- 金额用 `numeric(12,6)`，单位美元。
- 状态用 `text + CHECK`，不用数据库 enum（以后加状态方便）。
- 表名小写下划线、复数；每张表带 `created_at`，会变的带 `updated_at`。
- JSONB 只用在确实不固定的地方（审批参数、审计详情）。

## 1. Harness 自动管理的表（不要用 ORM 动）

`PostgresConversationStore(pool=..., table="step_persistence")` 首次使用时自动建表（前缀可改，默认 `step_persistence`）：

- `step_persistence_conv_records` —— 会话记录（conversation_id、scope、title、metadata、revision、head_id）
- `step_persistence_conv_entries` —— 消息树节点（保存分支结构）
- `step_persistence_conv_messages` —— 消息正文（按内容去重）
- `step_persistence_conv_branches` —— 各分支末端
- `step_persistence_media` —— 大块媒体外置存储

阶段 3 的 `PostgresStepStore`、预算的 `PostgresSpendStore` 也各自建表。**Alembic 不管这些表，我们的 ORM 也不映射它们。**

## 2. 业务表（阶段 1 建 4 张）

### 2.1 users（阶段 1 先插一条固定的 local 用户；阶段 2 启用注册登录）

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
```

### 2.2 conversations（会话的"外壳信息"，正文不在这里）

```sql
CREATE TABLE conversations (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),   -- 同时作为 Harness store 的 conversation_id
    user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    project_id    uuid,                                         -- 预留：阶段 4 项目制
    title         text NOT NULL DEFAULT '新会话',
    model         text NOT NULL,                                -- 如 deepseek:deepseek-chat
    agent_kind    text NOT NULL DEFAULT 'general' CHECK (agent_kind IN ('general')),
    workspace_ref text,                                         -- 阶段 1：本地目录名；阶段 2：沙箱引用
    status        text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    last_run_at   timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_conversations_user ON conversations (user_id, updated_at DESC);
```

### 2.3 runs（每回答一次 = 一条 run；成本、步数、状态都记这里）

```sql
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
```

### 2.4 files（用户上传的输入文件 + Agent 产出的交付物，用 kind 区分）

```sql
CREATE TABLE files (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    run_id          uuid REFERENCES runs(id) ON DELETE SET NULL,   -- 产出文件属于哪次 run
    kind            text NOT NULL CHECK (kind IN ('input', 'output')),
    path            text NOT NULL,                                 -- workspace 内相对路径：inputs/a.csv / outputs/report.md
    filename        text NOT NULL,                                 -- 展示名
    mime            text NOT NULL DEFAULT 'application/octet-stream',
    size_bytes      bigint NOT NULL DEFAULT 0,
    sha256          text,
    storage_key     text,                                          -- 阶段 2 对象存储 key；阶段 1 为 NULL（直接读 workspace）
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (conversation_id, kind, path)
);
CREATE INDEX idx_files_conversation ON files (conversation_id, kind, created_at);
```

## 3. 阶段 2 再加的表

### 3.1 approvals（审批记录，审计用）

```sql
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
```

### 3.2 audit_logs（谁在什么时候干了什么）

```sql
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

## 4. 阶段 4 预留（现在不建）

- `projects(id, user_id, name, created_at, updated_at)` —— 项目制工作区；`conversations.project_id` 到时候再加外键。
- `feedback(id, conversation_id, run_id, message_id, rating, comment, created_at)` —— 赞/踩，进评测集。

## 5. 关系图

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

## 6. 和 Harness 表的衔接

- **新建会话**：`INSERT INTO conversations` 拿到 UUID → 前端拿它当会话 `id` → 发消息时作为 `conversation_id`，并传 `conversation_scope = user_id` 给 `VercelAIAdapter`。会话正文/分支由 store 自动保存。
- **一轮结束（`on_complete`）**：`result.usage()` 写进 `runs`（tokens、成本、步数、耗时、trace_id）；扫描 workspace 的 `outputs/` 与 `files` 对账（新增/更新/删除）；更新 `conversations.last_run_at`。
- **标题**：阶段 1 用 `conversations.title`（默认"新会话"，取首条用户消息前 20 字也行）；之后可让适配器 `infer_name` 自动起标题再回写。
- **删除会话**：删 `conversations`（级联 runs / files / approvals）→ 调 `store.delete` 删 Harness 表 → 删 workspace 目录（阶段 2 是删沙箱）。
- **预算**：`SpendLimits` 用 `PostgresSpendStore`，它自己建表；`runs.cost_usd` 只用于展示和统计，不参与扣减。

## 7. SQLAlchemy 模型示例（conversations）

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

其他三张表（`User`、`Run`、`File`）按上面 DDL 一一对应写即可。

## 8. 常用查询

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
