# 前端设计规范（UI / 交互 / 质量门禁）

> 目标：对标 Codex、Apple HIG、Google Antigravity、Linear、Vercel 那种大厂产品质感——克制、精密、有秩序、动效短而准，一眼不像 AI 糊出来的。产品交互约定（A 组）见 [design.md](design.md)。

## 1. 气质与反 AI 味禁止清单

大厂工具界面的共同点：**黑白灰为主 + 一个强调色**；层级靠字号/字重/间距/1px 细线，不靠渐变和阴影；正文 13–14px、密度适中；动效只动 `opacity` / `transform`、120–240ms；空状态/加载/失败/焦点/键盘/暗色全想到。

**禁止**（写代码时对照）：紫色/蓝色渐变背景、霓虹光晕、玻璃拟态满屏、emoji 当图标、卡片套卡片、每个卡片大圆角 + 灰阴影、标题上方小号全大写眉标、标题里单独染一个词、无意义的 01/02/03 编号、假数据/假头像/假 logo、用 Inter 渲染中文（必须显式写中文字体栈）、`transition: all`。

## 2. 设计类 Skill（调研结论）

这些 skill 是给 AI coding agent 看的"设计手册"，不改产品代码。调研原文见 `archive/frontend-design.md`。

| Skill | 来源 | 用途 | 结论 |
|---|---|---|---|
| **frontend-design** | Anthropic 官方 | 定审美方向：先出设计计划再写代码，明确避开"AI 生成感" | 主选：做新页面前先过它 |
| **impeccable** | pbakaus（开源） | 针对已有界面迭代：`critique` / `audit` / `polish` / `typeset` / `layout` / `animate` / `live` 等 24 个命令 + 63 条规则的反 AI 味扫描器 `npx impeccable detect`（可进 CI） | 主选：每个界面做完必须过它 |
| **web-design-guidelines** | Vercel Labs | 100+ 条审查清单：键盘、焦点、动效、布局、表单、暗色、性能、无障碍 | 主选：审查用 |
| Taste Skill 2.6 | Leonxlnx（MIT） | 选布局、写文案、浏览器实测；内置 20 种仪表盘方向 | 可选：做仪表盘时参考 |
| Hallmark | Together AI（MIT） | 50 套主题、四步流程、Floor/Reflex/Finish 三层规则 | 备选：偏营销落地页，不做工作台；只借它的三层规则思想 |

```bash
# 开工时安装并写进 AGENTS.md："写前端前先读 docs/frontend.md 和 .skills/frontend-design/SKILL.md"
npx skills add anthropics/skills --skill frontend-design
npx impeccable install          # 装好后跑 /impeccable init 和 /impeccable document
npx skills add https://github.com/vercel-labs/agent-skills --skill web-design-guidelines

# 不依赖 agent 的扫描（进 CI / pre-commit）
npx impeccable detect frontend/src/
```

## 3. 目录结构与状态规则（当前实现）

```
frontend/src/
├── main.tsx / App.tsx        # 入口；App = QueryClientProvider + ErrorBoundary + AppShell
├── index.css                 # 设计 tokens（亮/暗）、字体、动画、Markdown 样式
├── api/                      # 只负责 HTTP：client.ts（ApiError / request / errorMessage / chatFetch）
│                             # auth.ts / config.ts / conversations.ts / files.ts / types.ts
├── queries/                  # TanStack Query：keys.ts + useMe/useLogin/useRegister/useLogout /
│                             # useConfig / useConversations / useConversation / useConversationMessages /
│                             # useFiles / useUploadFile / useFileText
├── hooks/                    # 组件无关逻辑：useActiveConversation（URL ?c= 同步）、
│                             # useAutoScroll、useChatSession（useChat + 结束后刷新）
├── lib/                      # 纯函数：utils（cn）、format、parts、csv（均配 *.test.ts）
└── components/
    ├── ui/                   # 无业务基础件：Button / IconButton / Spinner / ErrorState /
    │                         # ErrorBanner / ConfirmDialog / ErrorBoundary
    ├── auth/                 # AuthPage（登录/注册切换）
    ├── layout/               # 三栏外壳：AppShell / Sidebar / TopBar
    ├── chat/                 # ChatView / MessageList / MessageItem / Composer / Deliverables /
    │                         # ToolTimeline / toolRenderers / DiffView / ApprovalCard /
    │                         # ReasoningBlock / Markdown / EmptyState
    └── workspace/            # WorkspacePanel / FileList / FilePreview / CsvTable
```

