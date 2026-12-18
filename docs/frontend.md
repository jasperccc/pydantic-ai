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

## 3. 组件与依赖选型

| 用途 | 选型 | 说明 |
|---|---|---|
| 基础组件 | **shadcn/ui**（Radix + Tailwind） | 源码拷进项目可改；无障碍和键盘交互开箱可用 |
| AI 对话组件 | **AI Elements**（Vercel，基于 shadcn/ui） | Conversation、Message、PromptInput、Attachments、Reasoning、ChainOfThought、Shimmer、Tool、Terminal、CodeBlock、Confirmation（审批）、Task、Plan、Queue、Sources、Artifact、FileTree、WebPreview、ModelSelector、Context、Suggestion。已并入 shadcn/ui 体系，源码进项目 |
| 流式 Markdown | **streamdown**（Vercel）+ `remark-gfm` + Shiki | 未闭合代码块/表格不会闪；代码高亮 |
| 动效 | **motion** | 只做布局过渡、展开/收起、进出场；能用 CSS 就用 CSS |
| 图标 | **lucide-react** | 尺寸 14 / 16 / 20，描边 1.5–1.75，不混用 |
| 字体 | **Geist + Geist Mono**（`@fontsource-variable/geist`） | 中文走系统栈：PingFang SC / HarmonyOS Sans SC / Noto Sans SC / Microsoft YaHei |
| 分栏 | **react-resizable-panels** | 左会话栏 / 中间对话 / 右工作区，可拖拽可折叠 |
| 长列表 | **@tanstack/react-virtual** | 消息多时虚拟滚动（阶段 2 再加） |
| 提示 | **sonner** | 轻提示；错误不用 alert |
| 命令面板 | **cmdk** | 阶段 2 做 ⌘K 新建会话/切换模型 |

**U1 渲染依赖**：streamdown + remark-gfm + Shiki、motion、lucide、Geist 字体。**U6 类型**：手写少量 TS 类型，不引入 OpenAPI 代码生成。

## 4. 设计 Tokens（直接照这个写 CSS 变量）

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

## 5. 页面与组件规范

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
- **U3 审批卡片**：琥珀色描边 + 浅底；盾牌图标 + "需要你的确认"；中间等宽代码块显示命令；一行"原因：……"；按钮：`拒绝`（次按钮）+ `批准`（黑底白字主按钮）+ 文字按钮"本次会话内总是允许"；右下角 10 分钟倒计时自动拒绝。决定后收成一行"已批准 · rm temp.log"或"已拒绝"。
- **U4 产物区**：运行结束后消息流末尾出现"交付物"块（文件卡片：类型图标 + 文件名 + 大小 + 下载），点击在右侧面板预览。右侧面板顶部"文件 / 产物"切换 + "全部下载"（zip）；文件树悬停显示下载；预览支持 md / txt / csv（表格）/ png / svg / pdf，其余提示"该格式不支持预览，请下载"。
- **输入框**：大圆角 16、1px 边框、聚焦边框变 `--accent` + 3px 淡光环；多行自适应；左下回形针（上传）+ 模型胶囊；右下圆形发送按钮（空内容禁用变灰，运行中变方形"停止"）；拖拽文件出现整页虚线蒙层"松开上传"；下方小字 `Enter 发送 · Shift+Enter 换行`。
- **三态规范**：每个异步区域都要有 加载（骨架屏，延迟 150–300ms 出现、至少显示 300–500ms 防闪）/ 空 / 失败（原因 + 下一步按钮）；不要只留转圈。
- **U5 断线处理（阶段 1）**：显示"连接断开，点此重试"并重发上一条；阶段 3 再做自动重连。

## 6. 动效规范

- 时长：悬停/按下 120ms；展开/收起 180ms；面板折叠 220ms；新消息进场 180ms；缓动 `cubic-bezier(0.2, 0, 0, 1)`。
- 只动 `opacity` / `transform`（高度用 Motion layout 或 grid 行过渡）；**禁止 `transition: all`**。
- 会动：新消息淡入上移 4px、工具卡片展开、审批卡片出现、侧栏折叠、按钮按下 scale 0.98、shimmer。不动：正文逐字跳动、视差、背景光晕。
- `prefers-reduced-motion: reduce` 时全部退化为瞬时切换。

## 7. 质量门禁（每个界面都这么过）

1. **写前**：对照 tokens 和组件规范；新页面先写 5 行设计计划（版式、层级、强调点）。
2. **写后截图**：阶段 1 截 1440×900（亮色）、1280×800、768 宽三张；阶段 2 起加 1440 暗色一张。逐张自查：对齐、溢出、焦点环、对比度、空/错状态。
3. **自动检查**：`npx impeccable detect frontend/src/`，0 条 P0/P1 才算过；用 `web-design-guidelines` skill 审改动的文件。
4. **人工过一遍**：`/impeccable critique` 打分并按优先级修，`/impeccable polish` 做最终打磨。
5. **阶段 2 起**：`impeccable detect` 进 CI，前端改动必须过。

## 8. 阶段 1 前端落地顺序

1. 初始化 Vite + React + TS + Tailwind，写入 §4 的 CSS 变量（亮/暗两套）和字体。
2. 装 shadcn/ui 基础件（button、input、textarea、tooltip、dropdown、dialog、tabs、scroll-area、sonner）+ AI Elements 的 conversation / message / prompt-input / reasoning / tool / confirmation / artifact / file-tree / code-block / terminal / sources。
3. 搭三栏布局外壳（react-resizable-panels），先做亮色。
4. 对话流：`useChat` 接 `/api/chat`，streamdown 渲染；工具卡片先做 7 种（shell、write_file、edit_file、read_file、grep、web_search、delegate_task）；审批卡片；产物卡片。
5. 空状态、骨架屏、错误态、断线重试。
6. 截图 + `impeccable detect` + web-design-guidelines 审查，修完才算阶段 1 前端完成。
