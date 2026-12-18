# AGENTS.md · 通用任务工作台

给所有 coding agent 的项目约定。动手前先读 `docs/README.md`（一页纸），再按需读对应文档。

## 文档地图

- `docs/design.md` —— 产品交互约定（A）、Agent 行为（B）、成本、失败、安全（G）、验收（F）
- `docs/roadmap.md` —— 阶段 0–4，当前做哪一期看这里
- `docs/backend.md` —— Python 工程、数据库表 DDL、部署（nginx / Docker）
- `docs/backend-architecture.md` —— 后端分层规则（api / services / repositories / models / dependencies / core / utils，事务、错误、测试、新增功能清单）—— **改后端代码前必读**
- `docs/frontend.md` —— 界面规范 + 前端目录结构与状态规则（tokens、组件、交互、动效、质量门禁）—— **写任何前端代码前必读**
- `docs/decisions.md` —— 唯一决策记录；不要擅自违反，要改先改这里并记变更
- `docs/archive/` —— 旧版文档备份，不要参考
- `deploy/` —— 只放 nginx 配置：`nginx/gateway/nginx.conf`（入口网关：`/` → `frontend:80`、`/api/` → `backend:8000`）、`nginx/frontend/nginx.conf`（前端静态站），compose 分别只读挂载进对应容器；`Dockerfile` 仍在 `backend/`、`frontend/` 各自目录里

## 硬性规则

- 包管理只用 **uv**（后端）和 **npm**（前端，锁文件 `package-lock.json`；本机 pnpm 装依赖会报 EIO，不要用 pnpm / yarn / bun）。
- 不提交、不打印 `.env` 与任何密钥；日志不打印 key。
- 一个事实只写在一个文档里；改行为先改文档。
- 阶段 1 只做单用户（`user_id="local"`）、本地 `LocalWorkspace`、固定 DeepSeek 模型；其它功能看 `docs/roadmap.md` 的"明确不做"。
- 会话历史/分支由 Harness 的 `PostgresConversationStore` 管理，不要用 ORM 去动 Harness 自动建的表（前缀 `step_persistence`）。

## 前端质量门禁

1. 写前对照 `docs/frontend.md` 的 tokens 与组件规范，并参考 `.skills/frontend-design/SKILL.md`。
2. 写完运行 `npx impeccable detect frontend/src/`（0 条 P0/P1 才算过）并对照 `.skills/web-design-guidelines/SKILL.md` 自查。
3. 禁止：紫色渐变、霓虹光晕、玻璃拟态满屏、emoji 图标、卡片套卡片、`transition: all`、用 Inter 渲染中文。

## 常用命令

```bash
# 后端
cd backend && uv sync && uv run uvicorn app.main:app --reload --port 8000
cd backend && uv run pytest

# 前端
cd frontend && npm ci
cd frontend && npm run build                 # 类型检查 + 产物构建
cd frontend && npm test                      # vitest（lib/ 纯函数）

# 本地访问统一走入口 nginx（唯一对外 80；/ → frontend:80，/api/ → backend:8000，都在 Docker 内网）
docker compose up -d --build                 # http://localhost
```
