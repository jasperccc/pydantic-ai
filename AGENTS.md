# AGENTS.md · Throughline（From intent to deliverable）

给所有 coding agent 的项目约定。动手前先读 `docs/README.md`（一页纸），再按需读对应文档。

## 文档地图

- `docs/design.md` —— 产品交互约定（A）、Agent 行为（B）、成本、失败、安全（G）、验收（F）
- `docs/roadmap.md` —— 阶段 0–4，当前做哪一期看这里
- `docs/backend.md` —— Python 工程、数据库表 DDL、部署（nginx / Docker）
- `docs/backend-architecture.md` —— 后端分层规则（api / services / repositories / models / dependencies / core / utils，事务、错误、测试、新增功能清单）—— **改后端代码前必读**
- `docs/frontend.md` —— 界面规范 + 前端目录结构与状态规则（tokens、组件、交互、动效、质量门禁）—— **写任何前端代码前必读**
- `docs/decisions.md` —— 唯一决策记录；不要擅自违反，要改先改这里并记变更
- `docs/archive/` —— 旧版文档备份，不要参考
- `deploy/` —— `nginx/nginx.conf`（默认 HTTP，compose 只读挂载整个 `deploy/nginx` 目录进 nginx 容器：托管 `dist/` + 反代 `/api/` 到 `backend:8000`）与 `https/nginx.conf`（HTTPS 覆盖配置，证书放 `deploy/https/certs/` 不进 git，配合根目录 `docker-compose.https.yml` 使用）；`Dockerfile` 仍在 `backend/`、`frontend/` 各自目录里

## 硬性规则

- 包管理只用 **uv**（后端）和 **npm**（前端，锁文件 `package-lock.json`；本机 pnpm 装依赖会报 EIO，不要用 pnpm / yarn / bun）。
- 不提交、不打印 `.env` 与任何密钥；日志不打印 key。
- 一个事实只写在一个文档里；改行为先改文档。
- 阶段 2 已实现：登录与多用户隔离、每会话 Docker 沙箱、权限规则细化与审批超时/记住、每用户并发上限、安全加固（Guardrails + 提示注入拦截 + 上传扫描）、产物短时效签名下载、审计日志、暗色主题/重新生成/多模型、HTTPS/备份/健康检查/CI（详见 `docs/roadmap.md`）。
- 沙箱镜像在 `sandbox/Dockerfile`，`docker compose up -d --build` 会通过 `sandbox` 服务自动构建 `workbench-sandbox:local`；改了 `sandbox/Dockerfile` 后同样用 compose 重建镜像。backend 依赖挂载的 `/var/run/docker.sock`（仅本机/可信内网）。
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

# 本地访问统一走 nginx（唯一对外 80；静态 dist 直接由它托管，/api/ 反代到 Docker 内网 backend:8000）
docker compose up -d --build                 # http://localhost

# 数据库备份 / 健康检查 / HTTPS（证书放 deploy/https/certs/，详见 docs/backend.md §10）
scripts/backup_db.sh
docker compose ps && curl -fsS http://localhost/api/health
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d
```
