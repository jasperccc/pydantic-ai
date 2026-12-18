# 待拍板清单（之前文档没覆盖到的细节）

> 用法：每条都给了我的推荐。你回"全部同意"即可；想改哪条就回"编号 + 改成什么"，例如"B4 不预装 pandas；E1 加 HTTPS"。

## A. 产品与交互

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| A1 | 首次打开 / 空状态 | 放 3 个示例任务卡片（分析表格出报告、调研写报告、写个小工具）+ 一句话能力边界 + 上传提示 |
| A2 | 会话标题 | 自动：取首条用户消息前 20 字；阶段 1 不做手动改名 |
| A3 | 重新生成 / 编辑消息 | 阶段 1 不做；阶段 2 做"重新生成"（Harness 自带分支能力） |
| A4 | 模型选择 | 阶段 1 固定 DeepSeek 一个模型，界面不放下拉；阶段 2 再加多模型选择 |
| A5 | 回答语言 | 跟随用户语言，默认中文（写进系统指令） |
| A6 | 产物预览范围 | md / txt / csv / png / svg / pdf 可预览，其余只下载；超过 5MB 或 2000 行只给下载 |
| A7 | 移动端 / 暗色主题 | 阶段 1 都不做：桌面优先（≥1280px），亮色主题 |
| A8 | 键盘操作 | Enter 发送、Shift+Enter 换行；停止用按钮，不设快捷键 |

## B. Agent 行为

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| B1 | 系统指令初稿 | 中文、先读 inputs/ 再动手、交付物必须写 outputs/、结束按"做了什么 / 产物在哪 / 还有什么没完成"三段汇报、引用来源、不编造、失败直说 |
| B2 | workspace 目录约定 | `inputs/` 只读放上传文件、`outputs/` 放交付物、其余是草稿区；会话创建时自动建好 |
| B3 | Agent 工具终版（阶段 1） | `Coder` 自带 7 个（read_file / write_file / edit_file / list_files / grep / shell / delegate_task）+ WebSearch + WebFetch，不加别的 |
| B4 | Agent 的 Python 环境（阶段 1） | 用 `uv add` 预装进 backend 依赖：pandas、matplotlib、openpyxl、python-docx、pypdf、beautifulsoup4、requests；Agent 的 shell 直接用项目 `.venv` 里的 python |
| B5 | 子 Agent 展示 | 阶段 1 只显示一个可折叠的"委派子任务"卡片，不展开内部步骤 |
| B6 | Agent 需要用户补充信息 | 阶段 1 就在回复里提问并结束本轮，等用户回答；阶段 3 再做 AskUser 选择题卡片 |
| B7 | 产物收集规则 | 递归扫描 `outputs/`，忽略隐藏文件；单文件 ≤100MB；同名覆盖（更新 files 表）；不做历史版本 |
| B8 | 上下文快满的提示 | 沿用 `Coder` 默认压缩；前端显示占用，超过 80% 提示"建议开新会话" |

## C. 后端与数据

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| C1 | 错误格式 | REST 统一返回 `{"code": "...", "message": "..."}` + HTTP 状态码；SSE 流内错误走协议错误块 |
| C2 | 新建会话时机 | 点"新建会话"立刻建空会话拿到 UUID；发首条消息后自动改标题；空会话可删 |
| C3 | 文件上传规则 | 白名单 pdf / csv / xlsx / txt / md / png / jpg；单文件 ≤20MB；每会话 ≤10 个、累计 ≤200MB；存 `inputs/文件名`，重名加 `-2`；上传即登记 files 表 |
| C4 | 同一会话并发 | 同时只允许一个 run：前端发送中禁用输入，后端内存锁兜底（单进程）；阶段 2 换 Redis/数据库锁 |
| C5 | 阶段 1 的"停止" | 断开连接；runs 表标记 `cancelled`；本轮历史不保存，用户可重发 |
| C6 | 成本记录 | `on_complete` 用 `result.usage()` 取 tokens，用 genai-prices 算美元写进 runs；算不出记 0 并打日志 |
| C7 | 启动顺序 | compose 等 postgres 健康检查通过再起 backend；backend 启动脚本先跑 `alembic upgrade head` 再起 uvicorn |