**依赖方向**：`components → hooks / queries → api`、`components → lib`；`api` 不 import `queries` / `components`，`queries` 不 import `components`，`lib` 不依赖 React。组件之间优先复用 `ui/`，跨功能复用走 `lib/` 或 `hooks/`。路径别名 `@/` 指向 `src/`（vite `resolve.alias` + tsconfig `paths`）。

**接口访问**：前端只发同源相对路径 `/api/...`，不写后端地址。开发与部署都通过 `http://localhost` 访问：nginx 容器同时托管静态 `dist/` 并把 `/api/` 反代到 Docker 内网的 `backend:8000`（`deploy/nginx/nginx.conf`）；`vite.config.ts` 只保留构建配置（插件 + `@` 别名），不放本地 dev proxy。`npm run dev` 仅用于无接口的静态界面预览。

**三条状态规则**：

1. **服务端状态只走 TanStack Query**，不要在组件里 `useEffect + fetch`。queryKey 统一在 `queries/keys.ts`：`['config']`、`['conversations']`、`['conversation', id]`、`['messages', id]`、`['files', id]`、`['fileText', fileId]`。写操作走 `useMutation`，成功后更新或 invalidate 对应 key。会话列表为空时由 `fetchConversations` 自动建一个，不额外写启动 effect。
2. **流式对话只认 `useChat`**（封装在 `hooks/useChatSession.ts`）：消息数组由 `useChat` 持有，不放进 Query 缓存；`onFinish` 只 invalidate `conversations` / `conversation(id)` / `files(id)`，**不 invalidate `messages`**。`useConversationMessages` 用 `gcTime: 0`，离开会话即丢缓存，切回来重新拉取，避免把旧初始消息喂给 `useChat`。
3. **UI 状态留在组件局部**：当前会话 ID 由 `useActiveConversation` 同步到 URL `?c=`（可刷新/分享）；侧栏与工作区开关、选中文件、输入框、拖拽态都是局部 `useState`，不进全局 store。

**改前端时**：新增接口先写 `api/*.ts`，再加 `queries` hook，最后在组件里用；新增工具渲染分支改 `components/chat/toolRenderers.tsx`；纯函数放 `lib/` 并补 `vitest` 单测（`npm test`）。

## 4. 组件与依赖选型

> 下表是选型记录；「实际」列是当前代码的真实情况。

| 用途 | 选型 | 实际 |
|---|---|---|
| 基础组件 | shadcn/ui（Radix + Tailwind） | 未引入，手写在 `components/ui/`（Button / IconButton / Spinner / ErrorState / ErrorBanner / ConfirmDialog / ErrorBoundary） |
| AI 对话组件 | AI Elements（Vercel） | 未引入，按同样思路手写在 `components/chat/`（MessageItem、Composer、ToolTimeline、ApprovalCard、Deliverables 等） |
| 服务端状态 | TanStack Query | 已用 `@tanstack/react-query`，见 §3 |
| 流式 Markdown | streamdown（Vercel） | 已用 `streamdown`（`components/chat/Markdown.tsx`） |
| 动效 | motion | 已移除；只用 CSS 动画（`index.css` 的 `animate-fade-up` / `animate-shimmer`） |
| 图标 | lucide-react | 已用，尺寸 12–16 |
| 字体 | Geist + Geist Mono（`@fontsource-variable/geist`） | 已用；中文走系统栈 |
| 分栏 | react-resizable-panels | 已移除；三栏固定宽度（260 / 自适应 / 380），可折叠 |
| 单元测试 | vitest | 已用，覆盖 `lib/` 纯函数（`npm test`） |
| 长列表 | @tanstack/react-virtual | 阶段 2 再加 |
| 提示 | sonner | 已用；错误不用 alert |
| 命令面板 | 手写 `CommandPalette.tsx` | 已实现 ⌘K / Ctrl+K 新建任务、搜索会话、切换主题与工作区 |

**U1 渲染依赖**：streamdown、lucide、Geist 字体。**U6 类型**：手写少量 TS 类型（`api/types.ts`），不引入 OpenAPI 代码生成。

入口按使用路径拆包。登录页、工作台、聊天流和工作区通过 `lazy` + `Suspense` 加载，工作区在真正打开时才请求对应代码，避免把流式 Markdown 和文件预览依赖全部放进初始 chunk。Markdown 使用 `streamdown/core`，它保留同一套 API，但不默认加载 `rehype-raw`，原始 HTML 会按转义文本显示。

## 5. 设计 Tokens（直接照这个写 CSS 变量）

**颜色 · 亮色**（阶段 1 主用）

| Token | 值 | 用途 |
|---|---|---|
| `--bg` | `#FFFFFF` | 主背景 |
| `--surface` | `#F7F7F8` | 侧边栏、右侧面板 |
| `--surface-2` | `#EFEFF1` | 悬停、选中、标签底 |
| `--border` / `--border-strong` | `#E6E6E9` / `#D2D2D7` | 1px 细线 / 加重 |
| `--text` / `--text-2` / `--text-3` | `#111113` / `#55555C` / `#8E8E96` | 主文字（不用纯黑）/ 次要 / 占位 |
| `--accent` | `#2F6BFF` | 链接、焦点环、选中态（只做强调） |
| `--success` / `--warning` / `--danger` | `#188A42` / `#B45309` / `#C62828` | 状态色 |
| `--approval-bg` / `--approval-border` | `#FFF8EB` / `#F1D08A` | 审批卡片底色与描边 |

**颜色 · 暗色**（阶段 1 先把变量写好，切换开关阶段 2 开放）

| Token | 值 |
|---|---|
| `--bg` / `--surface` / `--surface-2` | `#0B0B0D` / `#111114` / `#1A1A1E` |
| `--border` / `--border-strong` | `#24242A` / `#34343C` |
| `--text` / `--text-2` / `--text-3` | `#F2F2F3` / `#A3A3AD` / `#6E6E78` |
| `--accent` / `--accent-soft` | `#6B93FF` / `#17203A` |

**字体与字号**

- UI：`"Geist Variable", "PingFang SC", "HarmonyOS Sans SC", "Noto Sans SC", "Microsoft YaHei", sans-serif`
- 等宽：`"Geist Mono Variable", "JetBrains Mono", ui-monospace, monospace`
- 字号：12（元信息）/ 13（次要 UI）/ 14（正文默认）/ 16（小节标题）/ 20（页面标题）/ 28（空状态大标题）；行高正文 1.55、标题 1.3；字重只用 400 / 500 / 600；标题字距 `-0.01em`
- 对话正文最大宽度 **760px**，每行 60–75 字符

**间距 / 圆角 / 阴影**：基数 4px（常用 4/8/12/16/20/24/32/48）；圆角 6（小控件）/ 8（按钮、输入框）/ 12（卡片）/ 16（输入框大框）/ full（胶囊、头像）；阴影几乎不用，默认 1px 边框 + `0 1px 2px rgba(0,0,0,.04)`，只有弹层给柔和投影。

**布局尺寸**：顶栏 48px；左会话栏 260px（可折叠）；右工作区 380px（可折叠）；中间对话流居中最大 760px；侧边栏条目高 32px；输入框最小高 56px、最大 200px 自适应；发送/停止按钮 32px 圆形。