## D. 前端

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| D1 | 渲染依赖 | react-markdown + remark-gfm + rehype-highlight（流式节流 50ms）；TanStack Query 管会话/文件；Zustand 管界面状态 |
| D2 | 工具卡片样式 | 6 种：shell（命令行 + 输出折叠）、write_file（路径 + 行数）、edit_file（diff）、read_file/grep（摘要折叠）、web_search/web_fetch（来源列表）、delegate_task（折叠卡片）；其余 JSON 折叠 |
| D3 | 审批卡片 | 显示命令 / 参数 / 原因 + 批准 / 拒绝 / 本次会话总是允许 + 10 分钟倒计时自动拒绝 |
| D4 | 产物面板 | `outputs/` 列表 + 预览 + 单个下载 + "全部下载"（后端打包 zip） |
| D5 | 断线处理（阶段 1） | 显示"连接断开，点此重试"并重发上一条；阶段 3 再做自动重连 |
| D6 | 前端类型 | 手写少量 TypeScript 类型，不引入 OpenAPI 代码生成 |

## E. 部署

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| E1 | compose 服务 | 3 个：nginx（对外 80，托管前端静态文件 + 反代 /api）、backend（8000 仅内部）、postgres（5432 仅内部或绑 127.0.0.1） |
| E2 | nginx 关键配置 | `proxy_buffering off`、`proxy_read_timeout 3600s`、`client_max_body_size 25m`、HTTP/1.1 |
| E3 | 镜像构建 | backend：python:3.13-slim + uv 多阶段；frontend：node:22-alpine 构建后把 dist 交给 nginx:alpine |
| E4 | 数据卷与配置 | 命名卷 `pgdata`、`workspaces`；`.env` 用 env_file 注入，不进镜像 |
| E5 | 访问方式 | 本地 `http://localhost`，不做 HTTPS；阶段 2 上线再加证书 |

## F. 验收与质量

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| F1 | 验收任务具体化 | 阶段 0 写 `docs/acceptance-tasks.md`：T1–T5 各自的输入文件、提示词、期望产物 |
| F2 | 自动化验收 | 阶段 1 写 `scripts/acceptance.py` 半自动跑 T1–T5 并打印结果 |
| F3 | 测试分层 | 单测/接口用 TestModel 离线跑；真模型只用于验收任务；CI 阶段 2 再加 |
| F4 | 日志 | stdout + Logfire；阶段 1 不建 audit_logs 表 |

## G. 安全

| 编号 | 事项 | 我的推荐 |
|---|---|---|
| G1 | 上传与路径安全 | 文件名清洗；文件接口只接受 workspace 内相对路径，规范化后校验前缀，防路径穿越 |
| G2 | 密钥处理 | `.env` 权限 600、进 .gitignore、不进镜像、不打印日志；模型 key 只留在后端 |
| G3 | 阶段 1 的暴露范围 | 只在本机可信环境跑（`LocalWorkspace` 不是沙箱），不暴露公网；对外开放必须先做完阶段 2 |
| G4 | 提示注入 / 内容安全 | 阶段 2 上 `PromptInjectionDefender` + `Guardrails`；阶段 1 靠"本机可信 + 危险操作审批" |

## 重点说明（为什么这么推荐）

- **B4 预装库**：不预装的话，Agent 想做"数据分析出图表"只能临时装包（`uv pip install`），既慢又要走审批；用 `uv add` 预装好开箱即用。阶段 2 的沙箱镜像同样要装这些，外加中文字体 `fonts-noto-cjk`（否则 matplotlib 画中文是方块）。
- **C4 并发锁**：同一个会话两个请求同时跑会互相覆盖历史；先内存锁够用，多进程时再换 Redis。
- **G1 路径安全**：`GET /api/artifacts?path=../../.env` 这种请求必须被挡住；所有路径先规范化再判断是否在 workspace 内。
- **E2 nginx**：不关 `proxy_buffering`，SSE 会被 nginx 攒着一起发，打字机效果就没了。
- **F1 验收任务**：没有固定任务就没有"做完"的标准，每一期都不知道算不算成功。