## 6. 页面与组件规范

**整体布局（三栏）**

```
┌───────────┬──────────────────────────────┬──────────────────┐
│ 会话列表   │ 顶栏：标题 · 模型 · 用量       │ 工作区 / 产物     │
│ 260px     ├──────────────────────────────┤ 380px            │
│ ＋ 新建    │ 消息流（居中，最大 760px）      │ 文件树 / 预览 /   │
│ 今天/昨天  │                              │ diff / 下载      │
│           ├──────────────────────────────┤                  │
│           │ 输入框（上传、发送/停止）       │                  │
└───────────┴──────────────────────────────┴──────────────────┘
```

- **空状态**：居中产品名（20px 中等字重）+ 一句话说明 + 3 张示例任务卡片（细边框、悬停变 surface-2、无渐变）+ 下方输入框；不画大插画、不放 emoji。
- **消息流**：用户消息右对齐浅底气泡（`--surface-2`，圆角 12，最大宽 70%）；助手消息占满宽度、无气泡、直接排版。流式输出末尾 2px 闪烁光标；Markdown 用 streamdown 增量渲染；代码块带语言标签 + 复制按钮；表格可横向滚动。思考过程默认折叠（"思考了 12 秒"），流式时轻微 shimmer。每条助手消息底部悬停显示元信息：步数 · tokens · 费用 · 耗时。
- **U2 工具调用时间线**：连续工具调用合成一组，左侧 1px 竖线串起；每项一行：状态图标（转圈/对勾/感叹号）+ 工具名（等宽 12px）+ 摘要 + 展开箭头。展开后：`shell` 命令行 + 等宽输出（超 12 行折叠）；`write_file` 路径 + 行数；`edit_file` 红绿 diff；`read_file` / `grep` 摘要；`web_search` / `web_fetch` 来源列表；`delegate_task` 折叠子任务卡片（B5）；其余工具 JSON 折叠。失败：淡红底 + 红描边 + 原因 + "重试"。
- **U3 审批卡片**：琥珀色描边 + 浅底；盾牌图标 + "需要你的确认"；中间等宽代码块显示命令；一行"原因：……"；按钮：`拒绝`（次按钮）+ `批准`（黑底白字主按钮）+ 文字按钮"本次会话内总是允许"；右下角按服务端 `expires_at` 倒计时（`GET /api/conversations/{id}/approvals` 每 10 秒刷新），归零自动回传拒绝；「总是允许」先 `POST .../remember` 再回传批准。决定后收成一行"已批准 · rm temp.log"或"已拒绝"。
- **U4 产物区**：运行结束后消息流末尾出现"交付物"块（文件卡片：类型图标 + 文件名 + 大小 + 下载），点击在右侧面板预览。右侧面板顶部"文件 / 产物"切换 + "全部下载"（zip）；文件树悬停显示下载；预览支持 md / txt / csv（表格）/ png / svg / pdf，其余提示"该格式不支持预览，请下载"。
- **输入框**：大圆角 16、1px 边框、聚焦边框变 `--accent` + 3px 淡光环；多行自适应；左下回形针（上传）+ 模型胶囊；右下圆形发送按钮（空内容禁用变灰，运行中变方形"停止"）；拖拽文件出现整页虚线蒙层"松开上传"；下方小字 `Enter 发送 · Shift+Enter 换行`。
- **三态规范**：每个异步区域都要有 加载（骨架屏，延迟 150–300ms 出现、至少显示 300–500ms 防闪）/ 空 / 失败（原因 + 下一步按钮）；不要只留转圈。
- **U5 断线处理（阶段 1）**：显示"连接断开，点此重试"并重发上一条；阶段 3 再做自动重连。

## 7. 动效规范

- 时长：悬停/按下 120ms；展开/收起 180ms；面板折叠 220ms；新消息进场 180ms；缓动 `cubic-bezier(0.2, 0, 0, 1)`。
- 只动 `opacity` / `transform`（高度用 Motion layout 或 grid 行过渡）；**禁止 `transition: all`**。
- 会动：新消息淡入上移 4px、工具卡片展开、审批卡片出现、侧栏折叠、按钮按下 scale 0.98、shimmer。不动：正文逐字跳动、视差、背景光晕。
- `prefers-reduced-motion: reduce` 时全部退化为瞬时切换。

## 8. 质量门禁（每个界面都这么过）

1. **写前**：对照 tokens 和组件规范；新页面先写 5 行设计计划（版式、层级、强调点）。
2. **写后截图**：阶段 1 截 1440×900（亮色）、1280×800、768 宽三张；阶段 2 起加 1440 暗色一张。逐张自查：对齐、溢出、焦点环、对比度、空/错状态。
3. **自动检查**：`npx impeccable detect frontend/src/`，0 条 P0/P1 才算过；用 `web-design-guidelines` skill 审改动的文件。
4. **人工过一遍**：`/impeccable critique` 打分并按优先级修，`/impeccable polish` 做最终打磨。
5. **阶段 2 起**：`impeccable detect` 进 CI，前端改动必须过。

## 9. 阶段 1 前端实现状态

阶段 1 前端已落地，与最初设想的差异：

- 未引入 shadcn/ui 与 AI Elements，基础件与对话组件均为手写（见 §3、§4）；`motion`、`react-resizable-panels` 已移除。
- 三栏外壳固定宽度可折叠（`components/layout/AppShell.tsx`），未做拖拽分栏。
- 对话流已接 `/api/conversations/{id}/chat`（AI SDK v6 `useChat` + `DefaultChatTransport`），工具时间线覆盖 `shell` / `write_file` / `edit_file` 专用渲染，其余工具走 `toolRenderers.tsx` 的 `default`。
- 审批卡片、交付物、右侧文件列表/预览（md / txt / csv / 图片 / pdf）、拖拽上传、断线重试、空/加载/失败态均已实现；`ErrorBoundary` 兜底渲染异常。
- 会话 ID 同步到 URL `?c=`，刷新后停留在原会话。
- 登录态：`App.tsx` 的 `AuthGate` 用 `useMe()`（`GET /api/auth/me`）判断：未登录显示 `AuthPage`，已登录显示 `AppShell`；`request` 遇到非认证接口 401 会派发 `wb:unauthorized` 事件，`AuthGate` 清空查询缓存并回到登录页；登录、注册、退出或登录过期时停止会话流并清空 Chat 实例，更新 me 后移除其余查询缓存；侧栏底部显示当前账号与退出按钮。
- 阶段 2 体验：顶栏提供模型下拉（`/api/config` 的 `models`，`PATCH /api/conversations/{id}`，切换后下一条消息生效）与暗色主题开关（`useTheme`，localStorage 持久化）；最后一条 assistant 消息下提供“重新生成”（`regenerate({ messageId })`）。
- 单测：`cd frontend && npm test`（vitest，覆盖 `lib/`）。
- 尚未做：消息虚拟滚动（阶段 2）、`impeccable detect` 进 CI（阶段 2）。

## 10. 阶段 3 / 4 前端实现状态

- **长任务 UI（阶段 3）**：`useRunState` 1.5s 轮询 `/api/conversations/{id}/run`；`ChatView` 用 `localBusy || serverActive` 表示运行中，停止按钮调 `POST /cancel`；`serverActive` 时显示进度条（排队位次/已输出字数/工具调用次数/「已重新连接后台任务」）；失败横幅区分 `server_restarted`/`sandbox_unavailable`，提供「重试」「在新沙箱重试」「从检查点继续」。
- **断线重连**：`chatStore.ts` 的 `DefaultChatTransport` 配 `prepareReconnectToStreamRequest` 指向 `/api/conversations/{id}/stream`；`ChatView` 在 `runState.active` 时用 `pending_user_text` 补回未落库的用户消息并 `resumeStream()`，结束后 invalidate 文件/会话/通知/运行历史。
- **AskUser 卡片**：`AskUserCard` 渲染 `run_state.pending_question`（单选/多选/自定义回答/跳过），提交 `POST /api/conversations/{id}/answer`；`MessageItem` 跳过 `ask_user_question` 工具在时间线里的重复展示。
- **运行历史与通知**：顶栏 `RunHistoryPanel`（状态/模型/步数/tokens/费用/耗时/检查点数，继续与分叉按钮）、`NotificationBell`（15s 轮询未读、全部已读、点击跳转会话）。
- **阶段 4 前端**：侧栏底部新增「项目 / 记忆 / 用量」入口（`AccountPanels.tsx` 模态面板）：使用中与已归档项目分开显示。使用中的项目可新建会话、归档，已归档项目可恢复或二次确认后永久删除。删除会话前按归属展示共享文件和账号记忆的保留范围；记忆文件查看与逐条删除；用量页（近 7/30/90 天：运行次数、费用、tokens、平均耗时、按模型/提示词版本 breakdown、每日用量；管理员额外显示平台总览、Top 用户、告警与评测记录）。
- **模板与反馈**：`EmptyState` 拉取 `/api/templates` 渲染 5 个模板卡片，点击预填提示词并提示需上传的文件（接口失败回退 3 个内置示例）；助手消息下新增赞/踩按钮调用反馈接口（本地高亮选中态）。
- 单测：`npm test`（15 passed），`tsc --noEmit` 与 `npm run build` 通过。

## 11. 移动端适配（方案 A：单套响应式 + 抽屉化）

不维护独立移动端代码，按三档断点响应式降级：`<768px` 手机、`768–1023px` 平板、`≥1024px` 桌面（`hooks/useMediaQuery.ts` 提供 `useMediaQuery` / `useIsDesktop` / `useIsMobile`）。

- **外壳**：`AppShell` 根容器 `flex h-dvh min-h-0 overflow-hidden`；桌面内联侧栏与工作区，`<1024px` 改用 `ui/Drawer`（左抽屉 `86vw` 上限 `300px` 包 `Sidebar embedded`，右抽屉全宽包 `WorkspacePanel embedded`）。切换会话、进入桌面断点时自动关闭抽屉并清空选中的文件。`Drawer` 支持遮罩点击/Esc 关闭、锁定 body 滚动、`env(safe-area-inset-*)` 留白。
- **视口与触控**：`index.html` viewport 加 `viewport-fit=cover, interactive-widget=resizes-content`；`index.css` 设 `-webkit-text-size-adjust`、`body { overscroll-behavior-y: none }`、按钮/输入 `touch-action: manipulation`，`<640px` 输入控件统一 `font-size: 16px` 防 iOS 聚焦放大；Markdown 加 `overflow-wrap: anywhere`、`pre` 限宽并缩小移动端字号。
- **触控尺寸**：`Button`（sm 36px / md 40px）、`IconButton`（36px）、`SelectTrigger`（36px）、`SelectItem`（`py-2.5`）、`ConfirmDialog`（按钮竖排全宽）在移动端放大，`sm:` 起恢复桌面紧凑尺寸。
- **顶栏与浮层**：`TopBar` 高 48px + 顶部安全区，移动端运行中只显示旋转图标徽标（文字徽标 `hidden sm:inline-flex`）；`RunHistoryPanel` / `NotificationBell` 下拉在移动端改为 `fixed left-2 right-2` 全宽浮层，列表 `max-h-[60dvh]`。
- **聊天区**：`ChatView` 容器 `px-3 pt-4`、失败横幅纵向堆叠、回到底部按钮加大；`Composer` 底部安全区 `max(0.75rem, env(safe-area-inset-bottom))`、textarea 16px、上传/发送/停止 40px、模型选择器 `max-w-[152px]` 且单行截断；`MessageItem` 用户气泡 `max-w-[85%]`、重新生成/赞踩按钮加大触控区；`ApprovalCard` 按钮竖排全宽；`AskUserCard` 选项与自定义输入加大、底部按钮竖排全宽；`EmptyState` 卡片单列（`sm:` 起两列）；`Deliverables` 下载按钮 36px。
- **工作区**：`WorkspacePanel` 头部按钮 36px、`FileList` tab 加大、`FilePreview` 移动端 `p-3` 且 iframe `70dvh`、`CsvTable` 内边距收窄；文件预览/产物在移动端由顶栏右侧按钮打开全屏抽屉。
- **登录页与账号面板**：`AuthPage` 用 `min-h-dvh`、卡片 `p-4`、输入框 44px/16px、提交按钮 44px；`AccountPanels` 移动端为底部 sheet（`items-end`、`max-h-[92dvh]`、`rounded-t-2xl`、底部安全区），表格 `min-w-[480px/520px]` 横向滚动，输入框 `h-11 text-[16px]`。
- **验证**：`tsc --noEmit`、`npm test`（15 passed）、`npm run build` 通过；用无头 Chrome（390×844 手机、768×1024 平板、1440×900 桌面）截图核对主界面、侧栏抽屉、工作区抽屉、运行历史、账号面板、暗色主题与登录页。
- **开合动效**：`Drawer` 改为常驻挂载的 presence 模式——用 CSS `transition` 驱动（遮罩 `opacity` 200ms，面板 `transform` 240ms `cubic-bezier(0.2,0,0,1)`），关闭时先播完退场再卸载，中途反向操作可从当前位置折返；关闭态加 `inert`/`aria-hidden`。桌面内联 `Sidebar`（260px）与 `WorkspacePanel`（380px）同样常驻挂载，外层 `width` 220ms 折叠、内层固定宽度并联动 `translate-x` ±12px + `opacity` 淡出，避免文字重排；收起后 `inert` 防 Tab 进入。`prefers-reduced-motion` 下过渡退化为瞬时。
- **侧栏信息架构**：品牌区 →「＋ 新建任务」与「搜索会话」轻量行（透明底、hover `surface-2`、32/40px 行高）→「项目 / 记忆 / 用量」统一 icon+文字导航行 → 分隔线 → 会话列表（今天/昨天/更早，分组标题 11.5px）→ 底部仅账号区。去掉了原底部三列 tab 栏与白盒按钮。桌面端支持 ⌘K / Ctrl+K 命令面板，最近会话和常用操作集中在一个弹层中。先搜索后展示前 8 条匹配会话，方向键与回车仅操作显示的结果。
- **工作区聚焦**：会话存在 `outputs/` 产物时，桌面端首次加载会自动展开工作区并选中第一个产物。用户关闭预览后仍可手动切换文件。
- **移除上传文件**：`Composer` 的输入文件标签带 `×` 按钮（移动端 28px 触控区，运行中禁用），调用 `DELETE /api/files/{id}`，成功后刷新文件列表并在 toast 中提示；若该文件正被右侧预览则同步清空选中。
- **空状态模板区**：模板卡片按 3 列（`lg`，6 列网格每张占 2）/ 2 列（`sm`，4 列网格每张占 2）/ 单列（手机）排布，行高统一（`auto-rows-fr`）；数量为奇数时把最后一行居中（2 列时最后一张居中，3 列余 2 张时整体居中）；上传提示改为 `surface-2` 胶囊标签固定在卡片底部（`mt-auto`），图标按模板 id 精确映射；根容器改 `min-h-full` + 上下留白，内容超高时正常滚动而不是被居中裁切。`Composer` 底部安全提示加盾牌图标、`shrink-0` 防止被压缩。
